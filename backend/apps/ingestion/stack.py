import json
import re
from pathlib import Path

from pydantic import BaseModel, Field


class StackReport(BaseModel):
    language: str = "unknown"
    framework: str = "unknown"
    orm: str = "unknown"
    db_engine: str | None = None
    evidence: list[str] = Field(default_factory=list)


def _read_small(path: Path, limit: int = 262_144) -> str:
    try:
        if path.is_symlink() or path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _is_real_file(path: Path) -> bool:
    """Ignore symlinks: a cloned repository must not point detection at other files."""
    return path.is_file() and not path.is_symlink()


def detect_stack(repo_dir: str | Path) -> StackReport:
    root = Path(repo_dir)
    evidence: list[str] = []

    def find_any(pattern: str) -> list[Path]:
        return [
            path
            for path in root.glob(pattern)
            if ".git" not in path.parts and "node_modules" not in path.parts
        ]

    requirements = find_any("requirements*.txt") + find_any("pyproject.toml")
    requirement_text = " ".join(_read_small(path).lower() for path in requirements)
    if _is_real_file(root / "manage.py") or "django" in requirement_text:
        if _is_real_file(root / "manage.py"):
            evidence.append("manage.py")
        if "django" in requirement_text and requirements:
            evidence.append("requirements: django")
        db_engine = None
        if "psycopg" in requirement_text or "postgres" in requirement_text:
            db_engine = "postgresql"
        elif "mysqlclient" in requirement_text or "pymysql" in requirement_text:
            db_engine = "mysql"
        elif "sqlite" in requirement_text:
            db_engine = "sqlite"
        return StackReport(
            language="python",
            framework="django",
            orm="django-orm",
            db_engine=db_engine,
            evidence=evidence,
        )

    prisma_files = find_any("prisma/schema.prisma") + find_any("schema.prisma")
    package_json = root / "package.json"
    if prisma_files:
        evidence.append("schema.prisma")
        prisma_text = _read_small(prisma_files[0]).lower()
        provider_match = re.search(r"provider\s*=\s*\"(\w+)\"", prisma_text)
        db_engine = provider_match.group(1) if provider_match else None
        deps: dict = {}
        if _is_real_file(package_json):
            evidence.append("package.json")
            try:
                deps = json.loads(_read_small(package_json) or "{}")
            except ValueError:
                deps = {}
        all_deps = {
            **{k: v for k, v in (deps.get("dependencies") or {}).items()},
            **{k: v for k, v in (deps.get("devDependencies") or {}).items()},
        }
        language = "typescript" if "typescript" in all_deps else "javascript"
        framework = "unknown"
        if "next" in all_deps:
            framework = "nextjs"
        elif "@nestjs/core" in all_deps:
            framework = "nestjs"
        elif "express" in all_deps:
            framework = "express"
        return StackReport(
            language=language,
            framework=framework,
            orm="prisma",
            db_engine=db_engine,
            evidence=evidence,
        )

    if _is_real_file(package_json):
        try:
            deps = json.loads(_read_small(package_json) or "{}")
        except ValueError:
            deps = {}
        all_deps = {
            **(deps.get("dependencies") or {}),
            **(deps.get("devDependencies") or {}),
        }
        for orm_key, orm_name in [
            ("sequelize", "sequelize"),
            ("typeorm", "typeorm"),
            ("mongoose", "mongoose"),
            ("knex", "knex"),
        ]:
            if orm_key in all_deps:
                evidence.extend(["package.json", orm_key])
                language = "typescript" if "typescript" in all_deps else "javascript"
                engine = "mysql" if "mysql2" in all_deps or "mysql" in all_deps else None
                if "pg" in all_deps:
                    engine = "postgresql"
                return StackReport(
                    language=language,
                    framework="express" if "express" in all_deps else "unknown",
                    orm=orm_name,
                    db_engine=engine,
                    evidence=evidence,
                )

    composer = root / "composer.json"
    if _is_real_file(composer) and _is_real_file(root / "artisan"):
        evidence.extend(["composer.json", "artisan"])
        composer_text = _read_small(composer).lower()
        db_config = _read_small(root / "config" / "database.php").lower()
        combined = composer_text + " " + db_config
        engine = "mysql" if "mysql" in combined else None
        if "pgsql" in combined or "postgres" in combined:
            engine = "postgresql"
        return StackReport(
            language="php", framework="laravel", orm="eloquent", db_engine=engine, evidence=evidence
        )

    gemfile = root / "Gemfile"
    if _is_real_file(gemfile) and _is_real_file(root / "config" / "application.rb"):
        evidence.extend(["Gemfile", "config/application.rb"])
        gem_text = _read_small(gemfile).lower()
        return StackReport(
            language="ruby",
            framework="rails",
            orm="activerecord",
            db_engine="postgresql" if "pg" in gem_text else None,
            evidence=evidence,
        )

    for build_file in ["pom.xml", "build.gradle", "build.gradle.kts"]:
        if _is_real_file(root / build_file):
            evidence.append(build_file)
            text = _read_small(root / build_file).lower()
            engine = "postgresql" if "postgres" in text else ("mysql" if "mysql" in text else None)
            return StackReport(
                language="java",
                framework="spring",
                orm="jpa",
                db_engine=engine,
                evidence=evidence,
            )

    csproj = find_any("*.csproj")
    if csproj:
        evidence.append(csproj[0].name)
        return StackReport(language="csharp", framework="dotnet", orm="efcore", evidence=evidence)

    sql_files = find_any("*.sql") + find_any("**/*.sql")
    if sql_files:
        evidence.append("sql:" + sql_files[0].name)
        return StackReport(language="sql", framework="unknown", orm="raw-sql", evidence=evidence)

    return StackReport()
