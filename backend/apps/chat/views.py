from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation
from .permissions import HasWidgetKey, check_session_token, issue_session_token
from .serializers import CreateSessionSerializer, MessageSerializer, SendMessageSerializer
from .services import send_message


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


class SessionCreateView(PublicChatView):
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
                "messages": MessageSerializer(messages, many=True).data,
            }
        )
