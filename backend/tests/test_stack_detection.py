from pathlib import Path

import pytest

from apps.ingestion.stack import detect_stack
from tests.ingestion_helpers import REPO_FIXTURES


def test_detects_django_repo(tmp_path):
    (tmp_path / "manage.py").write_text("#!/usr/bin/env python\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("Django==5.2\npsycopg[binary]\n", encoding="utf-8")
    report = detect_stack(tmp_path)
    assert report.language == "python"
    assert report.framework == "django"
    assert report.orm == "django-orm"
    assert report.db_engine == "postgresql"
    assert "manage.py" in report.evidence


def test_detects_node_prisma_repo(tmp_path):
    report = detect_stack(REPO_FIXTURES / "node_prisma_shop")
    assert report.language == "typescript"
    assert report.framework == "express"
    assert report.orm == "prisma"
    assert report.db_engine == "postgresql"
    assert "schema.prisma" in report.evidence


def test_detects_laravel_sql_repo():
    report = detect_stack(REPO_FIXTURES / "laravel_sql_shop")
    assert report.language == "php"
    assert report.framework == "laravel"
    assert report.orm == "eloquent"
    assert report.db_engine == "mysql"
    assert "artisan" in report.evidence


def test_detects_sql_only_repo(tmp_path):
    (tmp_path / "schema.sql").write_text("CREATE TABLE orders (id INT);", encoding="utf-8")
    report = detect_stack(tmp_path)
    assert report.language == "sql"
    assert report.orm == "raw-sql"


def test_unknown_repo_returns_unknown_with_empty_evidence(tmp_path):
    (tmp_path / "notes.txt").write_text("nothing here", encoding="utf-8")
    report = detect_stack(tmp_path)
    assert report.language == "unknown"
    assert report.framework == "unknown"
    assert report.orm == "unknown"
    assert report.evidence == []


def test_detection_never_reads_binary_large_or_symlink_files(tmp_path):
    (tmp_path / "manage.py").write_text("print('x')", encoding="utf-8")
    # A huge requirements file is not read, so django cannot be detected from it.
    (tmp_path / "requirements.txt").write_text("Django==5.2\n" + "#" * 300_000, encoding="utf-8")
    report = detect_stack(tmp_path)
    assert report.framework == "django"  # manage.py alone is enough
    assert "requirements: django" not in report.evidence

    tree = tmp_path / "second"
    tree.mkdir()
    (tree / "composer.json").write_text(
        '{"require": {"laravel/framework": "^11"}}', encoding="utf-8"
    )
    (tree / "artisan").write_text("php", encoding="utf-8")
    (tree / "config").mkdir()
    (tree / "config" / "database.php").write_text("'mysql'", encoding="utf-8")
    try:
        (tree / "composer.json").unlink()
        (tree / "composer.json").symlink_to(tmp_path / "requirements.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available on this platform")
    report2 = detect_stack(tree)
    assert report2.framework == "unknown"


def test_symlinked_marker_files_do_not_identify_a_framework(tmp_path, monkeypatch):
    # Simulated so the rule is also covered on platforms without symlink support.
    (tmp_path / "composer.json").write_text("{}", encoding="utf-8")
    (tmp_path / "artisan").write_text("php", encoding="utf-8")
    assert detect_stack(tmp_path).framework == "laravel"

    monkeypatch.setattr(Path, "is_symlink", lambda self: self.name == "composer.json")
    assert detect_stack(tmp_path).framework == "unknown"
