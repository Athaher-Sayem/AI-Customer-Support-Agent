from .base import BaseConnector
from .demo_store import DemoStoreConnector
from .noop import NoopConnector


def get_connector(business) -> BaseConnector:
    if getattr(business, "is_demo_store", False):
        return DemoStoreConnector(business)
    return NoopConnector()
