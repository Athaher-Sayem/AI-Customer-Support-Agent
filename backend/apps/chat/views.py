from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation, Message
from .permissions import HasWidgetKey, check_session_token, issue_session_token
from .serializers import (
    CreateSessionSerializer,
    CsatSerializer,
    FeedbackSerializer,
    MessageSerializer,
    SendMessageSerializer,
)
from .services import send_message
from .throttling import (
    ChatMessageThrottle,
    CsatThrottle,
    FeedbackThrottle,
    WidgetIPThrottle,
    WidgetKeyThrottle,
    WidgetSessionThrottle,
)
from .widget_config import get_widget_config


class PublicChatView(APIView):
    permission_classes = [HasWidgetKey]
    authentication_classes = []


def _get_conversation_for_request(request, public_id):
    conversation = (
        Conversation.objects.for_business(request.business).filter(public_id=public_id).first()
    )
    if conversation is None:
        return None, Response(
            {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
        )
    token = request.headers.get("X-Session-Token")
    if not check_session_token(conversation, token):
        return None, Response({"detail": "Invalid session token"}, status=status.HTTP_403_FORBIDDEN)
    return conversation, None


def _csat_requested(conversation) -> bool:
    from apps.tickets.models import CSATRating

    latest_ticket = conversation.tickets.order_by("-created_at", "-id").first()
    if latest_ticket is None or latest_ticket.status not in ("resolved", "closed"):
        return False
    return (
        not CSATRating.objects.for_business(conversation.business)
        .filter(conversation=conversation, ticket=latest_ticket)
        .exists()
    )


class WidgetConfigView(PublicChatView):
    throttle_classes = [WidgetKeyThrottle]

    def get(self, request):
        return Response(get_widget_config(request.widget_key))


class SessionCreateView(PublicChatView):
    throttle_classes = [WidgetSessionThrottle, WidgetKeyThrottle]

    def post(self, request):
        serializer = CreateSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        business = request.business
        language = serializer.validated_data.get("locale") or business.default_language or "en"
        if language not in ("en", "bn"):
            language = "en"
        conversation = Conversation.objects.create(
            business=business,
            language=language,
            visitor_meta={
                "page_url": serializer.validated_data.get("page_url", ""),
                "locale": language,
            },
        )
        token = issue_session_token(conversation)
        if language == "bn":
            greeting = business.widget_greeting_bn or "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?"
        else:
            greeting = business.widget_greeting_en or "Hi! How can I help you today?"
        return Response(
            {
                "id": str(conversation.public_id),
                "session_token": token,
                "greeting": greeting,
                "language": language,
            },
            status=status.HTTP_201_CREATED,
        )


class SessionMessagesView(PublicChatView):
    def get_throttles(self):
        if self.request.method == "POST":
            return [WidgetIPThrottle(), WidgetKeyThrottle(), ChatMessageThrottle()]
        return []

    def post(self, request, public_id):
        conversation, error = _get_conversation_for_request(request, public_id)
        if error is not None:
            return error
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bot_message, result = send_message(conversation, serializer.validated_data["text"])
        return Response(
            {
                "reply": result.reply,
                "language": result.language,
                "sources": result.sources,
                "confidence": result.confidence,
                "needs_human": result.needs_human,
                "ticket_id": getattr(result, "ticket_id", None),
                "message_id": bot_message.id if bot_message is not None else None,
                "ui": result.ui,
            }
        )

    def get(self, request, public_id):
        conversation, error = _get_conversation_for_request(request, public_id)
        if error is not None:
            return error
        try:
            after = int(request.query_params.get("after", "0"))
        except (TypeError, ValueError):
            after = 0
        messages = conversation.messages.filter(id__gt=after).order_by("created_at", "id")
        return Response(
            {
                "conversation_status": conversation.status,
                "csat_requested": _csat_requested(conversation),
                "messages": MessageSerializer(messages, many=True).data,
            }
        )


class MessageFeedbackView(PublicChatView):
    throttle_classes = [WidgetKeyThrottle, FeedbackThrottle]

    def post(self, request, pk):
        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = (
            Message.objects.select_related("conversation")
            .filter(pk=pk, role="bot", conversation__business=request.business)
            .first()
        )
        if message is None:
            return Response({"detail": "Message not found"}, status=status.HTTP_404_NOT_FOUND)
        conversation = message.conversation
        token = request.headers.get("X-Session-Token")
        if not check_session_token(conversation, token):
            return Response({"detail": "Invalid session token"}, status=status.HTTP_403_FORBIDDEN)
        rating = serializer.validated_data["rating"]
        message.feedback = rating
        update_fields = ["feedback"]
        if rating == "down":
            meta = dict(message.meta or {})
            if not meta.get("feedback_unanswered_logged"):
                from apps.tickets.models import UnansweredQuestion
                from apps.tickets.services import record_unanswered

                already = (
                    UnansweredQuestion.objects.for_business(conversation.business)
                    .filter(source_message=message)
                    .exists()
                )
                customer_message = (
                    Message.objects.filter(
                        conversation=conversation, role="customer", id__lt=message.id
                    )
                    .order_by("-created_at", "-id")
                    .first()
                )
                if not already and customer_message is not None:
                    record_unanswered(
                        conversation.business,
                        customer_message.content,
                        language=message.language or "en",
                        source_message=message,
                    )
                meta["feedback_unanswered_logged"] = True
                message.meta = meta
                update_fields.append("meta")
        message.save(update_fields=update_fields)
        return Response({"id": message.id, "feedback": message.feedback})


class SessionCsatView(PublicChatView):
    throttle_classes = [CsatThrottle, WidgetKeyThrottle]

    def post(self, request, public_id):
        conversation, error = _get_conversation_for_request(request, public_id)
        if error is not None:
            return error
        serializer = CsatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from apps.tickets.models import CSATRating

        latest_ticket = conversation.tickets.order_by("-created_at", "-id").first()
        if latest_ticket is None or latest_ticket.status not in ("resolved", "closed"):
            return Response(
                {"detail": "CSAT is available after your conversation with support is resolved."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            CSATRating.objects.for_business(conversation.business)
            .filter(conversation=conversation, ticket=latest_ticket)
            .exists()
        ):
            return Response(
                {"detail": "CSAT already submitted for this ticket."},
                status=status.HTTP_409_CONFLICT,
            )
        rating = CSATRating.objects.create(
            business=conversation.business,
            conversation=conversation,
            ticket=latest_ticket,
            score=serializer.validated_data["score"],
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(
            {"id": rating.id, "score": rating.score, "ticket_id": latest_ticket.id},
            status=status.HTTP_201_CREATED,
        )
