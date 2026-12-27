
import re
from typing import Any


PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[-.\s]?)?(?:\d[-.\s]?){10}(?!\w)"
)

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")


def mask_phone(value: str) -> str:
    """Mask phone numbers, retaining only the last four digits."""
    if not isinstance(value, str):
        return value

    def replace(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group())
        return "*" * max(0, len(digits) - 4) + digits[-4:]

    return PHONE_PATTERN.sub(replace, value)


def mask_email(value: str) -> str:
    """Mask the local part of an email address."""
    if not isinstance(value, str):
        return value

    def replace(match: re.Match) -> str:
        local, domain = match.group().split("@", 1)
        return (local[0] + "***@" + domain) if local else "***@" + domain

    return EMAIL_PATTERN.sub(replace, value)


def mask_sensitive_text(value: str) -> str:
    """Mask phone numbers, email addresses, and Aadhaar-like numbers."""
    if not isinstance(value, str):
        return value

    value = mask_phone(value)
    value = mask_email(value)
    value = AADHAAR_PATTERN.sub("****-****-****", value)
    return value


def mask_pii(data: Any) -> Any:
    """Recursively mask sensitive values in dictionaries and lists."""
    if isinstance(data, dict):
        masked = {}

        for key, value in data.items():
            normalized_key = str(key).lower()

            if normalized_key in {
                "phone",
                "phone_number",
                "mobile",
                "mobile_number",
                "customer_phone",
            } and isinstance(value, str):
                masked[key] = mask_phone(value)

            elif normalized_key in {
                "email",
                "email_address",
                "customer_email",
            } and isinstance(value, str):
                masked[key] = mask_email(value)

            elif normalized_key in {
                "address",
                "delivery_address",
                "customer_address",
                "line1",
            } and isinstance(value, str):
                masked[key] = "[ADDRESS REDACTED]"

            else:
                masked[key] = mask_pii(value)

        return masked

    if isinstance(data, list):
        return [mask_pii(item) for item in data]

    if isinstance(data, str):
        return mask_sensitive_text(data)

    return data
