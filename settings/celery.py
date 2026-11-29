import os

from celery import Celery

from settings.conf import get_settings_module

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    get_settings_module(),
)

app = Celery("blog")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
