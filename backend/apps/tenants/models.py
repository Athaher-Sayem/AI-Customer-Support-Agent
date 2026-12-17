import secrets

from django.conf import settings
from django.db import models
from django.utils.text import slugify


def default_supported_languages():
    return ["en", "bn"]


def default_quick_replies():
    return {"en": [], "bn": []}


def generate_widget_key():
    return "wk_" + secrets.token_urlsafe(24)


class Business(models.Model):
    name = models.CharField(max_length=150)
    name_bn = models.CharField(max_length=150, blank=True)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    default_language = models.CharField(
        max_length=8, choices=[("en", "English"), ("bn", "Bangla")], default="en"
    )
    supported_languages = models.JSONField(default=default_supported_languages)
    escalation_email = models.EmailField(blank=True)
    brand_color = models.CharField(max_length=7, default="#0E6B57")
    logo_url = models.URLField(blank=True)
    widget_greeting_en = models.CharField(max_length=255, default="Hi! How can I help you today?")
    widget_greeting_bn = models.CharField(
        max_length=255, default="আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?"
    )
    quick_replies = models.JSONField(default=default_quick_replies)
    launcher_position = models.CharField(
        max_length=10, choices=[("right", "Right"), ("left", "Left")], default="right"
    )
    launcher_shape = models.CharField(
        max_length=10,
        choices=[("circle", "Circle"), ("rounded", "Rounded"), ("square", "Square")],
        default="circle",
    )
    powered_by = models.BooleanField(default=True)
    business_hours = models.JSONField(default=dict, blank=True)
    timezone = models.CharField(max_length=64, default="Asia/Dhaka")
    is_active = models.BooleanField(default=True)
    is_demo_store = models.BooleanField(default=False)
    onboarding_meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        verbose_name_plural = "businesses"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "business"
            slug = base
            counter = 2
            while Business.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


class BusinessMember(models.Model):
    ROLE_CHOICES = [("owner", "Owner"), ("agent", "Agent")]

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="business_memberships"
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="agent")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "user"], name="uniq_business_member")
        ]
        ordering = ["id"]

    def __str__(self):
        return f"{self.user} @ {self.business} ({self.role})"


class WidgetKey(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="widget_keys")
    public_key = models.CharField(max_length=64, unique=True, default=generate_widget_key)
    name = models.CharField(max_length=100, default="Default")
    allowed_domains = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.business})"


class Lead(models.Model):
    LANGUAGE_CHOICES = [("en", "English"), ("bn", "Bangla")]

    name = models.CharField(max_length=150)
    business_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32)
    email = models.EmailField()
    message = models.TextField(blank=True)
    language = models.CharField(max_length=8, choices=LANGUAGE_CHOICES, default="en")
    source = models.CharField(max_length=32, default="landing")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.name} @ {self.business_name}"
