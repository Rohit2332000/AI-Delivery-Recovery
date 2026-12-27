
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.workflows.rto import RTOWorkflow


def make_conversation():
    shipment = SimpleNamespace(
        id=uuid4(),
        tms_awb="TEST-RTO-AWB-001",
        status="NDR",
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
        idempotency_key="test-rto-idempotency-key",
        status=status,
    )


@pytest.mark.asyncio
async def test_successful_rto_request():
    conversation = make_conversation()
    action = make_action()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            side_effect=[
                {
                    "status": "NDR",
                    "opted_out": False,
                },
                {
                    "status": "RTO",
                    "opted_out": False,
                },
            ]
        ),
        mark_rto=AsyncMock(return_value={"success": True}),
    )

    workflow = RTOWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.rto.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
            reason="Customer confirmed order cancellation",
            customer_confirmed=True,
        )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert conversation.shipment.status == "RTO"

    tms.mark_rto.assert_awaited_once()
    assert tms.get_shipment.await_count == 2
    assert update_action.await_args.kwargs["status"] == "completed"


@pytest.mark.asyncio
async def test_rejects_without_customer_confirmation():
    conversation = make_conversation()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(),
        mark_rto=AsyncMock(),
    )

    workflow = RTOWorkflow(tms_client=tms)

    result = await workflow.execute(
        session=AsyncMock(),
        conversation_id=conversation.id,
        reason="Customer requested cancellation",
        customer_confirmed=False,
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    tms.get_shipment.assert_not_awaited()
    tms.mark_rto.assert_not_awaited()


@pytest.mark.asyncio
async def test_rejects_empty_reason():
    conversation = make_conversation()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(),
        mark_rto=AsyncMock(),
    )

    workflow = RTOWorkflow(tms_client=tms)

    result = await workflow.execute(
        session=AsyncMock(),
        conversation_id=conversation.id,
        reason="   ",
        customer_confirmed=True,
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    tms.mark_rto.assert_not_awaited()


@pytest.mark.asyncio
async def test_rejects_opted_out_shipment():
    conversation = make_conversation()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": True,
            }
        ),
        mark_rto=AsyncMock(),
    )

    workflow = RTOWorkflow(tms_client=tms)

    with patch(
        "app.workflows.rto.ShipmentService.get_conversation",
        new=AsyncMock(return_value=conversation),
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
            reason="Customer confirmed cancellation",
            customer_confirmed=True,
        )

    assert result["success"] is False
    assert result["status"] == "rejected"
    tms.mark_rto.assert_not_awaited()


@pytest.mark.asyncio
async def test_does_not_repeat_unknown_action():
    conversation = make_conversation()
    action = make_action(status="unknown")

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": False,
            }
        ),
        mark_rto=AsyncMock(),
    )

    workflow = RTOWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.rto.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
            reason="Customer confirmed cancellation",
            customer_confirmed=True,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    tms.mark_rto.assert_not_awaited()


@pytest.mark.asyncio
async def test_unconfirmed_rto_is_marked_unknown():
    conversation = make_conversation()
    action = make_action()

    tms = SimpleNamespace(
        get_shipment=AsyncMock(
            side_effect=[
                {
                    "status": "NDR",
                    "opted_out": False,
                },
                {
                    "status": "NDR",
                    "opted_out": False,
                },
            ]
        ),
        mark_rto=AsyncMock(return_value={"success": True}),
    )

    workflow = RTOWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.rto.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.rto.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=AsyncMock(),
            conversation_id=conversation.id,
            reason="Customer confirmed cancellation",
            customer_confirmed=True,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    assert conversation.shipment.status == "NDR"
    tms.mark_rto.assert_awaited_once()
    assert update_action.await_args.kwargs["status"] == "unknown"
