import pytest
from django.test import override_settings

from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.knowledge.retrieval import (
    hybrid_search,
    keyword_search,
    vector_search,
)

pytestmark = pytest.mark.django_db


def vec(index, value=1.0):
    values = [0.0] * 1024
    values[index] = value
    return values


def blend(first, second, a=0.8, b=0.6):
    values = [0.0] * 1024
    values[first] = a
    values[second] = b
    return values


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


def make_chunk(business, source, document, text, embedding=None, **kwargs):
    defaults = {"source_title": "Return Policy", "page": kwargs.pop("page", None)}
    defaults.update(kwargs)
    return Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text=text,
        embedding=embedding if embedding is not None else vec(5),
        **defaults,
    )


def test_vector_search_orders_by_similarity_and_applies_threshold(business, source, document):
    near = make_chunk(business, source, document, "near", embedding=vec(0))
    far = make_chunk(business, source, document, "far", embedding=vec(1))
    hits = vector_search(business, vec(0))
    assert [chunk.pk for chunk, _ in hits] == [near.pk]
    assert hits[0][1] == pytest.approx(1.0, abs=1e-6)
    with override_settings(RAG_MIN_SIMILARITY=0.0):
        everything = vector_search(business, vec(0))
    assert [chunk.pk for chunk, _ in everything] == [near.pk, far.pk]
    assert everything[1][1] == pytest.approx(0.0, abs=1e-6)


def test_keyword_search_finds_english_and_bangla_terms(business, source, document):
    english = make_chunk(
        business,
        source,
        document,
        "What is your return policy? Returns are accepted within seven days.",
    )
    bangla = make_chunk(
        business,
        source,
        document,
        "আমাদের রিটার্ন পলিসি কী? সাত দিনের মধ্যে ফেরত দেওয়া যায়।",
    )
    make_chunk(business, source, document, "We are located in Dhaka.")
    english_hits = keyword_search(business, "return policy")
    assert english_hits[0].pk == english.pk
    bangla_hits = keyword_search(business, "রিটার্ন পলিসি")
    assert bangla.pk in [chunk.pk for chunk in bangla_hits]
    assert keyword_search(business, "   ") == []


def test_hybrid_rrf_dedupes_chunk_found_by_both(business, source, document, fake_embeddings):
    query = "return policy"
    fake_embeddings.set(query, vec(0))
    chunk_both = make_chunk(
        business,
        source,
        document,
        "return policy return policy refund rules",
        embedding=vec(0),
        page=2,
    )
    chunk_keyword = make_chunk(
        business,
        source,
        document,
        "return policy details for customers",
        embedding=vec(1),
    )
    results = hybrid_search(business, query)
    ids = [item.chunk_id for item in results]
    assert ids == [chunk_both.pk, chunk_keyword.pk]
    assert len(ids) == len(set(ids))
    assert results[0].rrf_score == pytest.approx(2 / 61)
    assert results[1].rrf_score == pytest.approx(1 / 62)
    assert results[0].vector_similarity == pytest.approx(1.0, abs=1e-6)
    assert results[1].vector_similarity is None
    assert results[0].document_title == "Return Policy"
    assert results[0].page == 2
    assert results[0].text == chunk_both.text
    assert results[0].document_id == document.id


def test_hybrid_search_respects_k_and_business_isolation(
    business, other_business, source, document, fake_embeddings
):
    query = "return policy"
    fake_embeddings.set(query, vec(0))
    mine = make_chunk(business, source, document, "return policy ours", embedding=vec(0))
    other_source = KnowledgeSource.objects.create(
        business=other_business, kind="upload", name="Theirs"
    )
    other_doc = Document.objects.create(
        business=other_business,
        source=other_source,
        title="Other policy",
        file="knowledge/other.txt",
        file_type="txt",
    )
    Chunk.objects.create(
        business=other_business,
        source=other_source,
        document=other_doc,
        text="return policy theirs",
        embedding=vec(0),
        source_title="Other policy",
    )
    results = hybrid_search(business, query, k=1)
    assert [item.chunk_id for item in results] == [mine.pk]
    all_results = hybrid_search(business, query)
    assert [item.chunk_id for item in all_results] == [mine.pk]


def test_hybrid_search_overrides_rag_settings(business, source, document, fake_embeddings):
    query = "zzz"
    fake_embeddings.set(query, vec(0))
    top = make_chunk(business, source, document, "alpha note", embedding=blend(0, 1, 0.8, 0.6))
    make_chunk(business, source, document, "beta note", embedding=blend(0, 1, 0.6, 0.8))
    with override_settings(RAG_TOP_K=1):
        results = hybrid_search(business, query)
    assert [item.chunk_id for item in results] == [top.pk]
    with override_settings(RAG_MIN_SIMILARITY=0.99):
        assert hybrid_search(business, query) == []


def test_hybrid_search_without_matches_returns_empty(business, fake_embeddings):
    fake_embeddings.set("nothing", vec(0))
    assert hybrid_search(business, "nothing") == []


def test_vector_search_ignores_null_embeddings(business, source, document):
    make_chunk(business, source, document, "no embedding", embedding=None)
    Chunk.objects.filter(text="no embedding").update(embedding=None)
    assert vector_search(business, vec(0)) == []


def test_keyword_search_matches_a_whole_question(business, source, document):
    warranty = make_chunk(business, source, document, "Electronics carry a 6 month warranty.")
    make_chunk(business, source, document, "Our support team answers from 9 am.")
    hits = keyword_search(business, "What is the warranty on the smart watch?")
    assert hits == [warranty]
    assert keyword_search(business, "what is it?") == []


def test_common_words_do_not_outrank_meaning(business, source, document, fake_embeddings):
    query = "delivery charge"
    fake_embeddings.set(query, vec(0))
    right = make_chunk(business, source, document, "Shipping costs 60 taka.", embedding=vec(0))
    close = [0.0] * 1024
    close[0], close[1] = 0.8, 0.6
    wordy = make_chunk(
        business, source, document, "delivery delivery charge address", embedding=close
    )
    assert [hit.chunk_id for hit in hybrid_search(business, query)] == [right.pk, wordy.pk]
