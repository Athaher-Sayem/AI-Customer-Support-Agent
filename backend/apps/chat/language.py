import re

BANGLA_RANGE = "\u0980-\u09ff"
BANGLA_RE = re.compile(f"[{BANGLA_RANGE}]")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")


def contains_bangla(text: str) -> bool:
    return bool(BANGLA_RE.search(text or ""))


def detect_script_language(text: str) -> str:
    bangla = len(BANGLA_RE.findall(text or ""))
    latin = len(LATIN_LETTER_RE.findall(text or ""))
    total = bangla + latin
    if total == 0:
        return "en"
    return "bn" if (bangla / total) >= 0.3 else "en"
