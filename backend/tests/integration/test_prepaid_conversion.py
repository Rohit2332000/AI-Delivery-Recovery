
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.workflows.prepaid_conversion import PrepaidConversionWorkflow


def make_conversation():
    shipment = SimpleNamespace(
        id=uuid4(),
        tms_awb="TEST-AWB-001",
        payment_mode="COD",
    )

    ndr = SimpleNamespace(
        id=uuid4(),
        status="open",
    )

    conversation = SimpleNamespace(
        id=uuid4(),
        shipment=shipment,
        ndr=ndr,
        ai_paused=False,
        status="active",
    )

    return conversation


def make_action(status="pending"):
    return SimpleNamespace(
        id=uuid4(),
        idempotency_key="test-prepaid-idempotency-key",
        status=status,
    )


@pytest.mark.asyncio
async def test_successful_prepaid_conversion():
    conversation = make_conversation()
    action = make_action()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            side_effect=[
                {
                    "status": "NDR",
                    "opted_out": False,
                    "payment_mode": "COD",
                },
                {
                    "status": "NDR",
                    "opted_out": False,
                    "payment_mode": "PREPAID",
                },
            ]
        ),
        convert_to_prepaid=AsyncMock(return_value={"success": True}),
    )

    workflow = PrepaidConversionWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.prepaid_conversion.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
        )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert conversation.shipment.payment_mode == "PREPAID"

    tms.convert_to_prepaid.assert_awaited_once()
    assert tms.get_shipment.await_count == 2

    assert update_action.await_args.kwargs["status"] == "completed"


@pytest.mark.asyncio
async def test_rejects_non_cod_shipment():
    conversation = make_conversation()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": False,
                "payment_mode": "PREPAID",
            }
        ),
        convert_to_prepaid=AsyncMock(),
    )

    workflow = PrepaidConversionWorkflow(tms_client=tms)

    with patch(
        "app.workflows.prepaid_conversion.ShipmentService.get_conversation",
        new=AsyncMock(return_value=conversation),
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
        )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert "already prepaid" in result["message"].lower()

    tms.convert_to_prepaid.assert_not_awaited()


@pytest.mark.asyncio
async def test_rejects_opted_out_shipment():
    conversation = make_conversation()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": True,
                "payment_mode": "COD",
            }
        ),
        convert_to_prepaid=AsyncMock(),
    )

    workflow = PrepaidConversionWorkflow(tms_client=tms)

    with patch(
        "app.workflows.prepaid_conversion.ShipmentService.get_conversation",
        new=AsyncMock(return_value=conversation),
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "rejected"
    tms.convert_to_prepaid.assert_not_awaited()


@pytest.mark.asyncio
async def test_does_not_repeat_unknown_action():
    conversation = make_conversation()
    action = make_action(status="unknown")

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": False,
                "payment_mode": "COD",
            }
        ),
        convert_to_prepaid=AsyncMock(),
    )

    workflow = PrepaidConversionWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.prepaid_conversion.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    tms.convert_to_prepaid.assert_not_awaited()


@pytest.mark.asyncio
async def test_unconfirmed_conversion_is_marked_unknown():
    conversation = make_conversation()
    action = make_action()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            side_effect=[
                {
                    "status": "NDR",
                    "opted_out": False,
                    "payment_mode": "COD",
                },
                {
                    "status": "NDR",
                    "opted_out": False,
                    "payment_mode": "COD",
                },
            ]
        ),
        convert_to_prepaid=AsyncMock(return_value={"success": True}),
    )

    workflow = PrepaidConversionWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.prepaid_conversion.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.prepaid_conversion.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    assert conversation.shipment.payment_mode == "COD"
    tms.convert_to_prepaid.assert_awaited_once()
    assert update_action.await_args.kwargs["status"] == "unknown"
