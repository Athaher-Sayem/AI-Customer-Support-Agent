import io
import os

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.knowledge.chunking import chunk_language, chunk_pages
from apps.knowledge.extractors import EmptyDocument, ExtractedPage, extract_pages
from apps.knowledge.models import Chunk, Document, FAQEntry, KnowledgeSource
from apps.knowledge.tasks import process_document_task
from tests.conftest import make_business_client, make_user

pytestmark = pytest.mark.django_db

FAQ_CSV = (
    "question_en,question_bn,answer_en,answer_bn\n"
    "What is the return policy?,রিটার্ন পলিসি কী?,"
    "You can return within 7 days.,৭ দিনের মধ্যে ফেরত দেওয়া যায়।\n"
    "Do you deliver?,ডেলিভারি দেন কি?,"
    "Yes we deliver nationwide.,হ্যাঁ সারা দেশে ডেলিভারি দিই।\n"
)


def build_pdf(pages):
    objects = {}
    kids = []
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    def escape(text):
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    for i, text in enumerate(pages):
        page_id = 4 + i * 2
        content_id = page_id + 1
        kids.append(f"{page_id} 0 R")
        stream = f"BT /F1 12 Tf 72 720 Td ({escape(text)}) Tj ET".encode("latin-1")
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects[content_id] = (
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
    objects[2] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode("ascii")
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    max_id = max(objects)
    for obj_id in range(1, max_id + 1):
        offsets[obj_id] = len(out)
        out += f"{obj_id} 0 obj\n".encode() + objects[obj_id] + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {max_id + 1}\n".encode() + b"0000000000 65535 f \n"
    for obj_id in range(1, max_id + 1):
        out += f"{offsets[obj_id]:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    ).encode()
    return bytes(out)


def build_docx(paragraphs):
    from docx import Document as DocxDocument

    document = DocxDocument()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def save_document(business, source, filename, data, file_type, title=None):
    document = Document(
        business=business, source=source, title=title or filename, file_type=file_type
    )
    document.file.save(filename, ContentFile(data), save=True)
    return document


@pytest.fixture
def source(business):
    return KnowledgeSource.objects.create(business=business, kind="upload", name="Uploads")


def test_extract_pdf_returns_two_pages_with_text(business, source):
    pdf = build_pdf(
        [
            "Return policy allows returns within seven days.",
            "Delivery usually takes three days inside Dhaka.",
        ]
    )
    document = save_document(business, source, "sample.pdf", pdf, "pdf")
    pages = extract_pages(document)
    assert len(pages) == 2
    assert [p.page for p in pages] == [1, 2]
    assert "seven days" in pages[0].text
    assert "three days" in pages[1].text


def test_extract_docx_txt_and_md(business, source):
    docx_doc = save_document(
        business,
        source,
        "sample.docx",
        build_docx(["Our shop is open from 9am to 9pm.", "We accept bKash and cash."]),
        "docx",
    )
    docx_pages = extract_pages(docx_doc)
    assert len(docx_pages) == 1
    assert "9am to 9pm" in docx_pages[0].text and "bKash" in docx_pages[0].text
    assert docx_pages[0].page is None

    txt_doc = save_document(
        business, source, "note.txt", "আমরা সকাল ৯টা থেকে রাত ৯টা খোলা থাকি।".encode("utf-8"), "txt"
    )
    assert "সকাল ৯টা" in extract_pages(txt_doc)[0].text

    md_doc = save_document(
        business, source, "faq.md", b"# Delivery\n\nDelivery takes 3 days.", "md"
    )
    md_pages = extract_pages(md_doc)
    assert "Delivery takes 3 days." in md_pages[0].text

    empty_doc = save_document(business, source, "empty.txt", b"   \n\n", "txt")
    with pytest.raises(EmptyDocument):
        extract_pages(empty_doc)


def test_chunk_bangla_splits_on_dari_and_keeps_sentences_whole():
    sentences = [
        "আমি স্কুলে যাব।",
        "তুমি বাজারে যাবে।",
        "সে বই পড়বে।",
        "আমরা একসাথে খেলব।",
        "তারা গান গাইবে।",
        "আপনি কোথায় যাবেন?",
    ]
    text = " ".join(sentences)
    chunks = chunk_pages([ExtractedPage(text=text, page=None)], max_tokens=25, overlap_tokens=5)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.text.rstrip().endswith(("।", "?"))
        assert chunk.token_count <= 25
    joined = " ".join(c.text for c in chunks)
    for sentence in sentences:
        assert sentence in joined
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.language == "bn" for c in chunks)


def test_chunk_overlap_preserves_trailing_sentences_and_token_bounds():
    sentences = [
        "Order delivery usually takes three days.",
        "Returns are accepted within seven days.",
        "Cash on delivery is available everywhere.",
        "Customer support replies within minutes.",
    ]
    text = " ".join(sentences)
    chunks = chunk_pages([ExtractedPage(text=text, page=None)], max_tokens=20, overlap_tokens=10)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.token_count <= 20

    def sentences_of(chunk):
        return {part.strip(" .") for part in chunk.text.split(".") if part.strip(" .")}

    overlap_found = any(
        sentences_of(chunks[i]) & sentences_of(chunks[i + 1]) for i in range(len(chunks) - 1)
    )
    assert overlap_found


def test_chunk_language_labels():
    assert chunk_language("আমার অর্ডার কোথায়?") == "bn"
    assert chunk_language("Where is my order?") == "en"
    assert chunk_language("Return policy within 7 days. রিটার্ন।") == "mixed"


def test_upload_txt_runs_task_creates_chunks_and_ready(
    owner_client, business, fake_embeddings, django_capture_on_commit_callbacks
):
    upload = SimpleUploadedFile(
        "policy.txt",
        "Return policy allows returns within 7 days. Delivery takes 3 days.".encode("utf-8"),
        content_type="text/plain",
    )
    with django_capture_on_commit_callbacks(execute=True):
        response = owner_client.post(
            "/api/v1/dashboard/documents/",
            {"file": upload, "title": "Return Policy"},
            format="multipart",
        )
    assert response.status_code == 201, response.content
    document_id = response.json()["id"]
    document = Document.objects.get(pk=document_id)
    assert document.status == "ready"
    assert document.progress_stage == "ready"
    assert document.page_count == 1
    assert document.business_id == business.id
    chunks = list(document.chunks.all())
    assert len(chunks) >= 1
    assert all(len(c.embedding) == 1024 for c in chunks)
    assert chunks[0].source_title == "Return Policy"
    assert chunks[0].source.kind == "upload"
    detail = owner_client.get(f"/api/v1/dashboard/documents/{document_id}/")
    assert detail.status_code == 200
    assert detail.json()["status"] == "ready"


def test_upload_failure_sets_failed_with_message(
    owner_client, business, fake_embeddings, django_capture_on_commit_callbacks, monkeypatch
):
    def boom(document):
        raise RuntimeError("Cannot read file contents")

    monkeypatch.setattr("apps.knowledge.tasks.extract_pages", boom)
    upload = SimpleUploadedFile("broken.txt", b"something", content_type="text/plain")
    with django_capture_on_commit_callbacks(execute=True):
        response = owner_client.post(
            "/api/v1/dashboard/documents/", {"file": upload}, format="multipart"
        )
    assert response.status_code == 201
    document = Document.objects.get(pk=response.json()["id"])
    assert document.status == "failed"
    assert document.progress_stage == "failed"
    assert "Cannot read file contents" in document.error_message


def test_upload_bad_extension_and_oversize_400(owner_client, settings):
    bad = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
    r = owner_client.post("/api/v1/dashboard/documents/", {"file": bad}, format="multipart")
    assert r.status_code == 400
    settings.KNOWLEDGE_MAX_UPLOAD_MB = 0
    big = SimpleUploadedFile("big.txt", b"hello world", content_type="text/plain")
    r2 = owner_client.post("/api/v1/dashboard/documents/", {"file": big}, format="multipart")
    assert r2.status_code == 400


def test_csv_upload_creates_faqs_with_chunks(owner_client, business, fake_embeddings):
    upload = SimpleUploadedFile("faqs.csv", FAQ_CSV.encode("utf-8"), content_type="text/csv")
    r = owner_client.post("/api/v1/dashboard/documents/", {"file": upload}, format="multipart")
    assert r.status_code == 201, r.content
    body = r.json()
    assert len(body["faqs"]) == 2
    faqs = FAQEntry.objects.filter(business=business)
    assert faqs.count() == 2
    for faq in faqs:
        chunk = faq.chunks.get()
        assert chunk.business_id == business.id
        assert chunk.faq_id == faq.id and chunk.document_id is None
        assert chunk.source.kind == "faq"
        assert "Q:" in chunk.text and "A:" in chunk.text
        assert len(chunk.embedding) == 1024
    assert Document.objects.count() == 0


def test_csv_invalid_row_400_no_partial_rows(owner_client, business, fake_embeddings):
    bad_csv = (
        "question_en,question_bn,answer_en,answer_bn\n"
        "Valid question?,বৈধ প্রশ্ন?,Valid answer.,বৈধ উত্তর।\n"
        "Missing answer?,উত্তর নেই,,\n"
    ).encode("utf-8")
    upload = SimpleUploadedFile("faqs.csv", bad_csv, content_type="text/csv")
    r = owner_client.post("/api/v1/dashboard/documents/", {"file": upload}, format="multipart")
    assert r.status_code == 400
    assert "Row 3" in r.json()["detail"]
    assert FAQEntry.objects.count() == 0
    assert KnowledgeSource.objects.filter(kind="faq").count() == 0


def test_faq_crud_resyncs_chunk_and_delete_removes_it(owner_client, business, fake_embeddings):
    create = owner_client.post(
        "/api/v1/dashboard/faqs/",
        {"question_en": "Do you deliver?", "answer_en": "Yes, delivery takes 3 days."},
        format="json",
    )
    assert create.status_code == 201, create.content
    faq_id = create.json()["id"]
    faq = FAQEntry.objects.get(pk=faq_id)
    assert faq.business_id == business.id
    assert faq.source.kind == "faq"
    chunk = faq.chunks.get()
    original_chunk_id = chunk.id
    assert "delivery takes 3 days" in chunk.text

    update = owner_client.patch(
        f"/api/v1/dashboard/faqs/{faq_id}/",
        {"answer_en": "Updated answer: delivery takes 2 days."},
        format="json",
    )
    assert update.status_code == 200
    chunk.refresh_from_db()
    assert chunk.id == original_chunk_id
    assert "Updated answer" in chunk.text
    assert Chunk.objects.filter(faq_id=faq_id).count() == 1

    bad = owner_client.post(
        "/api/v1/dashboard/faqs/", {"question_en": "Only a question?"}, format="json"
    )
    assert bad.status_code == 400

    delete = owner_client.delete(f"/api/v1/dashboard/faqs/{faq_id}/")
    assert delete.status_code == 204
    assert not FAQEntry.objects.filter(pk=faq_id).exists()
    assert Chunk.objects.filter(faq_id=faq_id).count() == 0


def test_documents_and_faqs_are_business_scoped(
    owner_client,
    other_business,
    business,
    source,
    fake_embeddings,
    django_capture_on_commit_callbacks,
):
    upload = SimpleUploadedFile("a.txt", b"Hello policy text.", content_type="text/plain")
    with django_capture_on_commit_callbacks(execute=True):
        doc = owner_client.post(
            "/api/v1/dashboard/documents/", {"file": upload}, format="multipart"
        ).json()
    faq = owner_client.post(
        "/api/v1/dashboard/faqs/",
        {"question_en": "Q?", "answer_en": "A."},
        format="json",
    ).json()
    other_user = make_user("other@example.com", "Other")
    from apps.tenants.models import BusinessMember

    BusinessMember.objects.create(business=other_business, user=other_user, role="owner")
    other_client = make_business_client(other_user, other_business)
    assert other_client.get(f"/api/v1/dashboard/documents/{doc['id']}/").status_code == 404
    assert other_client.delete(f"/api/v1/dashboard/documents/{doc['id']}/").status_code == 404
    assert (
        other_client.patch(
            f"/api/v1/dashboard/faqs/{faq['id']}/", {"answer_en": "Hacked"}, format="json"
        ).status_code
        == 404
    )
    assert other_client.delete(f"/api/v1/dashboard/faqs/{faq['id']}/").status_code == 404
    assert other_client.get("/api/v1/dashboard/documents/").json()["results"] == []


def test_agent_cannot_mutate_knowledge_403(agent_client):
    assert agent_client.get("/api/v1/dashboard/documents/").status_code == 200
    upload = SimpleUploadedFile("a.txt", b"Hello", content_type="text/plain")
    assert (
        agent_client.post(
            "/api/v1/dashboard/documents/", {"file": upload}, format="multipart"
        ).status_code
        == 403
    )
    assert (
        agent_client.post(
            "/api/v1/dashboard/faqs/", {"question_en": "Q?", "answer_en": "A."}, format="json"
        ).status_code
        == 403
    )


def test_document_delete_removes_file_and_chunks(
    owner_client, business, source, fake_embeddings, django_capture_on_commit_callbacks
):
    upload = SimpleUploadedFile("del.txt", b"Some policy text here.", content_type="text/plain")
    with django_capture_on_commit_callbacks(execute=True):
        r = owner_client.post("/api/v1/dashboard/documents/", {"file": upload}, format="multipart")
    document = Document.objects.get(pk=r.json()["id"])
    file_path = document.file.path
    assert os.path.exists(file_path)
    assert document.chunks.count() >= 1
    delete = owner_client.delete(f"/api/v1/dashboard/documents/{document.id}/")
    assert delete.status_code == 204
    assert not Document.objects.filter(pk=document.id).exists()
    assert Chunk.objects.filter(document_id=document.id).count() == 0
    assert not os.path.exists(file_path)


def test_process_document_task_returns_missing_for_unknown_id():
    assert process_document_task(999999) == "missing"
