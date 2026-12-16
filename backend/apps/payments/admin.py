from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(ModelAdmin):
    list_display = ("order", "gateway", "amount", "status", "transaction_id", "created_at")
    list_filter = ("gateway", "status")
    search_fields = ("order__order_number", "transaction_id")
