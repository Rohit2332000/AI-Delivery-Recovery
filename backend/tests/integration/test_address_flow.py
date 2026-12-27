
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.workflows.address_correction import AddressCorrectionWorkflow
from app.services.idempotency_service import IdempotencyService
from app.services.shipment_service import ShipmentService


VALID_ADDRESS = {
    "line1": "House 24, Sector 15",
    "landmark": "Near City Park",
    "city": "Noida",
    "pincode": "110001",
}


def make_conversation(
    status="active",
    ai_paused=False,
):
    shipment = SimpleNamespace(
        id="shipment-123",
        tms_awb="AWB123456",
        address_line1="Old address",
        landmark="Old landmark",
        city="Delhi",
        pincode="110002",
    )

    ndr = SimpleNamespace(
        id="ndr-123",
        status="open",
    )

    return SimpleNamespace(
        id="conversation-123",
        status=status,
        ai_paused=ai_paused,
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
    tms = AsyncMock()

    tms.get_shipment.return_value = {
        "status": "NDR",
        "opted_out": False,
    }

    tms.check_pincode.return_value = {
        "pincode": "110001",
        "valid": True,
        "serviceable": True,
    }

    tms.update_address.return_value = {
        "success": True,
        "message": "Address updated",
    }

    return tms


@pytest.fixture
def workflow_mocks():
    conversation = make_conversation()
    action = make_action()

    with (
        patch.object(
            ShipmentService,
            "get_conversation",
            new_callable=AsyncMock,
            return_value=conversation,
        ) as get_conversation,
        patch.object(
            IdempotencyService,
            "get_or_create_action",
            new_callable=AsyncMock,
            return_value=action,
        ) as get_action,
        patch.object(
            IdempotencyService,
            "claim_action",
            new_callable=AsyncMock,
            return_value=True,
        ) as claim_action,
        patch.object(
            IdempotencyService,
            "update_action",
            new_callable=AsyncMock,
        ) as update_action,
    ):
        yield {
            "conversation": conversation,
            "action": action,
            "get_conversation": get_conversation,
            "get_action": get_action,
            "claim_action": claim_action,
            "update_action": update_action,
        }


@pytest.mark.asyncio
async def test_successful_address_correction(
    mock_tms,
    workflow_mocks,
):
    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        session=AsyncMock(),
        conversation_id="conversation-123",
        new_address=VALID_ADDRESS,
    )

    assert result["success"] is True
    assert result["status"] == "booked"

    mock_tms.get_shipment.assert_awaited_once_with("AWB123456")

    mock_tms.check_pincode.assert_awaited_once_with("110001")

    mock_tms.update_address.assert_awaited_once_with(
        awb="AWB123456",
        line1="House 24, Sector 15",
        landmark="Near City Park",
        city="Noida",
        pincode="110001",
        idempotency_key="test-idempotency-key",
    )

    assert (
        workflow_mocks["conversation"].shipment.address_line1
        == "House 24, Sector 15"
    )

    assert (
        workflow_mocks["conversation"].shipment.pincode
        == "110001"
    )

    workflow_mocks["claim_action"].assert_awaited_once()


@pytest.mark.asyncio
async def test_invalid_address_is_rejected(
    mock_tms,
    workflow_mocks,
):
    workflow = AddressCorrectionWorkflow(mock_tms)

    invalid_address = {
        "line1": "",
        "landmark": "",
        "city": "Noida",
        "pincode": "123",
    }

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        invalid_address,
    )

    assert result["status"] == "rejected"
    assert result["success"] is False

    mock_tms.get_shipment.assert_not_awaited()
    mock_tms.check_pincode.assert_not_awaited()
    mock_tms.update_address.assert_not_awaited()


@pytest.mark.asyncio
async def test_non_serviceable_pincode_is_rejected(
    mock_tms,
    workflow_mocks,
):
    mock_tms.check_pincode.return_value = {
        "pincode": "110001",
        "valid": True,
        "serviceable": False,
    }

    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        VALID_ADDRESS,
    )

    assert result["success"] is False
    assert result["status"] == "rejected"

    mock_tms.update_address.assert_not_awaited()


@pytest.mark.asyncio
async def test_already_booked_action_is_not_submitted_again(
    mock_tms,
    workflow_mocks,
):
    workflow_mocks["action"].status = "booked"

    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        VALID_ADDRESS,
    )

    assert result["success"] is True
    assert result["status"] == "booked"

    mock_tms.update_address.assert_not_awaited()
    workflow_mocks["claim_action"].assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_action_is_not_submitted_again(
    mock_tms,
    workflow_mocks,
):
    workflow_mocks["action"].status = "unknown"

    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        VALID_ADDRESS,
    )

    assert result["success"] is False
    assert result["status"] == "unknown"

    mock_tms.update_address.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_atomic_claim_does_not_submit_update(
    mock_tms,
    workflow_mocks,
):
    workflow_mocks["claim_action"].return_value = False

    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        VALID_ADDRESS,
    )

    assert result["success"] is False
    assert result["status"] == "processing"

    mock_tms.update_address.assert_not_awaited()


@pytest.mark.asyncio
async def test_inactive_conversation_is_rejected(
    mock_tms,
    workflow_mocks,
):
    workflow_mocks["conversation"].status = "resolved"

    workflow = AddressCorrectionWorkflow(mock_tms)

    result = await workflow.execute(
        AsyncMock(),
        "conversation-123",
        VALID_ADDRESS,
    )

    assert result["success"] is False
    assert result["status"] == "rejected"

    mock_tms.check_pincode.assert_not_awaited()
    mock_tms.update_address.assert_not_awaited()
