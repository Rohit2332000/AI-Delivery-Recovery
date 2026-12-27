
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.workflows.conversation_resolution import (
    ConversationResolutionWorkflow,
)


@pytest.fixture
def workflow():
    return ConversationResolutionWorkflow()


@pytest.fixture
def conversation():
    return SimpleNamespace(
        id=uuid4(),
        status="active",
        is_human_handover=False,
        ai_paused=False,
        resolved_at=None,
    )


@pytest.fixture
def session():
    mock = MagicMock()
    mock.execute = AsyncMock()
    mock.commit = AsyncMock()
    mock.rollback = AsyncMock()
    return mock


def mock_query_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


@pytest.mark.asyncio
async def test_recovered_conversation(
    workflow, session, conversation
):
    action = SimpleNamespace(status="completed")

    session.execute.side_effect = [
        mock_query_result(conversation),
        mock_query_result(action),
    ]

    result = await workflow.resolve(
        session,
        conversation.id,
        "recovered",
    )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert conversation.status == "resolved"
    assert conversation.ai_paused is True
    assert conversation.resolved_at is not None
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_recovered_without_confirmed_action_rejected(
    workflow, session, conversation
):
    session.execute.side_effect = [
        mock_query_result(conversation),
        mock_query_result(None),
    ]

    result = await workflow.resolve(
        session,
        conversation.id,
        "recovered",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_human_handover(
    workflow, session, conversation
):
    session.execute.return_value = mock_query_result(conversation)

    result = await workflow.resolve(
        session,
        conversation.id,
        "human_handover",
        reason="Customer requested human support",
    )

    assert result["success"] is True
    assert conversation.is_human_handover is True
    assert conversation.ai_paused is True
    assert conversation.status == "human_handover"
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_no_response(
    workflow, session, conversation
):
    session.execute.return_value = mock_query_result(conversation)

    result = await workflow.resolve(
        session,
        conversation.id,
        "no_response",
    )

    assert result["success"] is True
    assert conversation.status == "no_response"
    assert conversation.ai_paused is True
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_rto_resolution(
    workflow, session, conversation
):
    action = SimpleNamespace(
        action_type="rto_request",
        status="completed",
    )

    session.execute.side_effect = [
        mock_query_result(conversation),
        mock_query_result(action),
    ]

    result = await workflow.resolve(
        session,
        conversation.id,
        "rto",
    )

    assert result["success"] is True
    assert conversation.status == "resolved"
    assert conversation.ai_paused is True
    assert conversation.resolved_at is not None
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_rto_without_confirmed_action_rejected(
    workflow, session, conversation
):
    session.execute.side_effect = [
        mock_query_result(conversation),
        mock_query_result(None),
    ]

    result = await workflow.resolve(
        session,
        conversation.id,
        "rto",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_already_resolved_conversation(
    workflow, session, conversation
):
    conversation.status = "resolved"
    session.execute.return_value = mock_query_result(conversation)

    result = await workflow.resolve(
        session,
        conversation.id,
        "recovered",
    )

    assert result["success"] is True
    assert result["status"] == "already_resolved"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_unsupported_outcome(
    workflow, session, conversation
):
    result = await workflow.resolve(
        session,
        conversation.id,
        "unsupported",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_conversation_not_found(
    workflow, session
):
    conversation_id = uuid4()
    session.execute.return_value = mock_query_result(None)

    result = await workflow.resolve(
        session,
        conversation_id,
        "human_handover",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_closed_conversation_rejected(
    workflow, session, conversation
):
    conversation.status = "closed"
    session.execute.return_value = mock_query_result(conversation)

    result = await workflow.resolve(
        session,
        conversation.id,
        "human_handover",
    )

    assert result["success"] is False
    assert result["status"] == "rejected"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_error_rolls_back(
    workflow, session
):
    session.execute.side_effect = RuntimeError("Database failure")

    result = await workflow.resolve(
        session,
        uuid4(),
        "human_handover",
    )

    assert result["success"] is False
    assert result["status"] == "error"
    session.rollback.assert_awaited_once()
