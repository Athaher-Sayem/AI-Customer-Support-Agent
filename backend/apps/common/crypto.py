from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from django import forms
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


@lru_cache(maxsize=4)
def _fernet(key: str) -> Fernet:
    try:
        return Fernet(key.encode("ascii"))
    except Exception as exc:  # noqa: BLE001
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY must be a valid Fernet key.") from exc


def ensure_dev_field_key(path: str | Path) -> str:
    """Return a persistent dev Fernet key, creating the file (mode 600) when missing."""
    target = Path(path)
    if target.is_file():
        existing = target.read_text(encoding="ascii").strip()
        if existing:
            return existing
    target.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key().decode("ascii")
    target.write_text(key, encoding="ascii")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return key


def get_fernet() -> Fernet:
    key = (getattr(settings, "FIELD_ENCRYPTION_KEY", "") or "").strip()
    if not key:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY is not configured. Generate one with: "
            'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    return _fernet(key)


class EncryptedTextField(models.TextField):
    """Fernet-encrypted text field; plaintext never appears in the database or repr."""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        return get_fernet().encrypt(str(value).encode("utf-8")).decode("ascii")

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        try:
            return get_fernet().decrypt(str(value).encode("ascii")).decode("utf-8")
        except InvalidToken:
            return ""

    def formfield(self, **kwargs):
        defaults = {"widget": forms.PasswordInput(render_value=False)}
        defaults.update(kwargs)
        return super().formfield(**defaults)
