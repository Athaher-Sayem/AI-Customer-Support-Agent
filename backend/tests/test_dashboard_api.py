import pytest
from rest_framework.test import APIClient

from apps.chat.models import Conversation
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tenants.models import WidgetKey
from apps.tickets.models import Ticket, UnansweredQuestion
from apps.tickets.services import record_unanswered
from tests.conftest import llm_json, make_business_client, make_user

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


def make_chunk(business, text="Return policy allows returns within 7 days.", embedding=None):
    source = KnowledgeSource.objects.create(business=business, kind="upload", name="Docs")
    document = Document.objects.create(
        business=business,
        source=source,
        title="Return Policy",
        file="knowledge/2026/12/return.pdf",
        file_type="pdf",
    )
    return Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text=text,
        language="en",
        embedding=embedding if embedding is not None else vec(0),
        source_title="Return Policy",
        page=2,
    )


def public_session(business):
    key = WidgetKey.objects.get(business=business)
    client = APIClient()
    session = client.post(
        "/api/v1/chat/sessions/", {}, format="json", HTTP_X_WIDGET_KEY=key.public_key
    ).json()
    return client, key, session


def public_send(client, key, session, text):
    return client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": text},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def public_poll(client, key, session, after=0):
    return client.get(
        f"/api/v1/chat/sessions/{session['id']}/messages/?after={after}",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def test_agent_reply_appears_in_widget_poll_and_assigns_ticket(
    business, agent_client, agent_user, fake_embeddings, fake_llm
):
    fake = fake_llm([])
    client, key, session = public_session(business)
    escalated = public_send(client, key, session, "Do you offer drone delivery?").json()
    ticket_id = escalated["ticket_id"]
    assert ticket_id
    ticket = Ticket.objects.get(pk=ticket_id)

    listed = agent_client.get("/api/v1/dashboard/tickets/")
    assert listed.status_code == 200
    results = listed.json()["results"]
    assert [t["id"] for t in results] == [ticket_id]
    assert results[0]["conversation"]["id"] == session["id"]

    reply = agent_client.post(
        f"/api/v1/dashboard/tickets/{ticket_id}/messages/",
        {"body": "Hi, happy to help! Checking now."},
        format="json",
    )
    assert reply.status_code == 201, reply.content
    ticket.refresh_from_db()
    assert ticket.status == "assigned"
    assert ticket.assignee_id == agent_user.id
    conversation = Conversation.objects.get(public_id=session["id"])
    assert conversation.status == "with_human"

    polled = public_poll(client, key, session).json()
    agent_messages = [m for m in polled["messages"] if m["role"] == "agent"]
    assert len(agent_messages) == 1
    assert agent_messages[0]["content"] == "Hi, happy to help! Checking now."
    assert agent_messages[0]["sender_name"] == "Agent"

    while_open = public_send(client, key, session, "Thanks, waiting...").json()
    assert while_open["needs_human"] is True
    assert while_open["ticket_id"] == ticket_id
    assert while_open["message_id"] is None
    assert fake.calls == []

    resolved = agent_client.post(f"/api/v1/dashboard/tickets/{ticket_id}/resolve/")
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None
    conversation.refresh_from_db()
    assert conversation.status == "bot"
    late_reply = agent_client.post(
        f"/api/v1/dashboard/tickets/{ticket_id}/messages/", {"body": "Too late"}, format="json"
    )
    assert late_reply.status_code == 400


def test_ticket_filters_search_and_assignee_me(
    business, agent_client, agent_user, owner_client, fake_embeddings, fake_llm
):
    fake_llm([])
    client, key, session = public_session(business)
    first = public_send(client, key, session, "Do you have drone delivery?").json()["ticket_id"]
    client2, key2, session2 = public_session(business)
    second = public_send(client2, key2, session2, "Can I pay with bitcoin?").json()["ticket_id"]
    agent_client.post(
        f"/api/v1/dashboard/tickets/{first}/messages/", {"body": "On it"}, format="json"
    )
    assert (
        agent_client.get("/api/v1/dashboard/tickets/", {"assignee": "me"}).json()["results"][0][
            "id"
        ]
        == first
    )
    open_results = agent_client.get("/api/v1/dashboard/tickets/", {"status": "open"}).json()[
        "results"
    ]
    assert [t["id"] for t in open_results] == [second]
    search = agent_client.get("/api/v1/dashboard/tickets/", {"search": "drone"}).json()["results"]
    assert [t["id"] for t in search] == [first]
    assigned = agent_client.post(
        f"/api/v1/dashboard/tickets/{second}/assign/", {"assignee_id": agent_user.id}, format="json"
    )
    assert assigned.status_code == 200
    assert assigned.json()["assignee"]["id"] == agent_user.id
    assert assigned.json()["status"] == "assigned"
    non_member = make_user("stranger@example.com", "Stranger")
    bad = agent_client.post(
        f"/api/v1/dashboard/tickets/{second}/assign/", {"assignee_id": non_member.id}, format="json"
    )
    assert bad.status_code == 400


def test_cross_business_ticket_is_404(
    business, other_business, owner_client, fake_embeddings, fake_llm
):
    fake_llm([])
    client, key, session = public_session(business)
    ticket_id = public_send(client, key, session, "Do you have drone delivery?").json()["ticket_id"]
    other_user = make_user("other-dash@example.com", "Other")
    from apps.tenants.models import BusinessMember

    BusinessMember.objects.create(business=other_business, user=other_user, role="owner")
    other_client = make_business_client(other_user, other_business)
    assert other_client.get(f"/api/v1/dashboard/tickets/{ticket_id}/").status_code == 404
    assert (
        other_client.post(
            f"/api/v1/dashboard/tickets/{ticket_id}/messages/", {"body": "hack"}, format="json"
        ).status_code
        == 404
    )
    assert other_client.post(f"/api/v1/dashboard/tickets/{ticket_id}/resolve/").status_code == 404
    assert other_client.get("/api/v1/dashboard/tickets/").json()["results"] == []


def test_gaps_preview_promote_permissions_and_ignore(
    business, owner_client, agent_client, fake_embeddings
):
    row = record_unanswered(business, "Do you deliver nationwide?", language="en")
    listed = agent_client.get("/api/v1/dashboard/knowledge-gaps/", {"status": "open"})
    assert listed.status_code == 200
    assert [g["id"] for g in listed.json()["results"]] == [row.id]
    preview = agent_client.post(
        f"/api/v1/dashboard/knowledge-gaps/{row.id}/preview/",
        {"answer_en": "Yes, nationwide in 3 days."},
        format="json",
    )
    assert preview.status_code == 200
    assert preview.json() == {
        "bn": "Yes, nationwide in 3 days.",
        "en": "Yes, nationwide in 3 days.",
    }
    preview2 = owner_client.post(
        f"/api/v1/dashboard/knowledge-gaps/{row.id}/preview/",
        {"answer_bn": "হ্যাঁ, সারা দেশে।"},
        format="json",
    ).json()
    assert preview2 == {"bn": "হ্যাঁ, সারা দেশে।", "en": "হ্যাঁ, সারা দেশে।"}
    forbidden = agent_client.post(
        f"/api/v1/dashboard/knowledge-gaps/{row.id}/promote/",
        {"answer_en": "Yes nationwide."},
        format="json",
    )
    assert forbidden.status_code == 403
    promoted = owner_client.post(
        f"/api/v1/dashboard/knowledge-gaps/{row.id}/promote/",
        {"answer_en": "Yes nationwide in 3 days.", "answer_bn": "হ্যাঁ, ৩ দিনে।"},
        format="json",
    )
    assert promoted.status_code == 200, promoted.content
    assert promoted.json()["unanswered"]["status"] == "answered"
    assert promoted.json()["faq"]["question_en"] == "Do you deliver nationwide?"
    assert (
        owner_client.post(
            f"/api/v1/dashboard/knowledge-gaps/{row.id}/promote/",
            {"answer_en": "Again"},
            format="json",
        ).status_code
        == 400
    )
    open_list = owner_client.get("/api/v1/dashboard/knowledge-gaps/", {"status": "open"}).json()[
        "results"
    ]
    assert open_list == []
    other = record_unanswered(business, "Another question", language="en")
    ignored = owner_client.post(f"/api/v1/dashboard/knowledge-gaps/{other.id}/ignore/")
    assert ignored.status_code == 200 and ignored.json()["status"] == "ignored"


def test_test_chat_persists_history_is_excluded_from_lists_and_has_no_side_effects(
    business, owner_client, fake_embeddings, fake_llm
):
    chunk = make_chunk(business)
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            ),
            llm_json(
                answer="Within 7 days of delivery.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            ),
        ]
    )
    first = owner_client.post("/api/v1/dashboard/test-chat/", {"message": query}, format="json")
    assert first.status_code == 200, first.content
    body = first.json()
    assert body["reply"] == "Within 7 days."
    assert body["sources"][0]["chunk_id"] == chunk.id
    assert body["conversation_id"]
    second = owner_client.post(
        "/api/v1/dashboard/test-chat/",
        {"message": query, "conversation_id": body["conversation_id"]},
        format="json",
    ).json()
    assert second["conversation_id"] == body["conversation_id"]
    assert len(fake.calls) == 2
    conversation = Conversation.objects.get(public_id=body["conversation_id"])
    assert conversation.is_test is True
    assert conversation.messages.count() == 4
    assert owner_client.get("/api/v1/dashboard/conversations/").json()["results"] == []
    assert owner_client.get("/api/v1/dashboard/tickets/").json()["results"] == []
    assert owner_client.get("/api/v1/dashboard/tickets/").json()["count"] == 0

    third = owner_client.post(
        "/api/v1/dashboard/test-chat/",
        {"message": "zzzz no match", "conversation_id": body["conversation_id"]},
        format="json",
    ).json()
    assert third["needs_human"] is True
    assert Ticket.objects.count() == 0 and UnansweredQuestion.objects.count() == 0
    business.refresh_from_db()
    assert business.onboarding_meta.get("tested_bot") is True
    overview = owner_client.get("/api/v1/dashboard/overview/").json()
    checklist = {item["key"]: item["done"] for item in overview["checklist"]}
    assert checklist["test_bot"] is True


def test_overview_flags_and_onboarding_actions(
    business, owner_client, agent_client, fake_embeddings
):
    initial = owner_client.get("/api/v1/dashboard/overview/").json()
    checklist = {item["key"]: item["done"] for item in initial["checklist"]}
    assert checklist == {
        "add_knowledge": False,
        "connect_store": False,
        "test_bot": False,
        "add_widget": False,
    }
    assert initial["dismissed"] is False
    assert initial["open_tickets"] == 0 and initial["open_gaps"] == 0
    assert initial["documents_ready"] == 0 and initial["has_confirmed_connection"] is False

    faq = owner_client.post(
        "/api/v1/dashboard/faqs/",
        {"question_en": "Q?", "answer_en": "A."},
        format="json",
    )
    assert faq.status_code == 201
    after_faq = owner_client.get("/api/v1/dashboard/overview/").json()
    assert {i["key"]: i["done"] for i in after_faq["checklist"]}["add_knowledge"] is True

    copied = agent_client.post(
        "/api/v1/dashboard/onboarding/actions/", {"action": "embed_copied"}, format="json"
    )
    assert copied.status_code == 200
    assert {
        i["key"]: i["done"]
        for i in owner_client.get("/api/v1/dashboard/overview/").json()["checklist"]
    }["add_widget"] is True
    assert (
        agent_client.post(
            "/api/v1/dashboard/onboarding/actions/", {"action": "dismiss"}, format="json"
        ).status_code
        == 403
    )
    dismissed = owner_client.post(
        "/api/v1/dashboard/onboarding/actions/", {"action": "dismiss"}, format="json"
    )
    assert dismissed.status_code == 200
    assert owner_client.get("/api/v1/dashboard/overview/").json()["dismissed"] is True
    reopened = owner_client.post(
        "/api/v1/dashboard/onboarding/actions/", {"action": "reopen"}, format="json"
    )
    assert reopened.status_code == 200
    assert owner_client.get("/api/v1/dashboard/overview/").json()["dismissed"] is False
    bad = owner_client.post(
        "/api/v1/dashboard/onboarding/actions/", {"action": "nope"}, format="json"
    )
    assert bad.status_code == 400


def test_unauthenticated_401_and_missing_business_header_403(business):
    anon = APIClient()
    assert anon.get("/api/v1/dashboard/tickets/").status_code == 401
    user = make_user("nobody@example.com", "Nobody")
    client = APIClient()
    client.force_authenticate(user=user)
    assert client.get("/api/v1/dashboard/tickets/").status_code == 403
    client.defaults["HTTP_X_BUSINESS_ID"] = str(business.id)
    assert client.get("/api/v1/dashboard/tickets/").status_code == 403


def test_ticket_detail_includes_conversation_messages_and_ticket_messages(
    business, agent_client, fake_embeddings, fake_llm
):
    fake_llm([])
    client, key, session = public_session(business)
    ticket_id = public_send(client, key, session, "Do you have drone delivery?").json()["ticket_id"]
    agent_client.post(
        f"/api/v1/dashboard/tickets/{ticket_id}/messages/", {"body": "Checking"}, format="json"
    )
    detail = agent_client.get(f"/api/v1/dashboard/tickets/{ticket_id}/").json()
    assert detail["id"] == ticket_id
    assert len(detail["messages"]) == 1 and detail["messages"][0]["body"] == "Checking"
    assert [m["role"] for m in detail["conversation_messages"]] == ["customer", "bot", "agent"]
