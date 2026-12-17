from .base import BaseConnector, CustomerRef, OrderInfo, ProductInfo


class NoopConnector(BaseConnector):
    def get_order(self, order_ref: str) -> OrderInfo | None:
        return None

    def list_recent_orders(self, customer: CustomerRef) -> list[OrderInfo]:
        return []

    def search_products(self, query: str) -> list[ProductInfo]:
        return []

    def get_product(self, ref: str) -> ProductInfo | None:
        return None

    def check_stock(self, ref: str) -> ProductInfo | None:
        return None
