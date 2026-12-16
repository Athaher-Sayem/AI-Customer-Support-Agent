import re
from decimal import ROUND_HALF_UP, Decimal


def normalize_bd_phone(value: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", value or "")
    if cleaned.startswith("+88"):
        cleaned = cleaned[3:]
    elif cleaned.startswith("88") and len(cleaned) == 13:
        cleaned = cleaned[2:]
    return cleaned


def mask_phone(value: str) -> str:
    digits = normalize_bd_phone(value)
    if len(digits) == 11:
        return f"{digits[:2]}{'*' * 7}{digits[-2:]}"
    if len(digits) >= 4:
        return f"{'*' * (len(digits) - 2)}{digits[-2:]}"
    return "***"


def mask_email(value: str) -> str:
    local, sep, domain = (value or "").partition("@")
    if not sep or not domain:
        return "***"
    if len(local) <= 2:
        return f"***@{domain}"
    return f"{local[:2]}***@{domain}"


def format_bdt(value) -> str:
    amount = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount == amount.to_integral_value():
        rendered = f"{int(amount):,}"
    else:
        rendered = f"{amount:,.2f}"
    return f"৳{rendered}"
