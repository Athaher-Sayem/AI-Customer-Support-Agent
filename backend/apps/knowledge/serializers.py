from rest_framework import serializers

from .models import Document, FAQEntry


class DocumentSerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(source="source.name", read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "source",
            "source_name",
            "title",
            "file_type",
            "status",
            "progress_stage",
            "error_message",
            "page_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQEntry
        fields = [
            "id",
            "question_en",
            "question_bn",
            "answer_en",
            "answer_bn",
            "is_active",
            "source",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "source", "created_at", "updated_at"]

    def validate(self, attrs):
        def value(name):
            if name in attrs:
                return attrs.get(name) or ""
            if self.instance is not None:
                return getattr(self.instance, name) or ""
            return ""

        errors = {}
        if not (value("question_en").strip() or value("question_bn").strip()):
            errors["question_en"] = "Provide a question in English or Bangla."
        if not (value("answer_en").strip() or value("answer_bn").strip()):
            errors["answer_en"] = "Provide an answer in English or Bangla."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
