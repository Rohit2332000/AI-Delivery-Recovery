
from app.core.pii_masking import (
    mask_email,
    mask_phone,
    mask_pii,
    mask_sensitive_text,
)


def test_phone_number_is_masked():
    result = mask_phone("9876543210")

    assert result == "******3210"


def test_phone_number_with_country_code_is_masked():
    result = mask_phone("+91 9876543210")

    assert result == "********3210"


def test_email_is_masked():
    result = mask_email("rohit@example.com")

    assert result == "r***@example.com"


def test_sensitive_text_masks_phone_and_email():
    result = mask_sensitive_text(
        "Contact 9876543210 or rohit@example.com"
    )

    assert "9876543210" not in result
    assert "rohit@example.com" not in result
    assert "******3210" in result
    assert "r***@example.com" in result


def test_address_is_redacted():
    result = mask_pii({
        "address": "House 12, Sector 18, Noida"
    })

    assert result["address"] == "[ADDRESS REDACTED]"


def test_nested_customer_data_is_masked():
    data = {
        "customer": {
            "phone": "9876543210",
            "email": "rohit@example.com",
            "address": "House 12, Noida",
        }
    }

    result = mask_pii(data)

    assert result["customer"]["phone"] == "******3210"
    assert result["customer"]["email"] == "r***@example.com"
    assert result["customer"]["address"] == "[ADDRESS REDACTED]"


def test_pii_in_list_is_masked():
    data = [
        {"phone": "9876543210"},
        {"email": "rohit@example.com"},
    ]

    result = mask_pii(data)

    assert result[0]["phone"] == "******3210"
    assert result[1]["email"] == "r***@example.com"


def test_non_string_values_are_preserved():
    assert mask_phone(1234567890) == 1234567890
    assert mask_email(None) is None
    assert mask_pii(123) == 123


def test_normal_text_is_preserved():
    text = "Your delivery is scheduled for tomorrow."

    assert mask_sensitive_text(text) == text
