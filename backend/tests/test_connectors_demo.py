from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.chat.connectors.base import CustomerRef
from apps.chat.connectors.demo_store import DemoStoreConnector
from apps.chat.connectors.noop import NoopConnector
from apps.chat.connectors.registry import get_connector
from apps.orders.models import Order, OrderItem
from apps.orders.services import generate_order_number
from apps.tenants.models import Business, BusinessMember, WidgetKey
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_data(business, owner_user):
    business.is_demo_store = True
    business.save(update_fields=["is_demo_store"])
    BusinessMember.objects.create(business=business, user=owner_user, role="owner")
    category = Category.objects.create(name="Men", slug="men-conn")
    brand = Brand.objects.create(name="Aarong", slug="aarong-conn")
    product = Product.objects.create(
        category=category,
        brand=brand,
        name="Cotton Panjabi",
        name_bn="কটন পাঞ্জাবি",
        slug="panjabi-conn",
    )
    variant = ProductVariant.objects.create(
        product=product,
        size="M",
        color="White",
        sku="CONN-PAN-M",
        price=Decimal("1200"),
        sale_price=Decimal("1000"),
        stock=7,
    )
    out_variant = ProductVariant.objects.create(
        product=product, size="L", color="Blue", sku="CONN-PAN-L", price=Decimal("1300"), stock=0
    )
    customer = make_user("customer-conn@example.com", "Customer")
    today = timezone.localdate()
    order = Order.objects.create(
        order_number=generate_order_number(),
        user=customer,
        status="shipped",
        payment_status="cod_pending",
        payment_method="cod",
        courier_name="Pathao",
        tracking_number="PTH-1001",
        estimated_delivery=today + timedelta(days=2),
        shipping_full_name="Customer",
        shipping_phone="+8801712345678",
        shipping_email="customer-conn@example.com",
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_upazila="Dhanmondi",
        shipping_details="House 1",
        subtotal=Decimal("2000.00"),
        shipping_fee=Decimal("60.00"),
        total=Decimal("2060.00"),
    )
    OrderItem.objects.create(
        order=order,
        variant=variant,
        product_name=product.name,
        variant_label="M / White",
        sku=variant.sku,
        quantity=2,
        unit_price=Decimal("1000.00"),
        line_total=Decimal("2000.00"),
    )
    return {
        "business": business,
        "product": product,
        "variant": variant,
        "out_variant": out_variant,
        "customer": customer,
        "order": order,
    }


def test_get_order_maps_status_items_tracking_and_contact(demo_data):
    connector = DemoStoreConnector(demo_data["business"])
    order = demo_data["order"]
    info = connector.get_order(f"  {order.order_number.lower()} ")
    assert info is not None
    assert info.order_ref == order.order_number
    assert info.status == "shipped"
    assert info.payment_status == "cod_pending"
    assert info.total == Decimal("2060.00") and info.currency == "BDT"
    assert info.courier_name == "Pathao" and info.tracking_number == "PTH-1001"
    assert info.estimated_delivery == order.estimated_delivery
    assert info.customer_phone == "+8801712345678"
    assert info.customer_email == "customer-conn@example.com"
    assert info.shipping_city == "Dhaka"
    assert len(info.items) == 1
    assert info.items[0].product_name == "Cotton Panjabi"
    assert info.items[0].quantity == 2
    assert info.items[0].line_total == Decimal("2000.00")
    assert connector.get_order("ORD-1999-999999") is None


def test_list_recent_orders_by_phone_or_email_limited_to_five(demo_data):
    connector = DemoStoreConnector(demo_data["business"])
    order = demo_data["order"]
    customer = demo_data["customer"]
    for i in range(6):
        Order.objects.create(
            order_number=generate_order_number(),
            user=customer,
            shipping_full_name="C",
            shipping_phone="01712345678" if i % 2 else "+8801712345678",
            shipping_email="customer-conn@example.com",
            shipping_division="Dhaka",
            shipping_district="Dhaka",
            shipping_details="X",
            total=Decimal("100.00"),
        )
    by_phone = connector.list_recent_orders(CustomerRef(phone="01712345678"))
    assert len(by_phone) == 5
    by_email = connector.list_recent_orders(CustomerRef(email="CUSTOMER-CONN@example.com"))
    assert len(by_email) == 5
    matching = set(
        Order.objects.filter(shipping_email="customer-conn@example.com").values_list(
            "order_number", flat=True
        )
    )
    assert {item.order_ref for item in by_phone} <= matching
    assert {item.order_ref for item in by_email} <= matching
    returned_ids = {item.order_ref for item in by_email}
    assert order.order_number not in returned_ids
    assert connector.list_recent_orders(CustomerRef()) == []


def test_search_products_bangla_and_english(demo_data):
    connector = DemoStoreConnector(demo_data["business"])
    english = connector.search_products("Panjabi")
    assert len(english) == 1
    info = english[0]
    assert info.name == "Cotton Panjabi" and info.name_bn == "কটন পাঞ্জাবি"
    assert info.price == Decimal("1000.00")
    assert info.stock == 7 and info.in_stock is True
    bangla = connector.search_products("পাঞ্জাবি")
    assert [p.ref for p in bangla] == [info.ref]
    assert connector.search_products("nonexistent") == []


def test_get_product_and_check_stock_by_id_slug_and_sku(demo_data):
    connector = DemoStoreConnector(demo_data["business"])
    product = demo_data["product"]
    by_id = connector.get_product(str(product.id))
    by_slug = connector.get_product("panjabi-conn")
    by_sku = connector.get_product("CONN-PAN-M")
    assert by_id.ref == by_slug.ref == str(product.id)
    assert by_sku.ref == "CONN-PAN-M"
    assert by_sku.price == Decimal("1000.00") and by_sku.stock == 7
    assert by_slug.in_stock is True
    stock = connector.check_stock("CONN-PAN-M")
    assert stock is not None and stock.stock == 7 and stock.in_stock is True
    assert connector.check_stock("CONN-PAN-L").in_stock is False
    assert connector.get_product("unknown") is None


def test_registry_returns_demo_only_for_demo_business_else_noop(demo_data, other_business):
    assert isinstance(get_connector(demo_data["business"]), DemoStoreConnector)
    assert isinstance(get_connector(other_business), NoopConnector)
    noop = get_connector(other_business)
    assert noop.get_order("X") is None
    assert noop.list_recent_orders(CustomerRef(phone="01712345678")) == []
    assert noop.search_products("a") == []
    assert noop.get_product("1") is None
    assert noop.check_stock("1") is None


def test_demo_connector_refuses_non_demo_business(other_business):
    with pytest.raises(PermissionError):
        DemoStoreConnector(other_business)


def test_seed_creates_demo_business_owner_membership_and_widget_key():
    call_command("seed_demo_store")
    business = Business.objects.get(slug="demo-store")
    assert business.is_demo_store is True
    owner = business.members.get(user__email="owner@demo.local")
    assert owner.role == "owner"
    assert WidgetKey.objects.filter(business=business, is_active=True).exists()
    assert isinstance(get_connector(business), DemoStoreConnector)
    call_command("seed_demo_store", "--reset")
    assert Business.objects.filter(slug="demo-store").count() == 1
    refreshed = Business.objects.get(slug="demo-store")
    assert refreshed.is_demo_store is True
    assert BusinessMember.objects.filter(business=refreshed).count() == 1
    assert WidgetKey.objects.filter(business=refreshed, is_active=True).exists()
