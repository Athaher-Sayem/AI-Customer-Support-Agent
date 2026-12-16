import django_filters
from django.db.models import Exists, OuterRef, Q

from .models import Category, Product, ProductVariant


class ProductFilter(django_filters.FilterSet):
    category = django_filters.CharFilter(method="filter_category")
    brand = django_filters.CharFilter(field_name="brand__slug")
    min_price = django_filters.NumberFilter(field_name="price_from", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price_from", lookup_expr="lte")
    color = django_filters.CharFilter(method="filter_color")
    size = django_filters.CharFilter(method="filter_size")
    in_stock = django_filters.BooleanFilter(method="filter_in_stock")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = Product
        fields = [
            "category",
            "brand",
            "min_price",
            "max_price",
            "color",
            "size",
            "in_stock",
            "search",
        ]

    def filter_category(self, queryset, name, value):
        category = Category.objects.filter(slug=value, is_active=True).first()
        if category is None:
            return queryset.none()
        ids = [category.id]
        frontier = [category.id]
        while frontier:
            children = list(
                Category.objects.filter(parent_id__in=frontier, is_active=True).values_list(
                    "id", flat=True
                )
            )
            ids.extend(children)
            frontier = children
        return queryset.filter(category_id__in=ids).distinct()

    def filter_color(self, queryset, name, value):
        return queryset.filter(variants__color__iexact=value).distinct()

    def filter_size(self, queryset, name, value):
        return queryset.filter(variants__size__iexact=value).distinct()

    def filter_in_stock(self, queryset, name, value):
        has_stock = Exists(ProductVariant.objects.filter(product=OuterRef("pk"), stock__gt=0))
        if value:
            return queryset.filter(has_stock)
        return queryset.exclude(has_stock)

    def filter_search(self, queryset, name, value):
        for term in value.split():
            queryset = queryset.filter(
                Q(name__icontains=term)
                | Q(name_bn__icontains=term)
                | Q(description__icontains=term)
                | Q(description_bn__icontains=term)
            )
        return queryset.distinct()
