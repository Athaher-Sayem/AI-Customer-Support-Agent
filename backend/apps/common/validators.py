import re

from django.core.exceptions import ValidationError

BD_PHONE_REGEX = r"^(?:\+?88)?01[3-9]\d{8}$"

DIVISIONS = [
    "Dhaka",
    "Chattogram",
    "Rajshahi",
    "Khulna",
    "Barishal",
    "Sylhet",
    "Rangpur",
    "Mymensingh",
]


def validate_bd_phone(value):
    if not re.fullmatch(BD_PHONE_REGEX, str(value or "")):
        raise ValidationError("Enter a valid Bangladeshi phone number (e.g. 01712345678).")
