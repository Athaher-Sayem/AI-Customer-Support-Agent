from celery import shared_task

from .models import DataSourceConnection


@shared_task
def run_connection_pipeline_task(connection_id: int) -> str:
    from .pipeline import run_pipeline

    return run_pipeline(connection_id)


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=2)
def resync_connection_task(connection_id: int) -> dict:
    from .resync import resync_connection

    return resync_connection(connection_id)


@shared_task
def resync_all_connections() -> int:
    ids = list(
        DataSourceConnection.objects.filter(
            status="confirmed", business__is_active=True
        ).values_list("id", flat=True)
    )
    for connection_id in ids:
        resync_connection_task.delay(connection_id)
    return len(ids)
