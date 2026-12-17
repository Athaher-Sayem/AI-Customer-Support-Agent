import re

from rest_framework import serializers

from apps.common.colors import brand_color_has_readable_text

from .models import Business, BusinessMember, Lead, WidgetKey

BD_PHONE_RE = re.compile(r"^(?:\+?88)?01[3-9]\d{8}$")
DOMAIN_RE = re.compile(
    r"^(localhost|(?:\d{1,3}\.){3}\d{1,3}|[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+)$"
)
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class BusinessSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            "id",
            "name",
            "name_bn",
            "slug",
            "default_language",
            "supported_languages",
            "escalation_email",
            "brand_color",
            "logo_url",
            "widget_greeting_en",
            "widget_greeting_bn",
            "quick_replies",
            "launcher_position",
            "launcher_shape",
            "powered_by",
            "business_hours",
            "timezone",
            "is_active",
            "role",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "role", "created_at", "updated_at"]

    def get_role(self, obj):
        role = self.context.get("role")
        if role:
            return role
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return (
                BusinessMember.objects.filter(business=obj, user=request.user)
                .values_list("role", flat=True)
                .first()
            )
        return None


class BusinessCreateSerializer(serializers.ModelSerializer):
    default_language = serializers.ChoiceField(choices=["en", "bn"], default="en")

    class Meta:
        model = Business
        fields = ["name", "name_bn", "escalation_email", "default_language"]
        extra_kwargs = {
            "name_bn": {"required": False, "allow_blank": True},
            "escalation_email": {"required": False, "allow_blank": True},
        }

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Business name is required.")
        return cleaned


def validate_quick_replies(value):
    if not isinstance(value, dict):
        raise serializers.ValidationError("quick_replies must be an object with en/bn lists.")
    cleaned: dict[str, list[str]] = {}
    for lang, items in value.items():
        if lang not in ("en", "bn"):
            raise serializers.ValidationError("Only en and bn quick replies are supported.")
        if not isinstance(items, list):
            raise serializers.ValidationError("Quick replies must be lists of strings.")
        if len(items) > 6:
            raise serializers.ValidationError("At most 6 quick replies per language.")
        cleaned_items = []
        for item in items:
            if not isinstance(item, str) or not item.strip():
                raise serializers.ValidationError("Quick replies must be non-empty strings.")
            if len(item) > 120:
                raise serializers.ValidationError(
                    "Each quick reply must be 120 characters or fewer."
                )
            cleaned_items.append(item.strip())
        cleaned[lang] = cleaned_items
    return cleaned


def validate_business_hours(value):
    if value in ({}, None):
        return {}
    if not isinstance(value, dict):
        raise serializers.ValidationError("business_hours must be an object.")
    days = value.get("days")
    if (
        not isinstance(days, list)
        or not days
        or any(
            isinstance(day, bool) or not isinstance(day, int) or day < 0 or day > 6 for day in days
        )
        or len(set(days)) != len(days)
    ):
        raise serializers.ValidationError("days must be a non-empty list of unique integers 0-6.")
    open_time = value.get("open")
    close_time = value.get("close")
    if not isinstance(open_time, str) or not TIME_RE.fullmatch(open_time):
        raise serializers.ValidationError("open must be HH:MM.")
    if not isinstance(close_time, str) or not TIME_RE.fullmatch(close_time):
        raise serializers.ValidationError("close must be HH:MM.")
    return {"days": sorted(days), "open": open_time, "close": close_time}


class WidgetSettingsSerializer(serializers.Serializer):
    brand_color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", required=False)
    widget_greeting_en = serializers.CharField(max_length=255, required=False, allow_blank=True)
    widget_greeting_bn = serializers.CharField(max_length=255, required=False, allow_blank=True)
    quick_replies = serializers.JSONField(required=False)
    launcher_position = serializers.ChoiceField(choices=["right", "left"], required=False)
    launcher_shape = serializers.ChoiceField(
        choices=["circle", "rounded", "square"], required=False
    )
    powered_by = serializers.BooleanField(required=False)

    def validate_brand_color(self, value):
        if not brand_color_has_readable_text(value):
            raise serializers.ValidationError(
                "Choose a lighter or darker color so text stays readable."
            )
        return value.upper()

    def validate_quick_replies(self, value):
        return validate_quick_replies(value)


class BusinessSettingsSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    name_bn = serializers.CharField(max_length=150, required=False, allow_blank=True)
    escalation_email = serializers.EmailField(required=False, allow_blank=True)
    business_hours = serializers.JSONField(required=False)
    supported_languages = serializers.ListField(
        child=serializers.ChoiceField(choices=["en", "bn"]), required=False, allow_empty=False
    )
    default_language = serializers.ChoiceField(choices=["en", "bn"], required=False)

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Business name is required.")
        return cleaned

    def validate_business_hours(self, value):
        return validate_business_hours(value)

    def validate_supported_languages(self, value):
        if not value:
            raise serializers.ValidationError("Choose at least one language.")
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Languages must be unique.")
        return value


class WidgetKeySerializer(serializers.ModelSerializer):
    class Meta:
        model = WidgetKey
        fields = ["id", "name", "public_key", "is_active", "allowed_domains", "created_at"]
        read_only_fields = ["id", "name", "public_key", "is_active", "created_at"]


class WidgetKeyUpdateSerializer(serializers.Serializer):
    allowed_domains = serializers.ListField(
        child=serializers.CharField(max_length=253), allow_empty=True, max_length=50
    )

    def validate_allowed_domains(self, value):
        cleaned = []
        for raw in value:
            domain = str(raw).strip().lower()
            if not DOMAIN_RE.fullmatch(domain):
                raise serializers.ValidationError(f"Invalid domain: {raw}")
            if domain not in cleaned:
                cleaned.append(domain)
        return cleaned


class LeadSerializer(serializers.ModelSerializer):
    website = serializers.CharField(required=False, allow_blank=True, write_only=True, default="")

    class Meta:
        model = Lead
        fields = [
            "name",
            "business_name",
            "phone",
            "email",
            "message",
            "language",
            "website",
        ]
        extra_kwargs = {
            "name": {"required": True},
            "business_name": {"required": True},
            "phone": {"required": True},
            "email": {"required": True},
            "message": {"required": False, "allow_blank": True},
            "language": {"required": False},
        }

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Name is required.")
        return cleaned

    def validate_business_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Business name is required.")
        return cleaned

    def validate_phone(self, value):
        cleaned = re.sub(r"[\s-]", "", value or "")
        if not BD_PHONE_RE.fullmatch(cleaned):
            raise serializers.ValidationError("Enter a valid Bangladeshi mobile number.")
        return cleaned
