import os
import secrets
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODE = os.environ.get(
    "TA_MODE", "desktop" if getattr(sys, "frozen", False) else "development"
)
if MODE not in {"development", "desktop", "server", "test"}:
    raise RuntimeError("TA_MODE must be development, desktop, server or test")
if MODE == "server" and not os.environ.get("TA_DATA_DIR"):
    raise RuntimeError("Set TA_DATA_DIR to an independent server data directory")

default_data = BASE_DIR.parent / "data"
if MODE == "desktop":
    default_data = Path(os.environ["LOCALAPPDATA"]) / "TeacherAssistant" / "Data"
DATA_DIR = Path(os.environ.get("TA_DATA_DIR", default_data)).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = os.environ.get("TA_SECRET_KEY", "")
if MODE == "server" and not SECRET_KEY:
    raise RuntimeError("Set TA_SECRET_KEY for the server instance")
if not SECRET_KEY:
    key_file = DATA_DIR / "secret.key"
    try:
        with key_file.open("x", encoding="utf-8") as output:
            output.write(secrets.token_urlsafe(64))
    except FileExistsError:
        pass
    SECRET_KEY = key_file.read_text(encoding="utf-8").strip()

DEBUG = MODE == "development"
ALLOWED_HOSTS = [
    value.strip()
    for value in os.environ.get("TA_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if value.strip()
]
CSRF_TRUSTED_ORIGINS = [
    value.strip()
    for value in os.environ.get("TA_CSRF_TRUSTED_ORIGINS", "").split(",")
    if value.strip()
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_TZ = True

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "apps.accounts",
    "apps.classes",
    "apps.students",
    "apps.files",
    "apps.events",
    "apps.parentinfo",
    "apps.classaffairs",
    "apps.documents",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if MODE == "server":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PGDATABASE", "teacher_assistant"),
            "USER": os.environ.get("PGUSER", "teacher_assistant"),
            "PASSWORD": os.environ.get("PGPASSWORD", ""),
            "HOST": os.environ.get("PGHOST", "127.0.0.1"),
            "PORT": os.environ.get("PGPORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": DATA_DIR / "teacher.sqlite3",
            "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.permissions.SessionAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": ["apps.accounts.permissions.AuthenticatedRole"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "config.views.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = MODE == "server"
CSRF_COOKIE_SECURE = MODE == "server"
SESSION_COOKIE_AGE = 12 * 60 * 60
CSRF_FAILURE_VIEW = "config.views.csrf_failure"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
MAX_ATTACHMENT_BYTES = int(
    os.environ.get("TA_MAX_ATTACHMENT_BYTES", str(50 * 1024 * 1024))
)
WEB_DIR = BASE_DIR / "web"
if not WEB_DIR.exists():
    WEB_DIR = BASE_DIR.parent / "frontend" / "dist"
STATIC_URL = "/assets/"
STATIC_ROOT = WEB_DIR / "assets"
WHITENOISE_MAX_AGE = 31536000
WHITENOISE_USE_FINDERS = False
