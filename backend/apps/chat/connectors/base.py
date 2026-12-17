from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class CustomerRef:
    phone: str | None = None
    email: str | None = None


@dataclass(frozen=True)
class OrderItemInfo:
    product_name: str
    variant_label: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


@dataclass(frozen=True)
class OrderInfo:
    order_ref: str
    status: str
    payment_status: str
    total: Decimal
    currency: str
    items: list[OrderItemInfo] = field(default_factory=list)
    courier_name: str | None = None
    tracking_number: str | None = None
    estimated_delivery: date | None = None
    placed_at: datetime | None = None
    customer_phone: str = ""
    customer_email: str = ""
    shipping_city: str | None = None


@dataclass(frozen=True)
class ProductInfo:
    ref: str
    name: str
    name_bn: str
    price: Decimal | None = None
    stock: int | None = None
    in_stock: bool | None = None


class ConnectorUnavailable(Exception):
    """The store data source could not be queried safely."""


class MappingDriftError(Exception):
    """A confirmed mapping no longer matches the canonical schema."""


class BaseConnector(ABC):
    @abstractmethod
    def get_order(self, order_ref: str) -> OrderInfo | None: ...

    @abstractmethod
    def list_recent_orders(self, customer: CustomerRef) -> list[OrderInfo]: ...

    @abstractmethod
    def search_products(self, query: str) -> list[ProductInfo]: ...

    @abstractmethod
    def get_product(self, ref: str) -> ProductInfo | None: ...

    @abstractmethod
    def check_stock(self, ref: str) -> ProductInfo | None: ...
