import os
from datetime import timedelta
from pathlib import Path

from corsheaders.defaults import default_headers as cors_default_headers
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BASE_DIR.parent

load_dotenv(REPO_ROOT / ".env")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "django_filters",
    "drf_spectacular",
    "apps.common",
    "apps.accounts",
    "apps.catalog",
    "apps.cart",
    "apps.orders",
    "apps.payments",
    "apps.reviews",
    "apps.notifications",
    "apps.tenants",
    "apps.knowledge",
    "apps.chat",
    "apps.tickets",
    "apps.ingestion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "asc"),
        "USER": env("POSTGRES_USER", "asc"),
        "PASSWORD": env("POSTGRES_PASSWORD", "asc_dev_password"),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "55432"),
        "CONN_MAX_AGE": 60,
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("bn", "বাংলা")]
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DEFAULT_CURRENCY = "BDT"

EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "25"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@demo.local")
LEADS_NOTIFY_EMAIL = env("LEADS_NOTIFY_EMAIL", "owner@demo.local")
DASHBOARD_URL = env("DASHBOARD_URL", "http://localhost:5173")

CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:5174,http://localhost:5175,http://localhost:4174,http://localhost:8080",
)
CORS_URLS_REGEX = r"^/api/v1/chat/.*$|^/api/v1/public/leads/$"
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_HEADERS = (*cors_default_headers, "x-widget-key", "x-session-token")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
        "rest_framework.filters.SearchFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {
        "widget_session": "20/min",
        "widget_ip": "120/min",
        "widget_key": "120/min",
        "chat_message": "30/min",
        "feedback": "60/min",
        "csat": "10/min",
        "leads": "5/hour",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AI Customer Support Agent API",
    "DESCRIPTION": "Multi-tenant AI customer support platform and demo store API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

UNFOLD = {
    "SITE_TITLE": "AI Customer Support Agent",
    "SITE_HEADER": "AI Customer Support Agent",
    "COLORS": {
        "primary": {
            "50": "#E3F2EC",
            "100": "#C6E5DA",
            "200": "#9BD2C0",
            "300": "#6DBBA3",
            "400": "#43A086",
            "500": "#1F866C",
            "600": "#0E6B57",
            "700": "#0B5747",
            "800": "#084338",
            "900": "#06332B",
            "950": "#04211C",
        },
    },
}

REDIS_URL = env("REDIS_URL", "redis://localhost:56379/0")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", REDIS_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True

LLM_BASE_URL = env("LLM_BASE_URL", "https://opencode.ai/inference/go/openai/v1")
LLM_API_KEY = env("LLM_API_KEY", "")
LLM_MODEL = env("LLM_MODEL", "deepseek-v4.1-flash")
LLM_MODELS_URL = env("LLM_MODELS_URL", "https://opencode.ai/inference/go/v1/models")
LLM_TIMEOUT_SECONDS = int(env("LLM_TIMEOUT_SECONDS", "60"))
LLM_MAX_TOOL_ITERATIONS = int(env("LLM_MAX_TOOL_ITERATIONS", "4"))
LLM_TOOL_MODE = env("LLM_TOOL_MODE", "native")

EMBEDDING_PROVIDER = env("EMBEDDING_PROVIDER", "api")
EMBEDDING_MODEL = env("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIM = int(env("EMBEDDING_DIM", "1024"))
EMBEDDING_API_BASE_URL = env("EMBEDDING_API_BASE_URL", LLM_BASE_URL)
EMBEDDING_API_KEY = env("EMBEDDING_API_KEY", "")

RAG_TOP_K = int(env("RAG_TOP_K", "5"))
RAG_MIN_SIMILARITY = float(env("RAG_MIN_SIMILARITY", "0.30"))
RAG_MIN_CONFIDENCE = float(env("RAG_MIN_CONFIDENCE", "0.55"))
UNANSWERED_CLUSTER_SIMILARITY = float(env("UNANSWERED_CLUSTER_SIMILARITY", "0.85"))
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", "")

KNOWLEDGE_MAX_UPLOAD_MB = int(env("KNOWLEDGE_MAX_UPLOAD_MB", "10"))
INGESTION_MAX_REPO_MB = int(env("INGESTION_MAX_REPO_MB", "200"))
INGESTION_MAX_FILES = int(env("INGESTION_MAX_FILES", "20000"))
INGESTION_CLONE_TIMEOUT_SECONDS = int(env("INGESTION_CLONE_TIMEOUT_SECONDS", "60"))
INGESTION_DB_STATEMENT_TIMEOUT_MS = int(env("INGESTION_DB_STATEMENT_TIMEOUT_MS", "5000"))

PAYMENT_WEBHOOK_SECRET = env("PAYMENT_WEBHOOK_SECRET", "")
BKASH_BASE_URL = env("BKASH_BASE_URL", "https://tokenized.sandbox.bka.sh/v1.2.0")
BKASH_APP_KEY = env("BKASH_APP_KEY", "")
BKASH_APP_SECRET = env("BKASH_APP_SECRET", "")
BKASH_USERNAME = env("BKASH_USERNAME", "")
BKASH_PASSWORD = env("BKASH_PASSWORD", "")
SSLCOMMERZ_BASE_URL = env("SSLCOMMERZ_BASE_URL", "https://sandbox.sslcommerz.com")
SSLCOMMERZ_STORE_ID = env("SSLCOMMERZ_STORE_ID", "")
SSLCOMMERZ_STORE_PASSWORD = env("SSLCOMMERZ_STORE_PASSWORD", "")
