from rest_framework import serializers

from .models import Message


class CreateSessionSerializer(serializers.Serializer):
    page_url = serializers.URLField(required=False, allow_blank=True)
    locale = serializers.ChoiceField(choices=["en", "bn"], required=False)


class SendMessageSerializer(serializers.Serializer):
    text = serializers.CharField(trim_whitespace=True, min_length=1, max_length=4000)


class FeedbackSerializer(serializers.Serializer):
    rating = serializers.ChoiceField(choices=["up", "down"])


class CsatSerializer(serializers.Serializer):
    score = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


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
