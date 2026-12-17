from rest_framework import serializers

from .models import Message


class CreateSessionSerializer(serializers.Serializer):
    page_url = serializers.URLField(required=False, allow_blank=True)
    locale = serializers.ChoiceField(choices=["en", "bn"], required=False)


class SendMessageSerializer(serializers.Serializer):
    text = serializers.CharField(trim_whitespace=True, min_length=1, max_length=4000)


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = [
            "id",
            "role",
            "content",
            "language",
            "created_at",
            "sources",
            "confidence",
            "needs_human",
            "ui",
            "feedback",
            "sender_name",
        ]
