import csv
import io

from apps.common import embeddings

from .chunking import chunk_language, count_tokens
from .models import Chunk, FAQEntry, KnowledgeSource

FAQ_SOURCE_NAME = "FAQs"


class InvalidFAQCSV(Exception):
    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def get_or_create_faq_source(business, *, created_by=None, name: str = FAQ_SOURCE_NAME):
    source = KnowledgeSource.objects.for_business(business).filter(kind="faq", name=name).first()
    if source is None:
        source = KnowledgeSource.objects.create(
            business=business, kind="faq", name=name, created_by=created_by
        )
    return source


def faq_chunk_text(faq: FAQEntry) -> str:
    questions = [
        value.strip() for value in [faq.question_en, faq.question_bn] if value and value.strip()
    ]
    answers = [value.strip() for value in [faq.answer_en, faq.answer_bn] if value and value.strip()]
    questions = list(dict.fromkeys(questions))
    answers = list(dict.fromkeys(answers))
    return "Q: " + "\n".join(questions) + "\nA: " + "\n".join(answers)


def sync_faq_chunk(faq: FAQEntry) -> Chunk:
    source = faq.source or get_or_create_faq_source(faq.business)
    if faq.source_id != source.id:
        faq.source = source
        faq.save(update_fields=["source", "updated_at"])
    text = faq_chunk_text(faq)
    title_question = (faq.question_en or faq.question_bn or "FAQ").strip()
    source_title = f"FAQ: {title_question}"
    language = chunk_language(text)
    embedding = embeddings.get_embedding_client().embed_texts([text])[0]
    chunk = Chunk.objects.for_business(faq.business).filter(faq=faq).first()
    if chunk is None:
        return Chunk.objects.create(
            business=faq.business,
            source=source,
            faq=faq,
            text=text,
            language=language,
            embedding=embedding,
            source_title=source_title,
            chunk_index=0,
            token_count=count_tokens(text),
            metadata={"faq_id": faq.id},
        )
    chunk.source = source
    chunk.text = text
    chunk.language = language
    chunk.embedding = embedding
    chunk.source_title = source_title
    chunk.token_count = count_tokens(text)
    chunk.save(
        update_fields=["source", "text", "language", "embedding", "source_title", "token_count"]
    )
    return chunk


def delete_faq_chunk(faq: FAQEntry):
    Chunk.objects.for_business(faq.business).filter(faq=faq).delete()


def parse_faq_csv(uploaded_file) -> list[dict]:
    raw = uploaded_file.read()
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidFAQCSV(["File must be UTF-8 encoded CSV"]) from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InvalidFAQCSV(["CSV is empty"])
    fieldnames = {(name or "").strip(): name for name in reader.fieldnames}
    required = ("question_en", "question_bn", "answer_en", "answer_bn")
    missing = [column for column in required if column not in fieldnames]
    if missing:
        raise InvalidFAQCSV([f"Missing columns: {', '.join(missing)}"])
    rows: list[dict] = []
    errors: list[str] = []
    for row_number, row in enumerate(reader, start=2):
        cleaned = {column: (row.get(fieldnames[column]) or "").strip() for column in required}
        if not any(cleaned.values()):
            continue
        if not (cleaned["question_en"] or cleaned["question_bn"]):
            errors.append(f"Row {row_number}: a question is required")
            continue
        if not (cleaned["answer_en"] or cleaned["answer_bn"]):
            errors.append(f"Row {row_number}: an answer is required")
            continue
        rows.append(cleaned)
    if errors:
        raise InvalidFAQCSV(errors)
    if not rows:
        raise InvalidFAQCSV(["No FAQ rows found"])
    return rows
