import uuid

from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.chat.analytics import analytics_overview
from apps.chat.language import detect_script_language
from apps.chat.models import Conversation, Message
from apps.chat.services import send_message
from apps.common.permissions import IsBusinessMember, IsBusinessOwner
from apps.knowledge.models import Document, FAQEntry
from apps.knowledge.serializers import FAQSerializer
from apps.tenants.models import BusinessMember

from .models import Ticket, TicketMessage, UnansweredQuestion
from .serializers import (
    ConversationDetailSerializer,
    ConversationListSerializer,
    TicketDetailSerializer,
    TicketListSerializer,
    TicketMessageSerializer,
    UnansweredGapSerializer,
)
from .services import AlreadyAnswered, ignore_unanswered, promote_unanswered


class TicketViewSet(viewsets.GenericViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    permission_classes = [IsBusinessMember]

    def get_serializer_class(self):
        if self.action in ("retrieve",):
            return TicketDetailSerializer
        return TicketListSerializer

    def get_queryset(self):
        qs = (
            Ticket.objects.for_business(self.request.business)
            .select_related("assignee", "conversation")
            .prefetch_related("messages")
        )
        if self.action == "list":
            params = self.request.query_params
            if params.get("status"):
                qs = qs.filter(status=params["status"])
            if params.get("priority"):
                qs = qs.filter(priority=params["priority"])
            assignee = params.get("assignee")
            if assignee == "me":
                qs = qs.filter(assignee=self.request.user)
            elif assignee:
                try:
                    qs = qs.filter(assignee_id=int(assignee))
                except (TypeError, ValueError):
                    return qs.none()
            search = (params.get("search") or "").strip()
            if search:
                condition = Q(conversation__messages__content__icontains=search) | Q(
                    reason__icontains=search
                )
                if search.isdigit():
                    condition |= Q(id=int(search))
                qs = qs.filter(condition).distinct()
        return qs.order_by("-updated_at", "-id")

    def _member_user(self, assignee_id):
        try:
            assignee_id = int(assignee_id)
        except (TypeError, ValueError):
            return None
        membership = (
            BusinessMember.objects.select_related("user")
            .filter(business=self.request.business, user_id=assignee_id)
            .first()
        )
        return membership.user if membership else None

    @action(detail=True, methods=["post"])
    def messages(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status in ("resolved", "closed"):
            return Response(
                {"detail": "This ticket is already resolved or closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        body = str(request.data.get("body") or "").strip()
        if not body:
            return Response(
                {"body": ["A message body is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket_message = TicketMessage.objects.create(ticket=ticket, sender=request.user, body=body)
        Message.objects.create(
            conversation=ticket.conversation,
            role="agent",
            content=body,
            sender_name=request.user.full_name or "Support",
            language=ticket.conversation.language or "en",
        )
        if ticket.status == "open":
            ticket.status = "assigned"
        if ticket.assignee_id is None:
            ticket.assignee = request.user
        ticket.save(update_fields=["status", "assignee", "updated_at"])
        ticket.conversation.status = "with_human"
        ticket.conversation.save(update_fields=["status", "updated_at"])
        return Response(
            TicketMessageSerializer(ticket_message).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        ticket = self.get_object()
        user = self._member_user(request.data.get("assignee_id"))
        if user is None:
            return Response(
                {"assignee_id": ["Assignee must be a member of this business."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket.assignee = user
        if ticket.status == "open":
            ticket.status = "assigned"
        ticket.save(update_fields=["assignee", "status", "updated_at"])
        return Response(TicketListSerializer(ticket).data)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status in ("resolved", "closed"):
            return Response(
                {"detail": "This ticket is already resolved or closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket.status = "resolved"
        ticket.resolved_at = timezone.now()
        ticket.save(update_fields=["status", "resolved_at", "updated_at"])
        ticket.conversation.status = "bot"
        ticket.conversation.save(update_fields=["status", "updated_at"])
        return Response(TicketListSerializer(ticket).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status != "resolved":
            return Response(
                {"detail": "Only resolved tickets can be closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket.status = "closed"
        ticket.save(update_fields=["status", "updated_at"])
        ticket.conversation.status = "bot"
        ticket.conversation.save(update_fields=["status", "updated_at"])
        return Response(TicketListSerializer(ticket).data)


class ConversationViewSet(
    viewsets.GenericViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin
):
    permission_classes = [IsBusinessMember]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ConversationDetailSerializer
        return ConversationListSerializer

    def get_queryset(self):
        qs = (
            Conversation.objects.for_business(self.request.business)
            .filter(is_test=False)
            .prefetch_related("messages")
        )
        if self.action == "list":
            params = self.request.query_params
            if params.get("status"):
                qs = qs.filter(status=params["status"])
            search = (params.get("search") or "").strip()
            if search:
                qs = qs.filter(messages__content__icontains=search).distinct()
        return qs.order_by("-updated_at", "-id")


class KnowledgeGapViewSet(viewsets.GenericViewSet, mixins.ListModelMixin):
    permission_classes = [IsBusinessMember]
    serializer_class = UnansweredGapSerializer

    def get_permissions(self):
        if self.action in ("promote", "ignore"):
            return [IsBusinessOwner()]
        return [IsBusinessMember()]

    def get_queryset(self):
        qs = UnansweredQuestion.objects.for_business(self.request.business)
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs.order_by("-count", "-last_seen", "-id")

    @action(detail=True, methods=["post"])
    def preview(self, request, pk=None):
        self.get_object()
        answer_en = str(request.data.get("answer_en") or "")
        answer_bn = str(request.data.get("answer_bn") or "")
        return Response({"bn": answer_bn or answer_en, "en": answer_en or answer_bn})

    @action(detail=True, methods=["post"])
    def promote(self, request, pk=None):
        row = self.get_object()
        data = request.data
        try:
            faq = promote_unanswered(
                row,
                answer_en=str(data.get("answer_en") or ""),
                answer_bn=str(data.get("answer_bn") or ""),
                question_en=data.get("question_en") if "question_en" in data else None,
                question_bn=data.get("question_bn") if "question_bn" in data else None,
            )
        except (AlreadyAnswered, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        row.refresh_from_db()
        return Response(
            {
                "faq": FAQSerializer(faq).data,
                "unanswered": UnansweredGapSerializer(row).data,
            }
        )

    @action(detail=True, methods=["post"])
    def ignore(self, request, pk=None):
        row = self.get_object()
        ignore_unanswered(row)
        return Response(UnansweredGapSerializer(row).data)


class TestChatView(APIView):
    permission_classes = [IsBusinessMember]

    def post(self, request):
        message = str(request.data.get("message") or "").strip()
        if not message:
            return Response(
                {"message": ["A message is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        conversation_id = request.data.get("conversation_id")
        if conversation_id:
            try:
                public_id = uuid.UUID(str(conversation_id))
            except ValueError:
                return Response(
                    {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
                )
            conversation = (
                Conversation.objects.for_business(request.business)
                .filter(
                    public_id=public_id,
                    is_test=True,
                    visitor_meta__test_chat_user_id=request.user.id,
                )
                .first()
            )
            if conversation is None:
                return Response(
                    {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
                )
        else:
            conversation = Conversation.objects.create(
                business=request.business,
                is_test=True,
                language=detect_script_language(message),
                visitor_meta={"test_chat_user_id": request.user.id},
            )
        bot_message, result = send_message(conversation, message)
        business = request.business
        meta = dict(business.onboarding_meta or {})
        if not meta.get("tested_bot"):
            meta["tested_bot"] = True
            business.onboarding_meta = meta
            business.save(update_fields=["onboarding_meta", "updated_at"])
        return Response(
            {
                "conversation_id": str(conversation.public_id),
                "reply": result.reply,
                "language": result.language,
                "sources": result.sources,
                "confidence": result.confidence,
                "needs_human": result.needs_human,
                "ui": result.ui,
                "message_id": bot_message.id if bot_message else None,
            }
        )


class OverviewView(APIView):
    permission_classes = [IsBusinessMember]

    def get(self, request):
        business = request.business
        meta = business.onboarding_meta or {}
        documents_ready = Document.objects.for_business(business).filter(status="ready").count()
        faqs_exist = FAQEntry.objects.for_business(business).filter(is_active=True).exists()
        from apps.ingestion.models import DataSourceConnection

        has_confirmed_connection = (
            DataSourceConnection.objects.for_business(business).filter(status="confirmed").exists()
        )
        checklist = [
            {"key": "add_knowledge", "done": documents_ready > 0 or faqs_exist},
            {"key": "connect_store", "done": has_confirmed_connection},
            {"key": "test_bot", "done": bool(meta.get("tested_bot"))},
            {"key": "add_widget", "done": bool(meta.get("embed_copied"))},
        ]
        return Response(
            {
                "open_tickets": Ticket.objects.for_business(business)
                .exclude(status__in=["resolved", "closed"])
                .count(),
                "open_gaps": UnansweredQuestion.objects.for_business(business)
                .filter(status="open")
                .count(),
                "documents_ready": documents_ready,
                "has_confirmed_connection": has_confirmed_connection,
                "tested_bot": bool(meta.get("tested_bot")),
                "embed_copied": bool(meta.get("embed_copied")),
                "dismissed": bool(meta.get("dismissed")),
                "checklist": checklist,
            }
        )


class OnboardingActionsView(APIView):
    permission_classes = [IsBusinessMember]

    def post(self, request):
        action_name = request.data.get("action")
        if action_name not in ("embed_copied", "dismiss", "reopen"):
            return Response({"action": ["Unknown action."]}, status=status.HTTP_400_BAD_REQUEST)
        if (
            action_name in ("dismiss", "reopen")
            and getattr(request, "business_role", None) != "owner"
        ):
            return Response(
                {"detail": "Only the business owner can change the checklist."},
                status=status.HTTP_403_FORBIDDEN,
            )
        business = request.business
        meta = dict(business.onboarding_meta or {})
        if action_name == "embed_copied":
            meta["embed_copied"] = True
        elif action_name == "dismiss":
            meta["dismissed"] = True
        else:
            meta["dismissed"] = False
        business.onboarding_meta = meta
        business.save(update_fields=["onboarding_meta", "updated_at"])
        return Response({"onboarding_meta": meta})


ANALYTICS_RANGES = {"7d": 7, "30d": 30, "90d": 90}


class AnalyticsOverviewView(APIView):
    permission_classes = [IsBusinessMember]

    def get(self, request):
        range_key = request.query_params.get("range", "7d")
        if range_key not in ANALYTICS_RANGES:
            return Response(
                {"range": ["Use one of: 7d, 30d, 90d."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(analytics_overview(request.business, ANALYTICS_RANGES[range_key]))
