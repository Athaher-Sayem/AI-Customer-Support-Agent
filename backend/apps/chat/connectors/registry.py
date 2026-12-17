from .base import BaseConnector
from .demo_store import DemoStoreConnector
from .noop import NoopConnector


def get_connector(business) -> BaseConnector:
    from apps.ingestion.models import DataSourceConnection, SchemaMapping

    connection = (
        DataSourceConnection.objects.for_business(business)
        .filter(status="confirmed")
        .order_by("-updated_at", "-id")
        .first()
    )
    if (
        connection is not None
        and SchemaMapping.objects.for_business(business)
        .filter(connection=connection, confirmed=True)
        .exists()
    ):
        from .mapped_db import MappedDatabaseConnector

        return MappedDatabaseConnector(business, connection)
    if getattr(business, "is_demo_store", False):
        return DemoStoreConnector(business)
    return NoopConnector()
