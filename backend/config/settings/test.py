import tempfile
from pathlib import Path

from .dev import *  # noqa: F401,F403

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        key: "100000/min" for key in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]  # noqa: F405
    },
}

DEBUG = False
SECRET_KEY = "test-insecure-secret-key-with-at-least-32-bytes"
FIELD_ENCRYPTION_KEY = "tBAnYKzCUUSqq-gpaAOSt7pu2Ey9IREYkj5NPbqQXkk="
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "asc-test-cache",
    }
}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
MEDIA_ROOT = Path(tempfile.gettempdir()) / "asc-test-media"
