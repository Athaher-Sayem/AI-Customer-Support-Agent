import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.common import embeddings
from apps.knowledge import retrieval
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tenants.models import Business

DATA = Path(__file__).resolve().parents[2] / "evaluation" / "store_policies.json"
LANGUAGES = {"en": "English", "bn": "Bangla", "banglish": "Banglish"}
TOP_K = 5


def score(ranks: list[int | None]) -> dict[str, float]:
    """Ranks start at 1. None means the right passage was not found."""
    total = len(ranks)
    return {
        "first": sum(rank == 1 for rank in ranks) / total,
        "top": sum(rank is not None for rank in ranks) / total,
        "mrr": sum(1 / rank for rank in ranks if rank) / total,
    }


class Command(BaseCommand):
    help = "Measure how often search finds the right store policy. Nothing is saved."

    def add_arguments(self, parser):
        parser.add_argument(
            "--min-top",
            type=float,
            default=0,
            help=f"Fail if hybrid search finds fewer passages than this in its top {TOP_K} (0 to 1)",
        )

    def handle(self, *args, min_top, **options):
        data = json.loads(DATA.read_text(encoding="utf-8"))
        with transaction.atomic():
            business, names = self._load(data["passages"])
            overall = self._report_questions(business, names, data["questions"])
            self._report_unanswerable(business, data["unanswerable"])
            transaction.set_rollback(True)
        if overall["top"] < min_top:
            raise CommandError(f"Hybrid search found {overall['top']:.0%}, below {min_top:.0%}")

    def _load(self, passages):
        business = Business.objects.create(name="Search evaluation", slug="search-evaluation")
        source = KnowledgeSource.objects.create(business=business, kind="upload", name="Policies")
        document = Document.objects.create(
            business=business, source=source, title="Policies", file="none.txt", file_type="txt"
        )
        vectors = embeddings.get_embedding_client().embed_texts(list(passages.values()))
        names = {}
        for (name, text), vector in zip(passages.items(), vectors, strict=True):
            chunk = Chunk.objects.create(
                business=business,
                source=source,
                document=document,
                text=text,
                embedding=vector,
                source_title=name,
            )
            names[chunk.id] = name
        return business, names

    def _searches(self, business):
        client = embeddings.get_embedding_client()
        return {
            "Meaning only": lambda text: [
                chunk.id for chunk, _ in retrieval.vector_search(business, client.embed_query(text))
            ],
            "Keywords only": lambda text: [
                chunk.id for chunk in retrieval.keyword_search(business, text)
            ],
            "Hybrid": lambda text: [
                hit.chunk_id for hit in retrieval.hybrid_search(business, text, k=TOP_K)
            ],
        }

    def _report_questions(self, business, names, questions):
        self.stdout.write(f"| Search | Questions | Right passage first | In top {TOP_K} | MRR |")
        self.stdout.write("|---|---|---|---|---|")
        for label, search in self._searches(business).items():
            every_rank = []
            for key, language in LANGUAGES.items():
                ranks = []
                for question in questions:
                    found = [names[chunk_id] for chunk_id in search(question[key])[:TOP_K]]
                    wanted = question["passage"]
                    ranks.append(found.index(wanted) + 1 if wanted in found else None)
                    if label == "Hybrid" and ranks[-1] != 1:
                        self.stderr.write(f"{question[key]} | wanted {wanted}, found {found}")
                self._row(label, language, score(ranks))
                every_rank += ranks
            overall = score(every_rank)
            self._row(label, "All", overall)
        return overall

    def _row(self, label, language, result):
        self.stdout.write(
            f"| {label} | {language} | {result['first']:.0%} | {result['top']:.0%} "
            f"| {result['mrr']:.2f} |"
        )

    def _report_unanswerable(self, business, questions):
        empty = sum(not retrieval.hybrid_search(business, text) for text in questions)
        self.stdout.write(
            f"\nQuestions the store cannot answer: search returned nothing for {empty} of "
            f"{len(questions)}. The rest rely on the language model to say it does not know."
        )
