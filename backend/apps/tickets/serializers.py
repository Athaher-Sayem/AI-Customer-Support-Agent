from rest_framework import serializers

from apps.chat.models import Conversation
from apps.chat.serializers import MessageSerializer

from .models import Ticket, TicketMessage, UnansweredQuestion


def _user_payload(user):
    if user is None:
        return None
    return {"id": user.id, "full_name": user.full_name, "email": user.email}


class TicketMessageSerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField()

    class Meta:
        model = TicketMessage
        fields = ["id", "sender", "body", "created_at"]

    def get_sender(self, obj):
        return _user_payload(obj.sender)


class ConversationMiniSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "status", "language", "is_test", "created_at", "updated_at"]


class TicketListSerializer(serializers.ModelSerializer):
    assignee = serializers.SerializerMethodField()
    conversation = ConversationMiniSerializer(read_only=True)
    last_customer_message = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "id",
            "reason",
            "priority",
            "status",
            "assignee",
            "conversation",
            "last_customer_message",
            "created_at",
            "updated_at",
            "resolved_at",
        ]

    def get_assignee(self, obj):
        return _user_payload(obj.assignee)

    def get_last_customer_message(self, obj):
        message = (
            obj.conversation.messages.filter(role="customer").order_by("-created_at", "-id").first()
        )
        return message.content[:200] if message else ""


class TicketDetailSerializer(TicketListSerializer):
    messages = TicketMessageSerializer(many=True, read_only=True)
    conversation_messages = serializers.SerializerMethodField()

    class Meta(TicketListSerializer.Meta):
        fields = TicketListSerializer.Meta.fields + ["messages", "conversation_messages"]

    def get_conversation_messages(self, obj):
        messages = obj.conversation.messages.all().order_by("created_at", "id")
        return MessageSerializer(messages, many=True).data


class ConversationListSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    last_message_preview = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "status",
            "language",
            "is_test",
            "created_at",
            "updated_at",
            "last_message_preview",
            "message_count",
        ]

    def get_last_message_preview(self, obj):
        message = obj.messages.order_by("-created_at", "-id").first()
        return message.content[:200] if message else ""

    def get_message_count(self, obj):
        return obj.messages.count()


class ConversationDetailSerializer(ConversationListSerializer):
    messages = serializers.SerializerMethodField()

    class Meta(ConversationListSerializer.Meta):
        fields = ConversationListSerializer.Meta.fields + ["messages"]

    def get_messages(self, obj):
        messages = obj.messages.all().order_by("created_at", "id")
        return MessageSerializer(messages, many=True).data


class UnansweredGapSerializer(serializers.ModelSerializer):
    resolved_faq_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = UnansweredQuestion
        fields = [
            "id",
            "question",
            "language",
            "count",
            "variants",
            "first_seen",
            "last_seen",
            "status",
            "resolved_faq_id",
        ]
