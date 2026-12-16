from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def catalog_data():
    men = Category.objects.create(name="Men", name_bn="পুরুষ", slug="men")
    shirts = Category.objects.create(name="Shirts", name_bn="শার্ট", slug="shirts", parent=men)
    women = Category.objects.create(name="Women", name_bn="মহিলা", slug="women")
    brand = Brand.objects.create(name="Aarong", name_bn="আড়ং", slug="aarong")
    panjabi = Product.objects.create(
        category=shirts,
        brand=brand,
        name="Cotton Panjabi",
        name_bn="কটন জামা",
        slug="cotton-panjabi",
        description="Soft cotton",
        description_bn="নরম সুতি",
    )
    ProductVariant.objects.create(
        product=panjabi,
        size="M",
        color="White",
        sku="PAN-M-W",
        price=Decimal("1200"),
        sale_price=Decimal("1000"),
        stock=5,
    )
    ProductVariant.objects.create(
        product=panjabi,
        size="L",
        color="Blue",
        sku="PAN-L-B",
        price=Decimal("1500"),
        sale_price=None,
        stock=0,
    )
    ProductImage.objects.create(
        product=panjabi,
        image="products/panjabi.jpg",
        alt_text="Panjabi",
        is_primary=True,
        sort_order=0,
    )
    saree = Product.objects.create(
        category=women,
        brand=brand,
        name="Silk Saree",
        name_bn="সিল্ক শাড়ি",
        slug="silk-saree",
    )
    ProductVariant.objects.create(
        product=saree, size="Free", color="Red", sku="SAR-F-R", price=Decimal("3000"), stock=2
    )
    ProductImage.objects.create(
        product=saree, image="products/saree.jpg", is_primary=True, sort_order=0
    )
    soldout = Product.objects.create(
        category=men, name="Soldout Kurta", name_bn="কুর্তা", slug="soldout-kurta"
    )
    ProductVariant.objects.create(
        product=soldout, size="M", color="Black", sku="KUR-M", price=Decimal("700"), stock=0
    )
    hidden = Product.objects.create(
        category=men, name="Hidden", name_bn="লুকানো", slug="hidden", is_active=False
    )
    ProductVariant.objects.create(
        product=hidden, size="M", color="Black", sku="HID-M", price=Decimal("500"), stock=9
    )
    return {
        "men": men,
        "shirts": shirts,
        "women": women,
        "brand": brand,
        "panjabi": panjabi,
        "saree": saree,
        "soldout": soldout,
        "hidden": hidden,
    }


def by_slug(results, slug):
    return next(item for item in results if item["slug"] == slug)


def test_product_list_hides_inactive_and_returns_price_from_thumbnail(client, catalog_data):
    r = client.get("/api/v1/products/")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    slugs = {item["slug"] for item in body["results"]}
    assert "hidden" not in slugs
    panjabi = by_slug(body["results"], "cotton-panjabi")
    assert Decimal(panjabi["price_from"]) == Decimal("1000.00")
    assert panjabi["thumbnail"].endswith("/media/products/panjabi.jpg")
    assert panjabi["name_bn"] == "কটন জামা"


def test_search_matches_bangla_name(client, catalog_data):
    r = client.get("/api/v1/products/", {"search": "জামা"})
    assert r.status_code == 200
    assert [i["slug"] for i in r.json()["results"]] == ["cotton-panjabi"]


def test_filter_category_includes_child_categories(client, catalog_data):
    r = client.get("/api/v1/products/", {"category": "men"})
    slugs = {i["slug"] for i in r.json()["results"]}
    assert slugs == {"cotton-panjabi", "soldout-kurta"}
    r2 = client.get("/api/v1/products/", {"category": "women"})
    assert [i["slug"] for i in r2.json()["results"]] == ["silk-saree"]
    r3 = client.get("/api/v1/products/", {"category": "nope"})
    assert r3.json()["results"] == []


def test_filter_price_color_size_and_in_stock(client, catalog_data):
    def slugs(params):
        return {i["slug"] for i in client.get("/api/v1/products/", params).json()["results"]}

    assert slugs({"max_price": 1500}) == {"cotton-panjabi", "soldout-kurta"}
    assert slugs({"min_price": 1500}) == {"silk-saree"}
    assert slugs({"min_price": 1000, "max_price": 1500}) == {"cotton-panjabi"}
    assert slugs({"color": "Blue"}) == {"cotton-panjabi"}
    assert slugs({"size": "Free"}) == {"silk-saree"}
    assert slugs({"in_stock": "true"}) == {"cotton-panjabi", "silk-saree"}
    assert slugs({"in_stock": "false"}) == {"soldout-kurta"}


def test_ordering_price_asc_desc_and_pagination(client, catalog_data):
    asc = [
        i["slug"] for i in client.get("/api/v1/products/", {"ordering": "price"}).json()["results"]
    ]
    assert asc == ["soldout-kurta", "cotton-panjabi", "silk-saree"]
    desc = [
        i["slug"] for i in client.get("/api/v1/products/", {"ordering": "-price"}).json()["results"]
    ]
    assert desc == ["silk-saree", "cotton-panjabi", "soldout-kurta"]
    page = client.get("/api/v1/products/", {"page_size": 2}).json()
    assert page["count"] == 3
    assert len(page["results"]) == 2
    assert page["next"] is not None


def test_product_detail_nests_variants_and_images(client, catalog_data):
    r = client.get("/api/v1/products/cotton-panjabi/")
    assert r.status_code == 200
    body = r.json()
    assert len(body["variants"]) == 2
    prices = {v["sku"]: Decimal(v["effective_price"]) for v in body["variants"]}
    assert prices == {"PAN-M-W": Decimal("1000.00"), "PAN-L-B": Decimal("1500.00")}
    assert len(body["images"]) == 1
    assert body["category"]["slug"] == "shirts"
    assert body["brand"]["slug"] == "aarong"
    assert client.get("/api/v1/products/hidden/").status_code == 404


def test_invalid_ordering_falls_back(client, catalog_data):
    r = client.get("/api/v1/products/", {"ordering": "evil;drop"})
    assert r.status_code == 200
    assert r.json()["count"] == 3


def test_categories_and_brands_list(client, catalog_data):
    cats = client.get("/api/v1/categories/").json()
    assert cats["count"] == 3
    shirts = next(c for c in cats["results"] if c["slug"] == "shirts")
    assert shirts["parent"] == catalog_data["men"].id
    brands = client.get("/api/v1/brands/").json()
    assert brands["count"] == 1
    assert brands["results"][0]["name_bn"] == "আড়ং"
