from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Coupon, Order, OrderItem, OrderSequence, OrderStatusHistory, ShippingZone


class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0


class OrderStatusHistoryInline(TabularInline):
    model = OrderStatusHistory
    extra = 0


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = (
        "order_number",
        "user",
        "status",
        "payment_status",
        "payment_method",
        "total",
        "created_at",
    )
    list_filter = ("status", "payment_status", "payment_method")
    search_fields = ("order_number", "shipping_phone", "shipping_email", "user__email")
    readonly_fields = ("created_at", "updated_at")
    inlines = [OrderItemInline, OrderStatusHistoryInline]


@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_display = ("order", "sku", "product_name", "quantity", "unit_price", "line_total")
    search_fields = ("order__order_number", "sku", "product_name")


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(ModelAdmin):
    list_display = ("order", "status", "note", "changed_by", "created_at")
    list_filter = ("status",)
    search_fields = ("order__order_number", "note")


@admin.register(OrderSequence)
class OrderSequenceAdmin(ModelAdmin):
    list_display = ("year", "last_value")


@admin.register(Coupon)
class CouponAdmin(ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "value",
        "min_order_amount",
        "used_count",
        "max_uses",
        "is_active",
        "valid_until",
    )
    list_filter = ("discount_type", "is_active")
    search_fields = ("code",)


@admin.register(ShippingZone)
class ShippingZoneAdmin(ModelAdmin):
    list_display = ("name", "fee", "free_shipping_threshold", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
