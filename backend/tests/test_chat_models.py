import pytest
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.chat.language import contains_bangla, detect_script_language
from apps.chat.messages import canned
from apps.chat.models import Conversation, Message
from apps.chat.permissions import HasWidgetKey, check_session_token, issue_session_token
from apps.tenants.models import WidgetKey

pytestmark = pytest.mark.django_db


def make_request(headers=None):
    raw = APIRequestFactory().get("/", **(headers or {}))
    return Request(raw)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("আমার অর্ডার কোথায়?", "bn"),
        ("Where is my order?", "en"),
        ("amar order kothay?", "en"),
        ("ORD-১২৩ কোথায়", "bn"),
        ("", "en"),
        ("12345", "en"),
        ("Return policy রিটার্ন পলিসি প্রযোজ্য", "bn"),
    ],
)
def test_detect_script_language_bangla_english_banglish(text, expected):
    assert detect_script_language(text) == expected


def test_contains_bangla():
    assert contains_bangla("রিটার্ন") is True
    assert contains_bangla("return") is False
    assert contains_bangla("") is False


def test_canned_messages_are_localized():
    en = canned("ESCALATION_REPLY", "en")
    bn = canned("ESCALATION_REPLY", "bn")
    assert en != bn
    assert canned("ESCALATION_REPLY", "banglish") == bn
    assert canned("HUMAN_HANDOFF_REPLY", "unknown-lang") == canned("HUMAN_HANDOFF_REPLY", "en")
    assert contains_bangla(bn)
    assert not contains_bangla(en)
    for key in [
        "UNANSWERABLE_REPLY",
        "ESCALATION_REPLY",
        "HUMAN_HANDOFF_REPLY",
        "LLM_UNAVAILABLE_REPLY",
        "VERIFICATION_REQUIRED_REPLY",
        "LOCKOUT_REPLY",
    ]:
        assert canned(key, "en") and canned(key, "bn")


def test_session_token_is_hashed_and_checked(business):
    conversation = Conversation.objects.create(business=business)
    token = issue_session_token(conversation)
    conversation.refresh_from_db()
    assert conversation.session_token_hash != token
    assert len(conversation.session_token_hash) == 64
    assert token not in conversation.session_token_hash
    assert check_session_token(conversation, token) is True
    assert check_session_token(conversation, token + "x") is False
    assert check_session_token(conversation, "") is False
    new_token = issue_session_token(conversation)
    assert new_token != token
    assert check_session_token(conversation, token) is False
    assert check_session_token(conversation, new_token) is True


def test_has_widget_key_rejects_unknown_and_inactive(business):
    key = WidgetKey.objects.get(business=business)
    perm = HasWidgetKey()
    ok_req = make_request({"HTTP_X_WIDGET_KEY": key.public_key})
    assert perm.has_permission(ok_req, None) is True
    assert ok_req.widget_key.pk == key.pk
    assert ok_req.business == business
    assert perm.has_permission(make_request({"HTTP_X_WIDGET_KEY": "wk_unknown"}), None) is False
    assert perm.has_permission(make_request(), None) is False
    key.is_active = False
    key.save(update_fields=["is_active"])
    assert perm.has_permission(make_request({"HTTP_X_WIDGET_KEY": key.public_key}), None) is False


def test_message_ordering_and_defaults(business):
    assert Conversation._meta.get_field("public_id").unique is True
    conversation = Conversation.objects.create(business=business)
    assert conversation.status == "bot"
    assert conversation.failed_attempts == 0
    assert conversation.verified_order_refs == []
    assert conversation.is_test is False
    first = Message.objects.create(conversation=conversation, role="customer", content="first")
    second = Message.objects.create(conversation=conversation, role="bot", content="second")
    assert list(conversation.messages.values_list("pk", flat=True)) == [first.pk, second.pk]
    assert first.sources == [] and first.ui == []
    assert first.answerable is None and first.confidence is None
    assert first.feedback == "" and first.needs_human is False
