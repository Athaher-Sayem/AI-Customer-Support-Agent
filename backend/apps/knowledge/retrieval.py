from dataclasses import dataclass
from functools import reduce
from operator import or_

from django.conf import settings
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from pgvector.django import CosineDistance

from apps.common import embeddings

from .models import Chunk

RRF_K = 60
VECTOR_CANDIDATES = 20
KEYWORD_CANDIDATES = 20
MAX_KEYWORDS = 30
# Words that appear in most questions and say nothing about the topic.
STOP_WORDS = frozenset("""
    a an and any are at be can could did do does for from get give have how i if in is it me my of
    on or our should so some that the their there they this to us was we what when where which who
    will with would you your
    আছে আমরা আমাকে আমার আমি আর আপনাদের আপনার এই এখন এটা ও কখন কত করা করতে কবে কি কী কীভাবে
    কোথায় কোন চাই জন্য থেকে দিন না পারব পারি যাবে লাগবে লাগে হবে
    ache ami amar amake apnader ar ei ekhon eta hobe jabe jonno kobe koto kothay ki kivabe kon
    korbo kora korte lage lagbe parbo pari theke
    """.split())


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    text: str
    document_title: str
    page: int | None
    vector_similarity: float | None
    rrf_score: float
    document_id: int | None
    faq_id: int | None


def vector_search(business, query_embedding, *, limit: int = VECTOR_CANDIDATES):
    min_similarity = float(settings.RAG_MIN_SIMILARITY)
    rows = (
        Chunk.objects.for_business(business)
        .filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", query_embedding))
        .filter(distance__lte=1.0 - min_similarity)
        .order_by("distance", "id")[:limit]
    )
    return [(chunk, float(1.0 - chunk.distance)) for chunk in rows]


def keyword_search(business, query: str, *, limit: int = KEYWORD_CANDIDATES):
    words = [word.strip("?!.,;:।\"'()").lower() for word in (query or "").split()]
    words = [word for word in words if word and word not in STOP_WORDS][:MAX_KEYWORDS]
    if not words:
        return []
    # Any word may match. A whole question almost never appears word for word in a passage.
    search_query = reduce(
        or_, (SearchQuery(word, config="simple", search_type="plain") for word in words)
    )
    search_vector = SearchVector("text", config="simple")
    return list(
        Chunk.objects.for_business(business)
        .annotate(text_vector=search_vector)
        .filter(text_vector=search_query)
        .annotate(rank=SearchRank(search_vector, search_query))
        .order_by("-rank", "id")[:limit]
    )


def _reciprocal_rank_fusion(ranked_lists, k: int = RRF_K):
    scores: dict[int, float] = {}
    entries: dict[int, dict] = {}
    for ranked in ranked_lists:
        for rank, (chunk, similarity) in enumerate(ranked, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (k + rank)
            entry = entries.setdefault(chunk.id, {"chunk": chunk, "vector_similarity": None})
            if similarity is not None:
                entry["vector_similarity"] = similarity
    # Meaning decides the order, and keyword matches only fill the places left over. Sorting
    # by the combined score put the right passage first less often (57% instead of 74% in
    # evaluate_search), because common words such as "delivery" match many passages.
    ordered = sorted(
        scores.items(),
        key=lambda item: (-(entries[item[0]]["vector_similarity"] or 0), -item[1], item[0]),
    )
    return [
        (entries[chunk_id]["chunk"], score, entries[chunk_id]["vector_similarity"])
        for chunk_id, score in ordered
    ]


def hybrid_search(business, query: str, *, k: int | None = None) -> list[RetrievedChunk]:
    top_k = int(settings.RAG_TOP_K if k is None else k)
    query_embedding = embeddings.get_embedding_client().embed_query(query)
    vector_hits = vector_search(business, query_embedding, limit=VECTOR_CANDIDATES)
    keyword_hits = keyword_search(business, query, limit=KEYWORD_CANDIDATES)
    fused = _reciprocal_rank_fusion(
        [
            [(chunk, similarity) for chunk, similarity in vector_hits],
            [(chunk, None) for chunk in keyword_hits],
        ]
    )
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            text=chunk.text,
            document_title=chunk.source_title,
            page=chunk.page,
            vector_similarity=similarity,
            rrf_score=score,
            document_id=chunk.document_id,
            faq_id=chunk.faq_id,
        )
        for chunk, score, similarity in fused[:top_k]
    ]
