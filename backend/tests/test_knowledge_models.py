import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from pgvector.django import CosineDistance

from apps.common.scoping import BusinessScopedModel
from apps.knowledge.models import Chunk, Document, FAQEntry, KnowledgeSource
from apps.tenants.models import Business

pytestmark = pytest.mark.django_db

User = get_user_model()


def make_business(slug="shop"):
    return Business.objects.create(name=slug.title(), slug=slug)


def zero_vec():
    return [0.0] * 1024


def unit_vec(index):
    vec = zero_vec()
    vec[index] = 1.0
    return vec


@pytest.fixture
def business():
    return make_business()


@pytest.fixture
def source(business):
    return KnowledgeSource.objects.create(business=business, kind="upload", name="Uploads")


@pytest.fixture
def document(business, source):
    return Document.objects.create(
        business=business,
        source=source,
        title="Return Policy",
        file="knowledge/2026/12/policy.txt",
        file_type="txt",
    )


def test_pgvector_extension_enabled_and_hnsw_index_created():
    with connection.cursor() as cursor:
        cursor.execute("SELECT extname FROM pg_extension")
        assert "vector" in [row[0] for row in cursor.fetchall()]
        cursor.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'knowledge_chunk'")
        indexes = {row[0] for row in cursor.fetchall()}
    assert "chunk_embedding_hnsw" in indexes


def test_chunk_requires_exactly_one_owner(business, source, document):
    faq = FAQEntry.objects.create(business=business, question_en="Q?", answer_en="A.")
    both = Chunk(
        business=business,
        source=source,
        document=document,
        faq=faq,
        text="x",
        source_title="t",
        embedding=unit_vec(0),
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        both.save()
    neither = Chunk(
        business=business, source=source, text="x", source_title="t", embedding=unit_vec(0)
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        neither.save()
    ok = Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text="hello",
        source_title="Return Policy",
        embedding=unit_vec(1),
    )
    assert ok.pk


def test_vector_similarity_query_orders_by_cosine_distance(business, source, document):
    near = Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text="near",
        source_title="d",
        embedding=unit_vec(0),
    )
    far = Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text="far",
        source_title="d",
        embedding=unit_vec(1),
    )
    query = unit_vec(0)
    results = list(
        Chunk.objects.for_business(business)
        .annotate(distance=CosineDistance("embedding", query))
        .order_by("distance")
    )
    assert [c.pk for c in results] == [near.pk, far.pk]
    assert results[0].distance == pytest.approx(0.0, abs=1e-6)
    assert results[1].distance == pytest.approx(1.0, abs=1e-6)


def test_for_business_isolates_chunks(business, source, document):
    other = make_business("other")
    other_source = KnowledgeSource.objects.create(business=other, kind="upload", name="U")
    other_doc = Document.objects.create(
        business=other, source=other_source, title="B", file="knowledge/b.txt", file_type="txt"
    )
    mine = Chunk.objects.create(
        business=business, source=source, document=document, text="mine", source_title="m"
    )
    Chunk.objects.create(
        business=other, source=other_source, document=other_doc, text="theirs", source_title="t"
    )
    assert list(Chunk.objects.for_business(business).values_list("pk", flat=True)) == [mine.pk]


def test_meta_all_scoped_models_inherit_business_scoped_model():
    checked = 0
    for config in apps.get_app_configs():
        if config.name not in {"apps.knowledge"}:
            continue
        for model in config.get_models():
            checked += 1
            assert issubclass(model, BusinessScopedModel), model
    assert checked >= 4


def test_faq_validation_requires_question_and_answer(business):
    with pytest.raises(ValidationError):
        FAQEntry(business=business, answer_en="Only answer").full_clean()
    with pytest.raises(ValidationError):
        FAQEntry(business=business, question_en="Only question").full_clean()
    FAQEntry(business=business, question_bn="প্রশ্ন?", answer_en="Answer.").full_clean()


def test_document_defaults_and_faq_str(business, source, document):
    assert document.status == "pending"
    assert document.progress_stage == "uploaded"
    faq = FAQEntry.objects.create(
        business=business, question_en="Return policy?", answer_bn="৭ দিনের মধ্যে ফেরত।"
    )
    assert "Return policy?" in str(faq)
