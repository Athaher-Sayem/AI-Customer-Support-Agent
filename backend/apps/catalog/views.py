from django.db.models import Avg, Count, DecimalField, OuterRef, Prefetch, Subquery
from django.db.models.functions import Coalesce
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, viewsets

from .filters import ProductFilter
from .models import Brand, Category, Product, ProductImage, ProductVariant
from .serializers import (
    BrandSerializer,
    CategorySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
)


def price_from_subquery():
    effective = Coalesce(
        "sale_price",
        "price",
        output_field=DecimalField(max_digits=10, decimal_places=2),
    )
    return Subquery(
        ProductVariant.objects.filter(product=OuterRef("pk"))
        .annotate(effective=effective)
        .order_by("effective", "id")
        .values("effective")[:1],
        output_field=DecimalField(max_digits=10, decimal_places=2),
    )


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    queryset = Category.objects.filter(is_active=True).select_related("parent").order_by("name")


class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BrandSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    queryset = Brand.objects.filter(is_active=True).order_by("name")


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    filter_backends = [DjangoFilterBackend]
    filterset_class = ProductFilter
    lookup_field = "slug"

    ORDERING_MAP = {
        "price": "price_from",
        "-price": "-price_from",
        "created_at": "created_at",
        "-created_at": "-created_at",
        "name": "name",
        "-name": "-name",
    }

    def get_queryset(self):
        return (
            Product.objects.filter(is_active=True, category__is_active=True)
            .select_related("category", "brand")
            .prefetch_related(
                Prefetch(
                    "images",
                    queryset=ProductImage.objects.order_by("-is_primary", "sort_order", "id"),
                ),
                Prefetch("variants", queryset=ProductVariant.objects.order_by("id")),
            )
            .annotate(
                price_from=price_from_subquery(),
                rating_avg=Avg("reviews__rating"),
                rating_count=Count("reviews", distinct=True),
            )
        )

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        ordering = self.request.query_params.get("ordering", "")
        order_field = self.ORDERING_MAP.get(ordering, "-created_at")
        return queryset.order_by(order_field, "-id").distinct()

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductListSerializer
