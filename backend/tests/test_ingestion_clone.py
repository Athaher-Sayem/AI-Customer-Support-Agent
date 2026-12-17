import base64
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from apps.ingestion.clone import (
    InvalidRepoURL,
    RepoLimits,
    RepoTooLarge,
    clone_repo,
    validate_repo_url,
)
from apps.ingestion.parsers import extract_code_schema
from apps.ingestion.stack import StackReport
from tests.ingestion_helpers import REPO_FIXTURES, copy_fixture


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/repo",
        "https://github.com/owner/repo.git",
        "https://github.com/owner/repo/",
        "https://github.com/my-org/my_repo.name",
    ],
)
def test_url_validation_accepts_only_https_github_repo(url):
    owner, repo = validate_repo_url(url)
    assert owner == ("my-org" if "my-org" in url else "owner")
    assert repo.startswith("repo") or repo.startswith("my_repo")


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com.evil.com/a/b",
        "http://github.com/a/b",
        "file:///C:/secret",
        "git@github.com:a/b.git",
        "https://gitlab.com/a/b",
        "https://github.com/a/b/tree/main",
        "https://github.com/a/../b",
        "https://github.com/../b",
        "https://github.com/a/b?token=1",
        "",
    ],
)
def test_url_validation_rejects_tricky_hosts_and_schemes(url):
    with pytest.raises(InvalidRepoURL):
        validate_repo_url(url)


def test_clone_runner_receives_safe_args_and_token_only_in_header(tmp_path):
    recorded = {}

    def runner(command, **kwargs):
        recorded.setdefault("calls", []).append((list(command), dict(kwargs)))
        if "rev-parse" in command:
            return SimpleNamespace(stdout="deadbeef\n", returncode=0, stderr="")
        dest = Path(command[-1])
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "README.md").write_text("hello", encoding="utf-8")
        return SimpleNamespace(stdout="", returncode=0, stderr="")

    token = "ghp_token_should_not_leak"
    stats = clone_repo(
        "https://github.com/owner/repo",
        "main",
        tmp_path / "repo",
        token=token,
        runner=runner,
    )
    assert stats.commit_sha == "deadbeef"
    assert stats.file_count == 1
    clone_call = recorded["calls"][0]
    argv, kwargs = clone_call
    joined = " ".join(argv)
    assert token not in joined
    assert "--depth" in argv and "1" in argv
    assert "--single-branch" in argv and "--no-tags" in argv
    assert "--branch" in argv and "main" in argv
    assert "core.symlinks=false" in argv
    encoded = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    assert f"http.extraHeader=AUTHORIZATION: basic {encoded}" in argv
    assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert "token" not in kwargs["env"]


def test_clone_rejects_repo_over_size_limit(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "big.txt").write_bytes(b"x" * 5000)

    def runner(command, **kwargs):
        if "rev-parse" in command:
            return SimpleNamespace(stdout="abc\n", returncode=0, stderr="")
        dest = Path(command[-1])
        dest.mkdir(parents=True)
        (dest / "big.txt").write_bytes(b"x" * 5000)
        return SimpleNamespace(stdout="", returncode=0, stderr="")

    with pytest.raises(RepoTooLarge):
        clone_repo(
            "https://github.com/owner/repo",
            "main",
            tmp_path / "dest",
            limits=RepoLimits(max_mb=0.001, max_files=100, timeout_seconds=30),
            runner=runner,
        )
    assert not (tmp_path / "dest").exists()


def test_clone_rejects_repo_over_file_limit(tmp_path):
    def runner(command, **kwargs):
        if "rev-parse" in command:
            return SimpleNamespace(stdout="abc\n", returncode=0, stderr="")
        dest = Path(command[-1])
        dest.mkdir(parents=True)
        for index in range(4):
            (dest / f"file{index}.txt").write_text("x", encoding="utf-8")
        return SimpleNamespace(stdout="", returncode=0, stderr="")

    with pytest.raises(RepoTooLarge):
        clone_repo(
            "https://github.com/owner/repo",
            "main",
            tmp_path / "dest",
            limits=RepoLimits(max_mb=100, max_files=2, timeout_seconds=30),
            runner=runner,
        )
    assert not (tmp_path / "dest").exists()


def test_clone_timeout_raises_and_cleans_up(tmp_path):
    dest = tmp_path / "dest"

    def runner(command, **kwargs):
        dest.mkdir(parents=True, exist_ok=True)
        raise subprocess.TimeoutExpired(command, kwargs.get("timeout", 1))

    with pytest.raises(RepoTooLarge):
        clone_repo("https://github.com/owner/repo", "main", dest, runner=runner)
    assert not dest.exists()


def test_symlinks_skipped_and_never_followed(tmp_path):
    target = tmp_path / "outside.txt"
    target.write_text("secret", encoding="utf-8")

    def make_runner():
        def runner(command, **kwargs):
            if "rev-parse" in command:
                return SimpleNamespace(stdout="abc\n", returncode=0, stderr="")
            dest = Path(command[-1])
            dest.mkdir(parents=True)
            (dest / "real.txt").write_text("ok", encoding="utf-8")
            try:
                (dest / "link.txt").symlink_to(target)
            except (OSError, NotImplementedError):
                raise
            return SimpleNamespace(stdout="", returncode=0, stderr="")

        return runner

    try:
        stats = clone_repo(
            "https://github.com/owner/repo", "main", tmp_path / "dest", runner=make_runner()
        )
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available on this platform")
    assert stats.file_count == 1
    assert stats.size_bytes == 2


def test_repo_code_is_never_executed(tmp_path, monkeypatch):
    marker = tmp_path / "evil-marker.txt"
    monkeypatch.setenv("ASC_EVIL_MARKER", str(marker))
    dest = tmp_path / "cloned"
    stats = clone_repo(
        "https://github.com/owner/evil",
        "main",
        dest,
        runner=copy_fixture("evil_hooks"),
    )
    assert stats.file_count >= 2
    stack = StackReport(language="python", framework="unknown", orm="django-orm")
    extract_code_schema(dest, stack)
    assert not marker.exists()
    assert "setup" not in sys.modules
    assert "evil_hooks" not in sys.modules


def test_git_error_message_redacts_token(tmp_path):
    token = "ghp_very_secret"

    def runner(command, **kwargs):
        raise subprocess.CalledProcessError(
            128, command, stderr=f"fatal: authentication failed for {token}"
        )

    with pytest.raises(RuntimeError) as excinfo:
        clone_repo(
            "https://github.com/owner/repo", "main", tmp_path / "dest", token=token, runner=runner
        )
    assert token not in str(excinfo.value)
    assert "***" in str(excinfo.value)


def test_fixture_repo_can_be_cloned_with_copy_runner(tmp_path):
    stats = clone_repo(
        "https://github.com/acme/node-prisma-shop",
        "main",
        tmp_path / "shop",
        runner=copy_fixture("node_prisma_shop"),
    )
    assert stats.commit_sha == "a" * 40
    assert stats.file_count >= 4
    assert (tmp_path / "shop" / "prisma" / "schema.prisma").is_file()
    assert REPO_FIXTURES.exists()
