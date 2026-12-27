
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.workflows.reattempt import ReattemptWorkflow
from app.services.shipment_service import ShipmentService
from app.services.idempotency_service import IdempotencyService


def get_valid_delivery_date():
    """Find a date within the next three days that is not Sunday."""
    for offset in range(4):
        candidate = date.today() + timedelta(days=offset)
        if candidate.weekday() != 6:
            return candidate.isoformat()

    raise AssertionError("No eligible delivery date found.")


def make_conversation():
    shipment = SimpleNamespace(
        id="shipment-123",
        tms_awb="TEST123",
    )

    ndr = SimpleNamespace(
        id="ndr-123",
        status="open",
    )

    return SimpleNamespace(
        id="conversation-123",
        ai_paused=False,
        status="active",
        shipment=shipment,
        ndr=ndr,
    )


def make_action(status="pending"):
    return SimpleNamespace(
        id="action-123",
        status=status,
        idempotency_key="test-idempotency-key",
    )


@pytest.fixture
def mock_tms():
    return SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "awb": "TEST123",
                "status": "NDR",
                "opted_out": False,
                "next_attempt": None,
            }
        ),
        create_reattempt=AsyncMock(
            return_value={"status": "success"}
        ),
        reconcile_reattempt=AsyncMock(
            return_value={
                "status": "unknown",
                "confirmed": False,
            }
        ),
    )


@pytest.fixture
def workflow_mocks(monkeypatch):
    monkeypatch.setattr(
        ShipmentService,
        "get_conversation",
        AsyncMock(return_value=make_conversation()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "get_or_create_action",
        AsyncMock(return_value=make_action()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "claim_action",
        AsyncMock(return_value=True),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "update_action",
        AsyncMock(),
    )


@pytest.mark.asyncio
async def test_successful_reattempt_booking(
    mock_tms, workflow_mocks
):
    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=get_valid_delivery_date(),
        requested_slot="evening",
    )

    assert result["success"] is True
    assert result["status"] == "booked"
    assert result["awb"] == "TEST123"

    mock_tms.get_shipment.assert_awaited_once()
    mock_tms.create_reattempt.assert_awaited_once()

    IdempotencyService.update_action.assert_awaited_once()


@pytest.mark.asyncio
async def test_already_booked_action_does_not_submit_again(
    mock_tms, monkeypatch
):
    action = make_action(status="booked")

    monkeypatch.setattr(
        ShipmentService,
        "get_conversation",
        AsyncMock(return_value=make_conversation()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "get_or_create_action",
        AsyncMock(return_value=action),
    )

    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=get_valid_delivery_date(),
        requested_slot="evening",
    )

    assert result["success"] is True
    assert result["status"] == "booked"

    mock_tms.create_reattempt.assert_not_awaited()
    mock_tms.get_shipment.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_outcome_is_reconciled_without_new_booking(
    mock_tms, monkeypatch
):
    action = make_action(status="unknown")

    monkeypatch.setattr(
        ShipmentService,
        "get_conversation",
        AsyncMock(return_value=make_conversation()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "get_or_create_action",
        AsyncMock(return_value=action),
    )

    workflow = ReattemptWorkflow(tms_client=mock_tms)

    requested_date = get_valid_delivery_date()

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=requested_date,
        requested_slot="evening",
    )

    assert result["success"] is False
    assert result["status"] == "unknown"

    mock_tms.reconcile_reattempt.assert_awaited_once()
    mock_tms.create_reattempt.assert_not_awaited()


@pytest.mark.asyncio
async def test_existing_tms_reattempt_is_not_booked_again(
    mock_tms, workflow_mocks
):
    mock_tms.get_shipment.return_value = {
        "awb": "TEST123",
        "status": "NDR",
        "opted_out": False,
        "next_attempt": {
            "date": get_valid_delivery_date(),
            "slot": "morning",
        },
    }

    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=get_valid_delivery_date(),
        requested_slot="evening",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"

    mock_tms.create_reattempt.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_atomic_claim_does_not_submit_booking(
    mock_tms, monkeypatch
):
    monkeypatch.setattr(
        ShipmentService,
        "get_conversation",
        AsyncMock(return_value=make_conversation()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "get_or_create_action",
        AsyncMock(return_value=make_action()),
    )

    monkeypatch.setattr(
        IdempotencyService,
        "claim_action",
        AsyncMock(return_value=False),
    )

    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=get_valid_delivery_date(),
        requested_slot="evening",
    )

    assert result["success"] is False
    assert result["status"] == "processing"

    mock_tms.create_reattempt.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_slot_is_rejected(mock_tms):
    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date=get_valid_delivery_date(),
        requested_slot="midnight",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"

    mock_tms.get_shipment.assert_not_awaited()
    mock_tms.create_reattempt.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_date_is_rejected(mock_tms):
    workflow = ReattemptWorkflow(tms_client=mock_tms)

    result = await workflow.execute(
        session=None,
        conversation_id="conversation-123",
        requested_date="2020-01-01",
        requested_slot="evening",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"

    mock_tms.get_shipment.assert_not_awaited()
    mock_tms.create_reattempt.assert_not_awaited()
