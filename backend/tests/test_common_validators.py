import re
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.common.utils import format_bdt, mask_email, mask_phone, normalize_bd_phone
from apps.common.validators import BD_PHONE_REGEX, DIVISIONS, validate_bd_phone


@pytest.mark.parametrize(
    "raw,ok",
    [
        ("01712345678", True),
        ("+8801712345678", True),
        ("8801312345678", True),
        ("0171234567", False),
        ("02712345678", False),
        ("+88017123456789", False),
        ("01712345678x", False),
    ],
)
def test_bd_phone_regex(raw, ok):
    assert (re.fullmatch(BD_PHONE_REGEX, raw) is not None) is ok


def test_validate_bd_phone_raises_validation_error():
    assert validate_bd_phone("01712345678") is None
    with pytest.raises(ValidationError):
        validate_bd_phone("12345")


def test_normalize_mask_and_currency():
    assert normalize_bd_phone("+8801712345678") == "01712345678"
    assert normalize_bd_phone("8801712345678") == "01712345678"
    assert normalize_bd_phone("01712345678") == "01712345678"
    assert mask_phone("+8801712345678") == "01*******78"
    assert mask_phone("01712345678") == "01*******78"
    assert mask_email("rahim@example.com") == "ra***@example.com"
    assert mask_email("ab@example.com") == "***@example.com"
    assert format_bdt(Decimal("1250.00")) == "৳1,250"
    assert format_bdt(Decimal("1250.50")) == "৳1,250.50"


def test_divisions_has_eight_bd_divisions():
    assert len(DIVISIONS) == 8
    assert "Dhaka" in DIVISIONS and "Chattogram" in DIVISIONS
