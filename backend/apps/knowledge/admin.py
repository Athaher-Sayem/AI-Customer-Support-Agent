from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Chunk, Document, FAQEntry, KnowledgeSource


class DocumentInline(TabularInline):
    model = Document
    extra = 0


@admin.register(KnowledgeSource)
class KnowledgeSourceAdmin(ModelAdmin):
    list_display = ("name", "business", "kind", "created_at")
    list_filter = ("kind",)
    search_fields = ("name", "business__name")
    inlines = [DocumentInline]


@admin.register(Document)
class DocumentAdmin(ModelAdmin):
    list_display = (
        "title",
        "business",
        "file_type",
        "status",
        "progress_stage",
        "page_count",
        "created_at",
    )
    list_filter = ("file_type", "status", "progress_stage")
    search_fields = ("title", "business__name")


@admin.register(FAQEntry)
class FAQEntryAdmin(ModelAdmin):
    list_display = ("__str__", "business", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("question_en", "question_bn", "answer_en", "answer_bn", "business__name")


@admin.register(Chunk)
class ChunkAdmin(ModelAdmin):
    list_display = (
        "id",
        "business",
        "source_title",
        "page",
        "chunk_index",
        "language",
        "token_count",
    )
    list_filter = ("language",)
    search_fields = ("source_title", "text", "business__name")
    exclude = ("embedding",)
