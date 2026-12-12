import os
from urllib.parse import parse_qsl, unquote, urlsplit

from config.settings import *  # noqa: F403


database_url = os.getenv("DATABASE_URL")
if not database_url or not database_url.startswith(("postgresql://", "postgres://")):
    raise ValueError("DATABASE_URL must point to the dedicated PostgreSQL database.")

connection = urlsplit(database_url)
if not connection.hostname or not connection.path.lstrip("/") or not connection.username:
    raise ValueError("DATABASE_URL must include the PostgreSQL host, user, and database.")

options = dict(parse_qsl(connection.query))
if options.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
    options["sslmode"] = "require"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": connection.hostname,
        "PORT": connection.port or 5432,
        "NAME": unquote(connection.path.lstrip("/")),
        "USER": unquote(connection.username),
        "PASSWORD": unquote(connection.password or ""),
        "OPTIONS": options,
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    },
}
DEBUG = False
ALLOW_CONSOLE_AUTH_EMAIL = False
if (EMAIL_VERIFICATION_REQUIRED or BREVO_API_KEY) and (not BREVO_API_KEY or not os.getenv("AFTERHOURS_EMAIL_FROM")):  # noqa: F405
    raise ValueError("Live authentication email requires BREVO_API_KEY and AFTERHOURS_EMAIL_FROM.")
ROOT_URLCONF = "config.production_urls"
external_host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if external_host:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, external_host]  # noqa: F405
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600
CSRF_TRUSTED_ORIGINS = comma_separated_env("DJANGO_CSRF_TRUSTED_ORIGINS", "")  # noqa: F405

STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405
MIDDLEWARE = [MIDDLEWARE[0], "whitenoise.middleware.WhiteNoiseMiddleware", *MIDDLEWARE[1:]]  # noqa: F405
