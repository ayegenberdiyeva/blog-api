"""Local development uses SQLite."""

from settings.base import *  # noqa: F403
from settings.base import BASE_DIR
from settings.conf import config

DEBUG = True
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Enable query logging only while checking admin query counts.
if config("BLOG_SQL_DEBUG", default=False, cast=bool):
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {"django.db.backends": {"handlers": ["console"], "level": "DEBUG"}},
    }

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
