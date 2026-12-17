import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("asc")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "resync-connections-daily": {
        "task": "apps.ingestion.tasks.resync_all_connections",
        "schedule": crontab(hour=3, minute=0),
    },
}
