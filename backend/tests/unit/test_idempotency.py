
import pytest
from uuid import uuid4

from app.services.idempotency_service import IdempotencyService


def test_same_payload_generates_same_key():
    shipment_id = uuid4()
    ndr_id = uuid4()

    payload = {
        "date": "2026-12-25",
        "slot": "evening",
    }

    first_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        payload,
    )

    second_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        payload,
    )

    assert first_key == second_key


def test_different_payload_generates_different_key():
    shipment_id = uuid4()
    ndr_id = uuid4()

    first_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        {"date": "2026-12-25", "slot": "morning"},
    )

    second_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        {"date": "2026-12-25", "slot": "evening"},
    )

    assert first_key != second_key


def test_payload_key_is_independent_of_dictionary_order():
    shipment_id = uuid4()
    ndr_id = uuid4()

    first_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        {"date": "2026-12-25", "slot": "evening"},
    )

    second_key = IdempotencyService.generate_key(
        shipment_id,
        ndr_id,
        "reattempt",
        {"slot": "evening", "date": "2026-12-25"},
    )

    assert first_key == second_key
