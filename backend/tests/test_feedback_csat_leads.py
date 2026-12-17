import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.chat.models import Conversation, Message
from apps.chat.throttling import LeadsIPThrottle
from apps.tenants.models import Lead, WidgetKey
from apps.tickets.models import CSATRating, Ticket, UnansweredQuestion

pytestmark = pytest.mark.django_db


def make_session(business, client=None):
    client = client or APIClient()
    key = WidgetKey.objects.get(business=business)
    created = client.post(
        "/api/v1/chat/sessions/", {}, format="json", HTTP_X_WIDGET_KEY=key.public_key
    )
    assert created.status_code == 201, created.content
    return client, key, created.json()


def send(client, key, session, text):
    return client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": text},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def feedback(client, key, session, message_id, rating):
    return client.post(
        f"/api/v1/chat/messages/{message_id}/feedback/",
        {"rating": rating},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def make_bot_exchange(business, client, key, session, question, answer="The answer."):
    customer = Message.objects.create(
        conversation_id=Conversation.objects.get(public_id=session["id"]).id,
        role="customer",
        content=question,
        language="en",
    )
    conversation = Conversation.objects.get(public_id=session["id"])
    bot = Message.objects.create(
        conversation=conversation,
        role="bot",
        content=answer,
        language="en",
        answerable=True,
        confidence=0.9,
    )
    return conversation, customer, bot


def test_thumbs_down_logs_unanswered_once_with_preceding_question(business, fake_embeddings):
    client, key, session = make_session(business)
    _, customer, bot = make_bot_exchange(business, client, key, session, "Do you deliver to Mars?")
    first = feedback(client, key, session, bot.id, "down")
    assert first.status_code == 200
    assert first.json() == {"id": bot.id, "feedback": "down"}
    rows = list(UnansweredQuestion.objects.for_business(business))
    assert len(rows) == 1
    assert rows[0].question == "Do you deliver to Mars?"
    assert rows[0].count == 1
    assert rows[0].source_message_id == bot.id
    # Voting down again (or calling again) never logs a second unanswered question.
    second = feedback(client, key, session, bot.id, "down")
    assert second.status_code == 200
    rows[0].refresh_from_db()
    assert UnansweredQuestion.objects.for_business(business).count() == 1
    assert rows[0].count == 1
    assert customer.id < bot.id


def test_thumbs_up_no_unanswered_row_and_switching_vote_updates(business, fake_embeddings):
    client, key, session = make_session(business)
    _, _, bot = make_bot_exchange(business, client, key, session, "What are your hours?")
    up = feedback(client, key, session, bot.id, "up")
    assert up.status_code == 200 and up.json()["feedback"] == "up"
    assert UnansweredQuestion.objects.for_business(business).count() == 0
    bot.refresh_from_db()
    assert bot.feedback == "up"
    down = feedback(client, key, session, bot.id, "down")
    assert down.json()["feedback"] == "down"
    bot.refresh_from_db()
    assert bot.feedback == "down"
    assert UnansweredQuestion.objects.for_business(business).count() == 1
    up_again = feedback(client, key, session, bot.id, "up")
    assert up_again.json()["feedback"] == "up"


def test_feedback_other_business_message_404(business, other_business):
    client, key, session = make_session(business)
    _, _, bot = make_bot_exchange(business, client, key, session, "Question?")
    other_client, other_key, other_session = make_session(other_business)
    response = feedback(other_client, other_key, other_session, bot.id, "down")
    assert response.status_code == 404


def test_feedback_rejects_non_bot_message_and_bad_rating(business):
    client, key, session = make_session(business)
    conversation = Conversation.objects.get(public_id=session["id"])
    customer = Message.objects.create(
        conversation=conversation, role="customer", content="Hi", language="en"
    )
    assert feedback(client, key, session, customer.id, "down").status_code == 404
    _, _, bot = make_bot_exchange(business, client, key, session, "Q")
    assert feedback(client, key, session, bot.id, "sideways").status_code == 400


def test_csat_requires_resolved_ticket_400(business):
    client, key, session = make_session(business)
    conversation = Conversation.objects.get(public_id=session["id"])
    url = f"/api/v1/chat/sessions/{session['id']}/csat/"
    headers = {
        "HTTP_X_WIDGET_KEY": key.public_key,
        "HTTP_X_SESSION_TOKEN": session["session_token"],
    }
    no_ticket = client.post(url, {"score": 5}, format="json", **headers)
    assert no_ticket.status_code == 400
    Ticket.objects.create(business=business, conversation=conversation)
    open_ticket = client.post(url, {"score": 5}, format="json", **headers)
    assert open_ticket.status_code == 400


def test_csat_creates_rating_and_poll_sets_csat_requested_then_false(business):
    client, key, session = make_session(business)
    conversation = Conversation.objects.get(public_id=session["id"])
    ticket = Ticket.objects.create(business=business, conversation=conversation, status="resolved")
    url = f"/api/v1/chat/sessions/{session['id']}/csat/"
    poll = client.get(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    ).json()
    assert poll["csat_requested"] is True
    created = client.post(
        url,
        {"score": 5, "comment": "Great help"},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )
    assert created.status_code == 201
    body = created.json()
    assert body["score"] == 5 and body["ticket_id"] == ticket.id
    assert CSATRating.objects.for_business(business).filter(conversation=conversation).count() == 1
    poll2 = client.get(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    ).json()
    assert poll2["csat_requested"] is False


def test_csat_duplicate_409_and_invalid_score_400(business):
    client, key, session = make_session(business)
    conversation = Conversation.objects.get(public_id=session["id"])
    Ticket.objects.create(business=business, conversation=conversation, status="closed")
    url = f"/api/v1/chat/sessions/{session['id']}/csat/"
    headers = {
        "HTTP_X_WIDGET_KEY": key.public_key,
        "HTTP_X_SESSION_TOKEN": session["session_token"],
    }
    assert client.post(url, {"score": 0}, format="json", **headers).status_code == 400
    assert client.post(url, {"score": 6}, format="json", **headers).status_code == 400
    assert client.post(url, {"score": 4}, format="json", **headers).status_code == 201
    duplicate = client.post(url, {"score": 5}, format="json", **headers)
    assert duplicate.status_code == 409


def lead_payload(**extra):
    payload = {
        "name": "Nusrat Jahan",
        "business_name": "Nusrat Fashion",
        "phone": "01712345678",
        "email": "nusrat@example.com",
        "message": "We get many order questions.",
        "language": "en",
    }
    payload.update(extra)
    return payload


def test_lead_valid_saves_and_emails(mailoutbox, django_capture_on_commit_callbacks):
    client = APIClient()
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post("/api/v1/public/leads/", lead_payload(website=""), format="json")
    assert response.status_code == 201
    lead = Lead.objects.get(pk=response.json()["id"])
    assert lead.business_name == "Nusrat Fashion"
    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert mail.subject == "New demo booking: Nusrat Fashion"
    assert "New demo booking for AI Customer Support Agent" in mail.body
    assert "01712345678" in mail.body and "nusrat@example.com" in mail.body


def test_lead_invalid_phone_or_email_400():
    client = APIClient()
    bad_phone = client.post("/api/v1/public/leads/", lead_payload(phone="12345"), format="json")
    assert bad_phone.status_code == 400 and "phone" in bad_phone.json()
    bad_email = client.post(
        "/api/v1/public/leads/", lead_payload(email="not-an-email"), format="json"
    )
    assert bad_email.status_code == 400 and "email" in bad_email.json()
    assert Lead.objects.count() == 0


def test_lead_honeypot_silently_dropped(mailoutbox, django_capture_on_commit_callbacks):
    client = APIClient()
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            "/api/v1/public/leads/", lead_payload(website="http://spam.example"), format="json"
        )
    assert response.status_code == 201
    assert response.json() == {"id": None}
    assert Lead.objects.count() == 0
    assert mailoutbox == []


def test_lead_throttled_429(monkeypatch):
    cache.clear()
    monkeypatch.setattr(LeadsIPThrottle, "THROTTLE_RATES", {"leads": "1/hour"})
    client = APIClient()
    first = client.post("/api/v1/public/leads/", lead_payload(), format="json")
    assert first.status_code == 201
    second = client.post("/api/v1/public/leads/", lead_payload(), format="json")
    assert second.status_code == 429
