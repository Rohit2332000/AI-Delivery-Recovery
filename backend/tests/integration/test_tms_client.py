
import httpx
import pytest

from app.integrations.tms_client import TMSClient


@pytest.fixture
def tms_client():
    return TMSClient()


@pytest.mark.asyncio
async def test_get_shipment_success(tms_client, monkeypatch):
    expected = {
        "awb": "TEST123",
        "status": "NDR",
        "payment_mode": "COD",
        "next_attempt": None,
    }

    async def mock_request(method, endpoint, **kwargs):
        return expected

    monkeypatch.setattr(tms_client, "_request", mock_request)

    result = await tms_client.get_shipment("TEST123")

    assert result == expected


@pytest.mark.asyncio
async def test_get_ndrs_returns_paginated_data(tms_client, monkeypatch):
    expected = {
        "data": [{"awb": "TEST123"}],
        "page": 1,
        "per_page": 50,
        "total": 1,
        "next_page": None,
    }

    async def mock_request(method, endpoint, **kwargs):
        return expected

    monkeypatch.setattr(tms_client, "_request", mock_request)

    result = await tms_client.get_ndrs(page=1, per_page=50)

    assert result == expected
    assert result["data"][0]["awb"] == "TEST123"


@pytest.mark.asyncio
async def test_check_pincode_success(tms_client, monkeypatch):
    expected = {
        "pincode": "201301",
        "serviceable": True,
    }

    async def mock_request(method, endpoint, **kwargs):
        return expected

    monkeypatch.setattr(tms_client, "_request", mock_request)

    result = await tms_client.check_pincode("201301")

    assert result == expected
    assert result["serviceable"] is True


@pytest.mark.asyncio
async def test_create_reattempt_sends_idempotency_key(
    tms_client, monkeypatch
):
    captured = {}

    async def mock_request(method, endpoint, **kwargs):
        captured["method"] = method
        captured["endpoint"] = endpoint
        captured.update(kwargs)
        return {"status": "success"}

    monkeypatch.setattr(tms_client, "_request", mock_request)

    result = await tms_client.create_reattempt(
        awb="TEST123",
        date="2026-12-25",
        slot="evening",
        note="Customer requested reattempt",
        idempotency_key="test-idempotency-key",
    )

    assert result == {"status": "success"}
    assert captured["method"] == "POST"
    assert captured["endpoint"] == "/v1/shipments/TEST123/reattempt"
    assert captured["idempotency_key"] == "test-idempotency-key"
    assert captured["json"]["date"] == "2026-12-25"
    assert captured["json"]["slot"] == "evening"


@pytest.mark.asyncio
async def test_get_shipment_handles_api_error(tms_client, monkeypatch):
    from app.core.exceptions import TMSAPIError

    async def mock_request(method, endpoint, **kwargs):
        raise TMSAPIError("TMS request failed")

    monkeypatch.setattr(tms_client, "_request", mock_request)

    with pytest.raises(TMSAPIError):
        await tms_client.get_shipment("TEST123")


@pytest.mark.asyncio
async def test_invalid_reattempt_slot_is_rejected(tms_client):
    with pytest.raises(ValueError):
        await tms_client.create_reattempt(
            awb="TEST123",
            date="2026-12-25",
            slot="midnight",
            note="Invalid slot",
            idempotency_key="test-key",
        )
