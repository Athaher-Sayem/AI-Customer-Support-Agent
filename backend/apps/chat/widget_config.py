from django.core.cache import cache

from apps.tenants.hours import is_open_now

CACHE_TTL_SECONDS = 300

DEFAULT_GREETINGS = {
    "en": "Hi! How can I help you today?",
    "bn": "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?",
}
DEFAULT_QUICK_REPLIES = {
    "en": ["Where is my order?", "What is your return policy?", "Do you deliver nationwide?"],
    "bn": ["আমার অর্ডার কোথায়?", "রিটার্ন নীতি কী?", "সারা দেশে ডেলিভারি দেন?"],
}
DEFAULT_SUGGESTED_QUESTIONS = DEFAULT_QUICK_REPLIES
DEFAULT_OUTSIDE_HOURS = {
    "en": "We're outside business hours right now. Leave a message and we'll reply on the next business day.",
    "bn": "এখন আমাদের অফিস সময়ের বাইরে। একটি বার্তা দিন, পরের কর্মদিবসে উত্তর দেব।",
}


def cache_key(public_key: str) -> str:
    return f"widget-config:{public_key}"


def _clean_language_map(raw, default: dict[str, str]) -> dict[str, str]:
    if not isinstance(raw, dict):
        return dict(default)
    result = {}
    for lang in ("en", "bn"):
        value = raw.get(lang)
        result[lang] = value.strip() if isinstance(value, str) and value.strip() else default[lang]
    return result


def _clean_quick_replies(raw) -> dict[str, list[str]]:
    if not isinstance(raw, dict):
        return {lang: list(values) for lang, values in DEFAULT_QUICK_REPLIES.items()}
    result: dict[str, list[str]] = {}
    for lang in ("en", "bn"):
        values = raw.get(lang)
        cleaned = (
            [str(item).strip() for item in values if str(item).strip()]
            if isinstance(values, list)
            else []
        )
        result[lang] = cleaned[:6] if cleaned else list(DEFAULT_SUGGESTED_QUESTIONS[lang])
    return result


def build_widget_config(widget_key) -> dict:
    business = widget_key.business
    greeting = _clean_language_map(
        {
            "en": business.widget_greeting_en,
            "bn": business.widget_greeting_bn,
        },
        DEFAULT_GREETINGS,
    )
    quick_replies = _clean_quick_replies(business.quick_replies)
    supported = [
        lang for lang in (business.supported_languages or ["en", "bn"]) if lang in ("en", "bn")
    ] or ["en", "bn"]
    return {
        "business": {"name": business.name, "logo_url": business.logo_url or ""},
        "brand_color": business.brand_color or "#0E6B57",
        "greeting": greeting,
        "quick_replies": quick_replies,
        "suggested_questions": {
            "en": quick_replies["en"][:3],
            "bn": quick_replies["bn"][:3],
        },
        "default_language": business.default_language or "en",
        "supported_languages": supported,
        "launcher_position": business.launcher_position or "right",
        "launcher_shape": business.launcher_shape or "circle",
        "powered_by": bool(business.powered_by),
        "is_open": is_open_now(business),
        "outside_hours_message": dict(DEFAULT_OUTSIDE_HOURS),
        "poll_interval_seconds": 3,
    }


def get_widget_config(widget_key) -> dict:
    key = cache_key(widget_key.public_key)
    cached = cache.get(key)
    if cached is not None:
        return cached
    payload = build_widget_config(widget_key)
    cache.set(key, payload, CACHE_TTL_SECONDS)
    return payload


def invalidate_widget_config_cache(business):
    for public_key in business.widget_keys.values_list("public_key", flat=True):
        cache.delete(cache_key(public_key))
