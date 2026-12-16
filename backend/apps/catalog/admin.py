from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Brand, Category, Product, ProductImage, ProductVariant, StockMovement


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("name", "name_bn", "slug", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "name_bn", "slug")


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ("name", "name_bn", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "name_bn", "slug")


class ProductVariantInline(TabularInline):
    model = ProductVariant
    extra = 0


class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = ("name", "name_bn", "category", "brand", "is_active", "created_at")
    list_filter = ("is_active", "category", "brand")
    search_fields = ("name", "name_bn", "slug")
    inlines = [ProductVariantInline, ProductImageInline]


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display = ("sku", "product", "size", "color", "price", "sale_price", "stock")
    list_filter = ("size", "color")
    search_fields = ("sku", "product__name")


@admin.register(ProductImage)
class ProductImageAdmin(ModelAdmin):
    list_display = ("product", "alt_text", "is_primary", "sort_order")
    list_filter = ("is_primary",)
    search_fields = ("product__name", "alt_text")


@admin.register(StockMovement)
class StockMovementAdmin(ModelAdmin):
    list_display = ("variant", "delta", "reason", "order_item", "note", "created_at")
    list_filter = ("reason",)
    search_fields = ("variant__sku", "note")
