import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractedPage:
    text: str
    page: int | None = None


class UnsupportedFileType(Exception):
    pass


class EmptyDocument(Exception):
    pass


def _clean(text: str) -> str:
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
    return "\n".join(lines).strip()


def _extract_pdf(path: Path) -> list[ExtractedPage]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return [
        ExtractedPage(text=_clean(page.extract_text() or ""), page=index)
        for index, page in enumerate(reader.pages, start=1)
    ]


def _extract_docx(path: Path) -> list[ExtractedPage]:
    from docx import Document as DocxDocument

    document = DocxDocument(str(path))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return [ExtractedPage(text=_clean("\n".join(parts)), page=None)]


def _extract_text(path: Path) -> list[ExtractedPage]:
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
    return [ExtractedPage(text=_clean(text), page=None)]


def extract_path(path: str | Path, file_type: str) -> list[ExtractedPage]:
    if file_type == "pdf":
        pages = _extract_pdf(Path(path))
    elif file_type == "docx":
        pages = _extract_docx(Path(path))
    elif file_type in ("txt", "md"):
        pages = _extract_text(Path(path))
    else:
        raise UnsupportedFileType(f"Unsupported file type: {file_type}")
    pages = [ExtractedPage(text=_clean(page.text), page=page.page) for page in pages]
    pages = [page for page in pages if page.text]
    if not pages:
        raise EmptyDocument("No readable text found in the document.")
    return pages


def extract_pages(document) -> list[ExtractedPage]:
    return extract_path(document.file.path, document.file_type)
