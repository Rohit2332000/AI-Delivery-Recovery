
from datetime import date, timedelta

from app.agents.nodes.validate_request import (
    validate_reattempt_date,
    validate_address,
)


def test_valid_delivery_date():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    result = validate_reattempt_date(tomorrow)

    assert result is None


def test_delivery_date_beyond_three_days():
    invalid_date = (date.today() + timedelta(days=4)).isoformat()

    result = validate_reattempt_date(invalid_date)

    assert result == "Delivery can only be scheduled within the next 3 days."


def test_sunday_is_rejected():
    days_until_sunday = (6 - date.today().weekday()) % 7

    if days_until_sunday == 0:
        days_until_sunday = 7

    sunday = (date.today() + timedelta(days=days_until_sunday)).isoformat()

    result = validate_reattempt_date(sunday)

    assert result == "Delivery cannot be scheduled on Sunday."


def test_invalid_date_format():
    result = validate_reattempt_date("25-12-2026")

    assert result == "Invalid date format. Use YYYY-MM-DD."


def test_valid_address():
    address = {
        "line1": "House 12, Sector 62",
        "landmark": "Near Metro Station",
        "city": "Noida",
        "pincode": "201309",
    }

    result = validate_address(address)

    assert result == []


def test_address_missing_landmark():
    address = {
        "line1": "House 12, Sector 62",
        "landmark": "",
        "city": "Noida",
        "pincode": "201309",
    }

    result = validate_address(address)

    assert "A nearby landmark is required." in result


def test_invalid_pincode():
    address = {
        "line1": "House 12, Sector 62",
        "landmark": "Near Metro Station",
        "city": "Noida",
        "pincode": "12345",
    }

    result = validate_address(address)

    assert "A valid 6-digit Indian pincode is required." in result
