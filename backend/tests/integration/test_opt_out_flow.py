
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.workflows.opt_out import OptOutWorkflow


def make_conversation():
    shipment = SimpleNamespace(
        id=uuid4(),
        tms_awb="TEST-OPTOUT-AWB-001",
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
        idempotency_key="test-optout-idempotency-key",
        status=status,
    )


@pytest.mark.asyncio
async def test_successful_opt_out():
    conversation = make_conversation()
    action = make_action()

    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(return_value={"success": True}),
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": True,
            }
        ),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.opt_out.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=session,
            conversation_id=conversation.id,
        )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert conversation.ai_paused is True

    session.commit.assert_awaited_once()
    tms.opt_out.assert_awaited_once()
    tms.get_shipment.assert_awaited_once()

    assert update_action.await_args.kwargs["status"] == "completed"


@pytest.mark.asyncio
async def test_unknown_conversation():
    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(),
        get_shipment=AsyncMock(),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with patch(
        "app.workflows.opt_out.ShipmentService.get_conversation",
        new=AsyncMock(return_value=None),
    ):
        result = await workflow.execute(
            session=session,
            conversation_id=uuid4(),
        )

    assert result["success"] is False
    assert result["status"] == "rejected"

    session.commit.assert_not_awaited()
    tms.opt_out.assert_not_awaited()


@pytest.mark.asyncio
async def test_local_opt_out_persisted_before_tms_failure():
    conversation = make_conversation()
    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(),
        get_shipment=AsyncMock(),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with patch(
        "app.workflows.opt_out.ShipmentService.get_conversation",
        new=AsyncMock(return_value=conversation),
    ):
        session.commit.side_effect = RuntimeError("Database unavailable")

        result = await workflow.execute(
            session=session,
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"

    session.rollback.assert_awaited_once()
    tms.opt_out.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_shipment_keeps_messaging_paused():
    conversation = make_conversation()
    conversation.shipment = None

    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(),
        get_shipment=AsyncMock(),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with patch(
        "app.workflows.opt_out.ShipmentService.get_conversation",
        new=AsyncMock(return_value=conversation),
    ):
        result = await workflow.execute(
            session=session,
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    assert conversation.ai_paused is True

    session.commit.assert_awaited_once()
    tms.opt_out.assert_not_awaited()


@pytest.mark.asyncio
async def test_does_not_repeat_unknown_action():
    conversation = make_conversation()
    action = make_action(status="unknown")

    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(),
        get_shipment=AsyncMock(),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.opt_out.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
    ):
        result = await workflow.execute(
            session=session,
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    assert conversation.ai_paused is True

    tms.opt_out.assert_not_awaited()


@pytest.mark.asyncio
async def test_tms_unconfirmed_opt_out_is_unknown():
    conversation = make_conversation()
    action = make_action()

    session = AsyncMock()

    tms = SimpleNamespace(
        opt_out=AsyncMock(return_value={"success": True}),
        get_shipment=AsyncMock(
            return_value={
                "status": "NDR",
                "opted_out": False,
            }
        ),
    )

    workflow = OptOutWorkflow(tms_client=tms)

    with (
        patch(
            "app.workflows.opt_out.ShipmentService.get_conversation",
            new=AsyncMock(return_value=conversation),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.get_or_create_action",
            new=AsyncMock(return_value=action),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.claim_action",
            new=AsyncMock(return_value=True),
        ),
        patch(
            "app.workflows.opt_out.IdempotencyService.update_action",
            new=AsyncMock(),
        ) as update_action,
    ):
        result = await workflow.execute(
            session=session,
            conversation_id=conversation.id,
        )

    assert result["success"] is False
    assert result["status"] == "unknown"
    assert conversation.ai_paused is True

    tms.opt_out.assert_awaited_once()
    assert update_action.await_args.kwargs["status"] == "unknown"
