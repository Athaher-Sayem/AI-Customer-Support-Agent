import os
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Address
from apps.cart.models import Cart, CartItem, WishlistItem
from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductImage,
    ProductVariant,
    StockMovement,
)
from apps.orders.models import (
    Coupon,
    Order,
    OrderItem,
    OrderSequence,
    OrderStatusHistory,
    ShippingZone,
)
from apps.orders.services import generate_order_number
from apps.payments.models import Payment
from apps.reviews.models import Review
from apps.tenants.models import Business, BusinessMember, WidgetKey

User = get_user_model()

CATEGORY_DATA = [
    (
        "Men's Fashion",
        "পুরুষ ফ্যাশন",
        "mens-fashion",
        [
            ("Cotton Panjabi", "কটন পাঞ্জাবি", 1850),
            ("Slim Fit Shirt", "স্লিম ফিট শার্ট", 1250),
            ("Denim Jeans", "ডেনিম জিন্স", 1650),
            ("Formal Blazer", "ফরমাল ব্লেজার", 4200),
            ("Casual Polo", "ক্যাজুয়াল পোলো", 850),
        ],
    ),
    (
        "Women's Fashion",
        "নারী ফ্যাশন",
        "womens-fashion",
        [
            ("Silk Saree", "সিল্ক শাড়ি", 3200),
            ("Cotton Three Piece", "কটন থ্রি-পিস", 2100),
            ("Embroidered Kurta", "এমব্রয়ডারি কুর্তা", 1450),
            ("Georgette Dupatta", "জর্জেট ওড়না", 650),
            ("Printed Abaya", "প্রিন্টেড আবায়া", 2400),
        ],
    ),
    (
        "Electronics",
        "ইলেকট্রনিক্স",
        "electronics",
        [
            ("Wireless Earbuds", "ওয়্যারলেস ইয়ারবাডস", 2200),
            ("Power Bank 20000mAh", "পাওয়ার ব্যাংক ২০০০০mAh", 1950),
            ("Smart LED Bulb", "স্মার্ট এলইডি বাল্ব", 650),
            ("Bluetooth Speaker", "ব্লুটুথ স্পিকার", 2750),
            ("Smart Watch", "স্মার্ট ওয়াচ", 3800),
        ],
    ),
    (
        "Home & Living",
        "হোম ও লিভিং",
        "home-living",
        [
            ("Non-stick Frying Pan", "নন-স্টিক ফ্রায়িং প্যান", 1150),
            ("Cotton Bedsheet", "কটন বেডশিট", 1750),
            ("Ceramic Dinner Set", "সিরামিক ডিনার সেট", 2950),
            ("Storage Basket", "স্টোরেজ বাস্কেট", 550),
            ("Table Lamp", "টেবিল ল্যাম্প", 1350),
        ],
    ),
    (
        "Beauty & Care",
        "বিউটি ও কেয়ার",
        "beauty-care",
        [
            ("Aloe Face Wash", "অ্যালো ফেস ওয়াশ", 420),
            ("Coconut Hair Oil", "নারিকেল তেল", 320),
            ("Herbal Soap", "হারবাল সাবান", 180),
            ("Lip Balm", "লিপ বাম", 250),
            ("Sunscreen Lotion", "সানস্ক্রিন লোশন", 780),
        ],
    ),
    (
        "Grocery",
        "মুদি",
        "grocery",
        [
            ("Premium Miniket Rice 5kg", "প্রিমিয়াম মিনিকেট চাল ৫ কেজি", 780),
            ("Mustard Oil 1L", "সরিষার তেল ১ লিটার", 360),
            ("Sundarban Honey 500g", "সুন্দরবনের মধু ৫০০ গ্রাম", 950),
            ("Premium Tea 400g", "প্রিমিয়াম চা ৪০০ গ্রাম", 620),
            ("Khejurer Gur 500g", "খেজুরের গুড় ৫০০ গ্রাম", 480),
        ],
    ),
    (
        "Books",
        "বই",
        "books",
        [
            ("Bangla Grammar", "বাংলা ব্যাকরণ", 350),
            ("Programming in Python", "পাইথন প্রোগ্রামিং", 720),
            ("Modern History of Bangladesh", "বাংলাদেশের আধুনিক ইতিহাস", 540),
            ("Children's Story Collection", "শিশুতোষ গল্প সংকলন", 410),
            ("Business & Entrepreneurship", "ব্যবসা ও উদ্যোক্তা", 650),
        ],
    ),
    (
        "Sports & Outdoors",
        "খেলাধুলা",
        "sports-outdoors",
        [
            ("Cricket Bat", "ক্রিকেট ব্যাট", 4500),
            ("Football", "ফুটবল", 1200),
            ("Yoga Mat", "যোগব্যায়াম ম্যাট", 850),
            ("Badminton Racket", "ব্যাডমিন্টন র্যাকেট", 1900),
            ("Cycle Helmet", "সাইকেল হেলমেট", 1600),
        ],
    ),
]

BRAND_DATA = [
    ("Aarong", "আড়ং", "aarong"),
    ("Walton", "ওয়ালটন", "walton"),
    ("Pran", "প্রাণ", "pran"),
    ("Bata", "বাটা", "bata"),
    ("RFL", "আরএফএল", "rfl"),
]

VARIANT_TEMPLATES = [("M", "White"), ("L", "Blue"), ("XL", "Black")]

DISTRICT_DATA = [
    ("Dhaka", "Dhaka"),
    ("Dhaka", "Gazipur"),
    ("Chattogram", "Chattogram"),
    ("Sylhet", "Sylhet"),
    ("Khulna", "Khulna"),
    ("Rajshahi", "Rajshahi"),
]

STATUS_COUNTS = [
    ("pending", 6),
    ("confirmed", 6),
    ("processing", 6),
    ("shipped", 8),
    ("out_for_delivery", 6),
    ("delivered", 18),
    ("cancelled", 4),
    ("returned", 3),
    ("refunded", 3),
]

STATUS_PATHS = {
    "pending": ["pending"],
    "confirmed": ["pending", "confirmed"],
    "processing": ["pending", "confirmed", "processing"],
    "shipped": ["pending", "confirmed", "processing", "shipped"],
    "out_for_delivery": ["pending", "confirmed", "processing", "shipped", "out_for_delivery"],
    "delivered": [
        "pending",
        "confirmed",
        "processing",
        "shipped",
        "out_for_delivery",
        "delivered",
    ],
    "cancelled": ["pending", "confirmed", "cancelled"],
    "returned": [
        "pending",
        "confirmed",
        "processing",
        "shipped",
        "out_for_delivery",
        "delivered",
        "returned",
    ],
    "refunded": [
        "pending",
        "confirmed",
        "processing",
        "shipped",
        "out_for_delivery",
        "delivered",
        "returned",
        "refunded",
    ],
}

TRACKED_STATUSES = {"shipped", "out_for_delivery", "delivered", "returned", "refunded"}


class Command(BaseCommand):
    help = "Seed the demo e-commerce store with deterministic Bangla + English data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing store data before seeding.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            self._reset()
        elif (
            User.objects.filter(email="owner@demo.local").exists()
            and Product.objects.count() == 40
            and Order.objects.count() == 60
        ):
            self.stdout.write("Demo store already seeded; nothing to do.")
            return
        with transaction.atomic():
            self._seed()
        self.stdout.write(
            self.style.SUCCESS(
                "Seeded demo store: 8 categories, 40 products, 20 customers, 60 orders."
            )
        )

    def _reset(self):
        Payment.objects.all().delete()
        Review.objects.all().delete()
        StockMovement.objects.all().delete()
        OrderStatusHistory.objects.all().delete()
        OrderItem.objects.all().delete()
        Order.objects.all().delete()
        WishlistItem.objects.all().delete()
        CartItem.objects.all().delete()
        Cart.objects.all().delete()
        ProductImage.objects.all().delete()
        ProductVariant.objects.all().delete()
        Product.objects.all().delete()
        Brand.objects.all().delete()
        Category.objects.all().delete()
        Coupon.objects.all().delete()
        ShippingZone.objects.all().delete()
        OrderSequence.objects.all().delete()
        Address.objects.all().delete()
        Business.objects.filter(slug="demo-store").delete()
        User.objects.filter(email__endswith="@demo.local").delete()

    def _seed(self):
        rng = random.Random(42)
        now = timezone.now()

        inside = ShippingZone.objects.create(
            name="Inside Dhaka",
            areas=["Dhaka"],
            fee=Decimal("60.00"),
            free_shipping_threshold=Decimal("2000.00"),
        )
        outside = ShippingZone.objects.create(
            name="Outside Dhaka",
            areas=[
                "Chattogram",
                "Sylhet",
                "Khulna",
                "Rajshahi",
                "Barishal",
                "Rangpur",
                "Mymensingh",
            ],
            fee=Decimal("120.00"),
            free_shipping_threshold=Decimal("2000.00"),
        )
        Coupon.objects.create(
            code="WELCOME10",
            discount_type="percent",
            value=Decimal("10"),
            min_order_amount=Decimal("1000"),
            valid_from=now - timedelta(days=30),
            valid_until=now + timedelta(days=365),
            max_uses=100,
        )
        Coupon.objects.create(
            code="FLAT100",
            discount_type="fixed",
            value=Decimal("100"),
            min_order_amount=Decimal("1500"),
            valid_from=now - timedelta(days=30),
            valid_until=now + timedelta(days=365),
            max_uses=50,
        )

        brands = [
            Brand.objects.create(name=name, name_bn=name_bn, slug=slug)
            for name, name_bn, slug in BRAND_DATA
        ]
        categories = []
        variants = []
        product_index = 0
        for cat_name, cat_name_bn, cat_slug, products in CATEGORY_DATA:
            category = Category.objects.create(name=cat_name, name_bn=cat_name_bn, slug=cat_slug)
            categories.append(category)
            for j, (pname, pname_bn, price) in enumerate(products):
                product_index += 1
                brand = brands[product_index % len(brands)]
                product = Product.objects.create(
                    category=category,
                    brand=brand,
                    name=pname,
                    name_bn=pname_bn,
                    slug=f"{cat_slug}-{j + 1}",
                    description=f"{pname} — quality product from {brand.name}.",
                    description_bn=f"{pname_bn} — {brand.name_bn}-এর মানসম্মত পণ্য।",
                )
                ProductImage.objects.create(
                    product=product,
                    image=f"products/seed-{product_index:02d}.jpg",
                    alt_text=pname,
                    is_primary=True,
                    sort_order=0,
                )
                for v_index, (size, color) in enumerate(VARIANT_TEMPLATES):
                    base_price = Decimal(price) + Decimal(v_index * 100)
                    sale_price = None
                    if rng.random() < 0.35:
                        sale_price = (base_price * Decimal("0.9")).quantize(Decimal("0.01"))
                    variant = ProductVariant.objects.create(
                        product=product,
                        size=size,
                        color=color,
                        sku=f"DEMO-{product_index:02d}-{v_index + 1}",
                        price=base_price,
                        sale_price=sale_price,
                        stock=rng.randint(60, 120),
                    )
                    variants.append(variant)

        customers = []
        for i in range(1, 21):
            customer = User.objects.create_user(
                email=f"customer{i:02d}@demo.local",
                password="demo-user-1234",
                full_name=f"গ্রাহক {i:02d}",
                phone=f"017{i:08d}",
            )
            division, district = DISTRICT_DATA[i % len(DISTRICT_DATA)]
            Address.objects.create(
                user=customer,
                label="Home",
                recipient_name=customer.full_name,
                phone=customer.phone,
                division=division,
                district=district,
                upazila="Sadar",
                details=f"House {i}, Road {i % 7 + 1}",
                is_default=True,
            )
            customers.append(customer)

        owner_email = "owner@demo.local"
        owner = User.objects.filter(email=owner_email).first()
        if owner is None:
            owner = User.objects.create_superuser(
                email=owner_email,
                password=os.environ.get("DEMO_OWNER_PASSWORD", "demo-pass-1234"),
                full_name="Demo Store Owner",
            )
        demo_business, _ = Business.objects.update_or_create(
            slug="demo-store",
            defaults={
                "name": "Demo Store",
                "name_bn": "ডেমো স্টোর",
                "is_demo_store": True,
                "escalation_email": "support@demo.local",
            },
        )
        BusinessMember.objects.get_or_create(
            business=demo_business, user=owner, defaults={"role": "owner"}
        )
        WidgetKey.objects.get_or_create(business=demo_business, name="Default")

        status_plan = []
        for status, count in STATUS_COUNTS:
            status_plan.extend([status] * count)
        rng.shuffle(status_plan)

        couriers = ["Pathao", "Steadfast", "RedX"]
        for idx, status in enumerate(status_plan):
            customer = rng.choice(customers)
            address = customer.addresses.first()
            chosen = rng.sample(variants, k=rng.randint(1, 3))
            lines = [(variant, rng.randint(1, 3)) for variant in chosen]
            subtotal = sum(
                (variant.effective_price * qty for variant, qty in lines), Decimal("0.00")
            )
            zone = inside if address.district in inside.areas else outside
            shipping_fee = (
                Decimal("0.00")
                if zone.free_shipping_threshold is not None
                and subtotal >= zone.free_shipping_threshold
                else zone.fee
            )
            total = subtotal + shipping_fee
            tracked = status in TRACKED_STATUSES
            courier = rng.choice(couriers) if tracked else ""
            tracking = (
                f"{courier[:3].upper()}-{idx + 1:04d}-{rng.randint(10000, 99999)}"
                if tracked
                else ""
            )
            if status in {"delivered", "returned", "refunded"}:
                payment_status = "refunded" if status == "refunded" else "paid"
            elif status == "cancelled":
                payment_status = "unpaid"
            else:
                payment_status = "cod_pending"
            order = Order.objects.create(
                order_number=generate_order_number(),
                user=customer,
                status=status,
                payment_status=payment_status,
                payment_method="cod",
                courier_name=courier,
                tracking_number=tracking,
                estimated_delivery=(
                    (now + timedelta(days=rng.randint(2, 6))).date() if tracked else None
                ),
                shipping_full_name=address.recipient_name,
                shipping_phone=address.phone,
                shipping_email=customer.email,
                shipping_division=address.division,
                shipping_district=address.district,
                shipping_upazila=address.upazila,
                shipping_details=address.details,
                subtotal=subtotal,
                discount_total=Decimal("0.00"),
                shipping_fee=shipping_fee,
                total=total,
            )
            for variant, qty in lines:
                unit_price = variant.effective_price
                item = OrderItem.objects.create(
                    order=order,
                    variant=variant,
                    product_name=variant.product.name,
                    variant_label=f"{variant.size} / {variant.color}",
                    sku=variant.sku,
                    quantity=qty,
                    unit_price=unit_price,
                    line_total=unit_price * qty,
                )
                variant.stock -= qty
                variant.save(update_fields=["stock"])
                StockMovement.objects.create(
                    variant=variant,
                    delta=-qty,
                    reason="sale",
                    order_item=item,
                    note=f"Order {order.order_number}",
                )
            for step_index, step_status in enumerate(STATUS_PATHS[status]):
                OrderStatusHistory.objects.create(
                    order=order,
                    status=step_status,
                    note="Order placed" if step_index == 0 else "",
                )
