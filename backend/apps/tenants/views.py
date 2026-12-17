import uuid

from django.core.files.storage import default_storage
from django.db import transaction
from PIL import Image, UnidentifiedImageError
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.chat.throttling import LeadsIPThrottle
from apps.chat.widget_config import invalidate_widget_config_cache
from apps.common.permissions import IsBusinessMember, IsBusinessOwner

from .models import Business, BusinessMember, Lead, WidgetKey
from .serializers import (
    BusinessCreateSerializer,
    BusinessSerializer,
    BusinessSettingsSerializer,
    LeadSerializer,
    WidgetKeySerializer,
    WidgetKeyUpdateSerializer,
    WidgetSettingsSerializer,
)
from .tasks import send_lead_email_task

ALLOWED_LOGO_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
}
MAX_LOGO_BYTES = 512 * 1024


class BusinessViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BusinessSerializer

    def get_queryset(self):
        return Business.objects.filter(members__user=self.request.user).distinct().order_by("id")

    def get_serializer_class(self):
        if self.action == "create":
            return BusinessCreateSerializer
        return BusinessSerializer

    def create(self, request, *args, **kwargs):
        input_serializer = BusinessCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            business = input_serializer.save()
            BusinessMember.objects.create(business=business, user=request.user, role="owner")
            WidgetKey.objects.create(business=business)
        output = BusinessSerializer(business, context={"request": request, "role": "owner"})
        return Response(output.data, status=status.HTTP_201_CREATED)


def _widget_settings_payload(business):
    return {
        "brand_color": business.brand_color,
        "logo_url": business.logo_url,
        "widget_greeting_en": business.widget_greeting_en,
        "widget_greeting_bn": business.widget_greeting_bn,
        "quick_replies": business.quick_replies or {"en": [], "bn": []},
        "launcher_position": business.launcher_position,
        "launcher_shape": business.launcher_shape,
        "powered_by": business.powered_by,
    }


def _business_settings_payload(business):
    return {
        "name": business.name,
        "name_bn": business.name_bn,
        "escalation_email": business.escalation_email,
        "business_hours": business.business_hours or {},
        "supported_languages": business.supported_languages or ["en", "bn"],
        "default_language": business.default_language,
        "timezone": business.timezone,
    }


def _settings_permissions(request):
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return [IsBusinessMember()]
    return [IsBusinessOwner()]


class WidgetSettingsView(APIView):
    def get_permissions(self):
        return _settings_permissions(self.request)

    def get(self, request):
        return Response(_widget_settings_payload(request.business))

    def patch(self, request):
        business = request.business
        serializer = WidgetSettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if "quick_replies" in data:
            current = business.quick_replies if isinstance(business.quick_replies, dict) else {}
            merged = {"en": list(current.get("en") or []), "bn": list(current.get("bn") or [])}
            merged.update(data["quick_replies"])
            data["quick_replies"] = merged
        fields = []
        for field, value in data.items():
            setattr(business, field, value)
            fields.append(field)
        fields.append("updated_at")
        business.save(update_fields=fields)
        invalidate_widget_config_cache(business)
        return Response(_widget_settings_payload(business))


class LogoUploadView(APIView):
    permission_classes = [IsBusinessOwner]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        business = request.business
        upload = request.FILES.get("logo")
        if upload is None:
            return Response({"logo": ["Choose an image file."]}, status=status.HTTP_400_BAD_REQUEST)
        content_type = (getattr(upload, "content_type", "") or "").lower()
        extension = ALLOWED_LOGO_TYPES.get(content_type)
        if extension is None:
            return Response(
                {"logo": ["Upload a PNG, JPG or WebP image."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if upload.size > MAX_LOGO_BYTES:
            return Response(
                {"logo": ["The logo must be 512 KB or smaller."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            image = Image.open(upload)
            image.verify()
            upload.seek(0)
        except (UnidentifiedImageError, OSError, ValueError):
            return Response(
                {"logo": ["Upload a valid PNG, JPG or WebP image."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        name = default_storage.save(f"logos/{business.id}/{uuid.uuid4().hex}.{extension}", upload)
        url = default_storage.url(name)
        business.logo_url = url
        business.save(update_fields=["logo_url", "updated_at"])
        return Response({"logo_url": url}, status=status.HTTP_201_CREATED)


class BusinessSettingsView(APIView):
    def get_permissions(self):
        return _settings_permissions(self.request)

    def get(self, request):
        return Response(_business_settings_payload(request.business))

    def patch(self, request):
        business = request.business
        serializer = BusinessSettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        supported = data.get("supported_languages", business.supported_languages or ["en", "bn"])
        default = data.get("default_language", business.default_language or "en")
        if default not in supported:
            return Response(
                {"default_language": ["Default language must be one of the supported languages."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        fields = []
        for field, value in data.items():
            setattr(business, field, value)
            fields.append(field)
        fields.append("updated_at")
        business.save(update_fields=fields)
        invalidate_widget_config_cache(business)
        return Response(_business_settings_payload(business))


class WidgetKeyViewSet(viewsets.GenericViewSet, mixins.ListModelMixin):
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsBusinessMember()]
        return [IsBusinessOwner()]

    def get_queryset(self):
        return WidgetKey.objects.filter(business=self.request.business).order_by("id")

    def get_serializer_class(self):
        return WidgetKeySerializer

    def partial_update(self, request, pk=None):
        widget_key = self.get_object()
        serializer = WidgetKeyUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        widget_key.allowed_domains = serializer.validated_data["allowed_domains"]
        widget_key.save(update_fields=["allowed_domains"])
        invalidate_widget_config_cache(request.business)
        return Response(WidgetKeySerializer(widget_key).data)

    @action(detail=True, methods=["post"])
    def rotate(self, request, pk=None):
        old_key = self.get_object()
        business = request.business
        old_key.is_active = False
        old_key.save(update_fields=["is_active"])
        new_key = WidgetKey.objects.create(
            business=business,
            name=f"{old_key.name} (rotated)"[:100],
            allowed_domains=list(old_key.allowed_domains or []),
        )
        invalidate_widget_config_cache(business)
        return Response(WidgetKeySerializer(new_key).data, status=status.HTTP_201_CREATED)


class LeadCreateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LeadsIPThrottle]

    def post(self, request):
        serializer = LeadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        website = serializer.validated_data.pop("website", "")
        if isinstance(website, str) and website.strip():
            return Response({"id": None}, status=status.HTTP_201_CREATED)
        lead = Lead.objects.create(**serializer.validated_data)
        lead_id = lead.id
        transaction.on_commit(lambda: send_lead_email_task.delay(lead_id))
        return Response({"id": lead.id}, status=status.HTTP_201_CREATED)
