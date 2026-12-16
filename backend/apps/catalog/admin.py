from django.contrib import admin

from .models import Brand, Category, Product, ProductImage, ProductVariant, StockMovement


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "name_bn", "slug", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "name_bn", "slug")


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "name_bn", "slug", "is_active")
    search_fields = ("name", "name_bn", "slug")


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "name_bn", "category", "brand", "is_active", "created_at")
    list_filter = ("is_active", "category", "brand")
    search_fields = ("name", "name_bn", "slug")
    inlines = [ProductVariantInline, ProductImageInline]


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("sku", "product", "size", "color", "price", "sale_price", "stock")
    list_filter = ("size", "color")
    search_fields = ("sku", "product__name")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("variant", "delta", "reason", "note", "created_at")
    list_filter = ("reason",)
    search_fields = ("variant__sku", "note")
