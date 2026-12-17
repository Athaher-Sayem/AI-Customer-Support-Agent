import base64
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

REPO_URL_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")


class InvalidRepoURL(Exception):
    pass


class RepoTooLarge(Exception):
    pass


def validate_repo_url(url: str) -> tuple[str, str]:
    match = REPO_URL_RE.fullmatch((url or "").strip())
    if not match:
        raise InvalidRepoURL("Only https://github.com/<owner>/<repo> URLs are allowed.")
    owner, repo = match.group(1), match.group(2)
    if owner in (".", "..") or repo in (".", ".."):
        raise InvalidRepoURL("Invalid GitHub repository URL.")
    return owner, repo


@dataclass(frozen=True)
class RepoLimits:
    max_mb: float = 200
    max_files: int = 20000
    timeout_seconds: int = 60


@dataclass(frozen=True)
class CloneStats:
    commit_sha: str
    file_count: int
    size_bytes: int
    repo_dir: Path


def clone_repo(
    url: str,
    branch: str | None,
    dest_dir: str | Path,
    *,
    token: str | None = None,
    limits: RepoLimits | None = None,
    runner=subprocess.run,
) -> CloneStats:
    validate_repo_url(url)
    limits = limits or RepoLimits(
        max_mb=float(settings.INGESTION_MAX_REPO_MB),
        max_files=int(settings.INGESTION_MAX_FILES),
        timeout_seconds=int(settings.INGESTION_CLONE_TIMEOUT_SECONDS),
    )
    dest = Path(dest_dir)
    dest.parent.mkdir(parents=True, exist_ok=True)
    git_options = ["git", "-c", "core.symlinks=false"]
    if token:
        encoded = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        git_options += ["-c", f"http.extraHeader=AUTHORIZATION: basic {encoded}"]
    command = git_options + [
        "clone",
        "--depth",
        "1",
        "--single-branch",
        "--no-tags",
        "--branch",
        branch or "main",
        url,
        str(dest),
    ]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        runner(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=limits.timeout_seconds,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise RepoTooLarge("Repository clone timed out.") from exc
    except subprocess.CalledProcessError as exc:
        message = (getattr(exc, "stderr", "") or getattr(exc, "stdout", "") or "")[:500]
        if token:
            message = message.replace(token, "***")
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError(f"git clone failed: {message.strip()}") from exc

    max_bytes = int(limits.max_mb * 1024 * 1024)
    file_count = 0
    size_bytes = 0
    for root, dirs, filenames in os.walk(dest, followlinks=False):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in filenames:
            full = Path(root) / name
            if full.is_symlink():
                continue
            file_count += 1
            size_bytes += full.stat().st_size
            if file_count > limits.max_files:
                shutil.rmtree(dest, ignore_errors=True)
                raise RepoTooLarge("Repository has too many files.")
            if size_bytes > max_bytes:
                shutil.rmtree(dest, ignore_errors=True)
                raise RepoTooLarge("Repository is larger than the allowed size limit.")

    commit_sha = ""
    try:
        result = runner(
            ["git", "-C", str(dest), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
        )
        commit_sha = (getattr(result, "stdout", "") or "").strip()
    except Exception:  # noqa: BLE001
        commit_sha = ""
    return CloneStats(
        commit_sha=commit_sha, file_count=file_count, size_bytes=size_bytes, repo_dir=dest
    )


def cleanup_repo_dir(path: str | Path | None):
    if path:
        shutil.rmtree(path, ignore_errors=True)
