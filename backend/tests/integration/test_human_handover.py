
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services.human_handover_service import HumanHandoverService


@pytest.fixture
def service():
    return HumanHandoverService()


@pytest.fixture
def conversation():
    return SimpleNamespace(
        id=uuid4(),
        status="active",
        is_human_handover=False,
        ai_paused=False,
        assigned_operator_id=None,
    )


@pytest.fixture
def operator():
    return SimpleNamespace(
        id=uuid4(),
        is_active=True,
        role="operator",
    )


@pytest.fixture
def session():
    mock = MagicMock()
    mock.execute = AsyncMock()
    mock.commit = AsyncMock()
    mock.rollback = AsyncMock()
    mock.add = MagicMock()
    return mock


def query_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


@pytest.mark.asyncio
async def test_successful_handover(
    service, session, conversation, operator
):
    session.execute.side_effect = [
        query_result(conversation),
        query_result(operator),
    ]

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is True
    assert result["status"] == "assigned"
    assert conversation.is_human_handover is True
    assert conversation.ai_paused is True
    assert conversation.status == "human_handover"
    assert conversation.assigned_operator_id == operator.id
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_handover_without_available_operator(
    service, session, conversation
):
    session.execute.side_effect = [
        query_result(conversation),
        query_result(None),
    ]

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is True
    assert result["status"] == "pending_assignment"
    assert conversation.is_human_handover is True
    assert conversation.ai_paused is True
    assert conversation.status == "human_handover"
    assert conversation.assigned_operator_id is None
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_empty_reason_rejected(
    service, session, conversation
):
    result = await service.handover(
        session,
        conversation.id,
        "   ",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.execute.assert_not_awaited()
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_conversation_not_found(
    service, session
):
    conversation_id = uuid4()
    session.execute.return_value = query_result(None)

    result = await service.handover(
        session,
        conversation_id,
        "Customer requested human support",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_resolved_conversation_rejected(
    service, session, conversation
):
    conversation.status = "resolved"
    session.execute.return_value = query_result(conversation)

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_already_assigned_handover_is_idempotent(
    service, session, conversation, operator
):
    conversation.is_human_handover = True
    conversation.ai_paused = True
    conversation.status = "human_handover"
    conversation.assigned_operator_id = operator.id

    session.execute.return_value = query_result(conversation)

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is True
    assert result["status"] == "already_assigned"
    assert result["operator_id"] == str(operator.id)
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_error_rolls_back(
    service, session, conversation
):
    session.execute.side_effect = RuntimeError("Database failure")

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is False
    assert result["status"] == "error"
    session.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_closed_conversation_rejected(
    service, session, conversation
):
    conversation.status = "closed"
    session.execute.return_value = query_result(conversation)

    result = await service.handover(
        session,
        conversation.id,
        "Customer requested human support",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()
