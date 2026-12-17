import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_every_settings_env_var_is_documented_in_env_example():
    settings_dir = ROOT / "backend" / "config" / "settings"
    used = set()
    for path in settings_dir.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        used.update(re.findall(r'env(?:_bool|_list)?\(\s*"([A-Z0-9_]+)"', text))
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    documented = set(re.findall(r"^([A-Z0-9_]+)=", example, re.M))
    missing = sorted(used - documented)
    assert not missing, f"Missing from .env.example: {missing}"


def test_readme_images_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme)
    assert images, "README should include at least one screenshot"
    for image in images:
        assert (ROOT / image).is_file(), f"README image missing: {image}"


def test_env_file_is_gitignored():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in ignore.splitlines() or ".env\n" in ignore or "/.env" in ignore
