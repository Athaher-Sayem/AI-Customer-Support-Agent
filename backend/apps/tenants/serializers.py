from rest_framework import serializers

from .models import Business, BusinessMember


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
