from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.chat.messages import canned
from apps.chat.models import Conversation, Message
from apps.common import embeddings
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tenants.models import Business
from apps.tickets.models import Ticket
from apps.tickets.services import record_unanswered


class Command(BaseCommand):
    help = "Seed a small support ticket, provenance source and knowledge gap on the demo business for screenshots/demo."

    def handle(self, *args, **options):
        business = Business.objects.filter(slug="demo-store", is_demo_store=True).first()
        if business is None:
            raise CommandError("Run `python manage.py seed_demo_store` first.")
        call_command("seed_demo_connection")
        if Ticket.objects.for_business(business).exists():
            self.stdout.write("Demo support data already seeded; nothing to do.")
            return

        passage = "Return policy allows returns within 7 days of delivery for unused items."
        vector = embeddings.get_embedding_client().embed_texts([passage])[0]
        source = KnowledgeSource.objects.create(business=business, kind="upload", name="Demo Docs")
        document = Document.objects.create(
            business=business,
            source=source,
            title="Return Policy",
            file="knowledge/demo/return-policy.pdf",
            file_type="pdf",
            status="ready",
            progress_stage="ready",
            page_count=2,
        )
        chunk = Chunk.objects.create(
            business=business,
            source=source,
            document=document,
            text=passage,
            language="en",
            embedding=vector,
            source_title="Return Policy",
            page=2,
            chunk_index=0,
            token_count=16,
        )

        conversation = Conversation.objects.create(
            business=business, language="en", status="waiting_human"
        )
        Message.objects.create(
            conversation=conversation,
            role="customer",
            content="What is your return policy?",
            language="en",
        )
        Message.objects.create(
            conversation=conversation,
            role="bot",
            content="You can return unused items within 7 days of delivery.",
            language="en",
            confidence=0.93,
            answerable=True,
            sources=[
                {
                    "chunk_id": chunk.id,
                    "document_title": "Return Policy",
                    "page": 2,
                    "passage": passage,
                    "score": 0.94,
                }
            ],
        )
        Message.objects.create(
            conversation=conversation,
            role="customer",
            content="Do you offer drone delivery on Mars?",
            language="en",
        )
        ticket = Ticket.objects.create(
            business=business,
            conversation=conversation,
            reason="unanswerable",
            priority="normal",
            status="open",
        )
        Message.objects.create(
            conversation=conversation,
            role="bot",
            content=canned("ESCALATION_REPLY", "en"),
            language="en",
            confidence=0.0,
            answerable=False,
            needs_human=True,
            meta={"ticket_id": ticket.id, "reason": "unanswerable"},
        )
        record_unanswered(business, "Do you offer drone delivery on Mars?", language="en")
        record_unanswered(business, "Can drones deliver to Mars?", language="en")
        self.stdout.write(
            self.style.SUCCESS(f"Seeded demo support data: ticket #{ticket.id}, chunk #{chunk.id}.")
        )
