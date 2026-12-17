from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Business, BusinessMember, WidgetKey


class BusinessMemberInline(TabularInline):
    model = BusinessMember
    extra = 0


class WidgetKeyInline(TabularInline):
    model = WidgetKey
    extra = 0


@admin.register(Business)
class BusinessAdmin(ModelAdmin):
    list_display = ("name", "slug", "default_language", "escalation_email", "is_active")
    list_filter = ("is_active", "default_language")
    search_fields = ("name", "name_bn", "slug")
    inlines = [BusinessMemberInline, WidgetKeyInline]


@admin.register(BusinessMember)
class BusinessMemberAdmin(ModelAdmin):
    list_display = ("business", "user", "role", "created_at")
    list_filter = ("role",)
    search_fields = ("business__name", "user__email")


@admin.register(WidgetKey)
class WidgetKeyAdmin(ModelAdmin):
    list_display = ("business", "name", "public_key", "is_active")
    list_filter = ("is_active",)
    search_fields = ("business__name", "public_key")
