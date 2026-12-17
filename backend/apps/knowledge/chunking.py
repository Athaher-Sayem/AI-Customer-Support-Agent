import re
from dataclasses import dataclass
from functools import lru_cache

import tiktoken

SENTENCE_SPLIT = re.compile(r"(?<=[।.!?])\s+|\n{2,}")
BANGLA_LETTER = re.compile(r"[\u0980-\u09FF]")
LATIN_LETTER = re.compile(r"[A-Za-z]")


@dataclass(frozen=True)
class ChunkDraft:
    text: str
    page: int | None
    chunk_index: int
    token_count: int
    language: str


@lru_cache(maxsize=1)
def _encoding():
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(_encoding().encode(text))


def chunk_language(text: str) -> str:
    bangla = len(BANGLA_LETTER.findall(text))
    latin = len(LATIN_LETTER.findall(text))
    total = bangla + latin
    if total == 0:
        return "en"
    ratio = bangla / total
    if ratio >= 0.6:
        return "bn"
    if ratio <= 0.05:
        return "en"
    return "mixed"


def _split_sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_SPLIT.split(text or "") if part and part.strip()]
    return [re.sub(r"\s+", " ", part) for part in parts]


def _hard_split(sentence: str, max_tokens: int) -> list[str]:
    words = sentence.split()
    if not words:
        return []
    pieces: list[str] = []
    current: list[str] = []
    for word in words:
        if current and count_tokens(" ".join([*current, word])) > max_tokens:
            pieces.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_pages(pages, *, max_tokens: int = 500, overlap_tokens: int = 80) -> list[ChunkDraft]:
    drafts: list[ChunkDraft] = []
    index = 0
    for page in pages:
        sentences: list[str] = []
        for sentence in _split_sentences(page.text):
            if count_tokens(sentence) > max_tokens:
                sentences.extend(_hard_split(sentence, max_tokens))
            else:
                sentences.append(sentence)
        if not sentences:
            continue

        current: list[str] = []
        for sentence in sentences:
            candidate = " ".join([*current, sentence])
            if current and count_tokens(candidate) > max_tokens:
                text = " ".join(current).strip()
                drafts.append(
                    ChunkDraft(
                        text=text,
                        page=page.page,
                        chunk_index=index,
                        token_count=count_tokens(text),
                        language=chunk_language(text),
                    )
                )
                index += 1

                overlap: list[str] = []
                for previous in reversed(current):
                    trial = [previous, *overlap]
                    if (
                        count_tokens(" ".join(trial)) <= overlap_tokens
                        and count_tokens(" ".join([*trial, sentence])) <= max_tokens
                    ):
                        overlap = trial
                    else:
                        break
                current = overlap
                if count_tokens(" ".join([*current, sentence])) > max_tokens:
                    current = []
            current.append(sentence)

        if current:
            text = " ".join(current).strip()
            if text:
                drafts.append(
                    ChunkDraft(
                        text=text,
                        page=page.page,
                        chunk_index=index,
                        token_count=count_tokens(text),
                        language=chunk_language(text),
                    )
                )
                index += 1
    return drafts
