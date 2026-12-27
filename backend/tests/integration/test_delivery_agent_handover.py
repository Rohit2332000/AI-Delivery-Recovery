
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agents.delivery_agent import DeliveryAgent


@pytest.mark.asyncio
async def test_agent_persists_human_handover():
    agent = DeliveryAgent()

    agent.graph = MagicMock()
    agent.graph.ainvoke = AsyncMock(
        return_value={
            "conversation_id": "12345678-1234-5678-1234-567812345678",
            "intent": "abuse",
            "confidence": 0.98,
            "language": "en",
            "assistant_response": "Our support team will assist you.",
            "is_human_handover": True,
            "handover_reason": "Abusive language detected.",
            "is_valid": None,
            "validation_errors": [],
            "missing_information": [],
            "error": None,
        }
    )

    expected_handover = {
        "success": True,
        "status": "assigned",
        "operator_id": "operator-123",
    }

    agent._persist_handover = AsyncMock(
        return_value=expected_handover
    )

    result = await agent.process_message(
        "I want to speak to a human.",
        {
            "conversation_id": "12345678-1234-5678-1234-567812345678"
        },
    )

    assert result["is_human_handover"] is True
    assert result["handover_result"] == expected_handover

    agent._persist_handover.assert_awaited_once_with(
        conversation_id="12345678-1234-5678-1234-567812345678",
        reason="Abusive language detected.",
    )


@pytest.mark.asyncio
async def test_agent_skips_persistence_without_conversation_id():
    agent = DeliveryAgent()

    agent.graph = MagicMock()
    agent.graph.ainvoke = AsyncMock(
        return_value={
            "conversation_id": None,
            "intent": "abuse",
            "confidence": 0.98,
            "language": "en",
            "assistant_response": "Our support team will assist you.",
            "is_human_handover": True,
            "handover_reason": "Abusive language detected.",
            "is_valid": None,
            "validation_errors": [],
            "missing_information": [],
            "error": None,
        }
    )

    agent._persist_handover = AsyncMock()

    result = await agent.process_message(
        "I want a human."
    )

    assert result["is_human_handover"] is True
    assert result["handover_result"]["status"] == (
        "missing_conversation_id"
    )
    agent._persist_handover.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_does_not_persist_when_no_handover():
    agent = DeliveryAgent()

    agent.graph = MagicMock()
    agent.graph.ainvoke = AsyncMock(
        return_value={
            "conversation_id": "12345678-1234-5678-1234-567812345678",
            "intent": "reschedule",
            "confidence": 0.95,
            "language": "en",
            "assistant_response": "Which date would you prefer?",
            "is_human_handover": False,
            "handover_reason": None,
            "is_valid": None,
            "validation_errors": [],
            "missing_information": ["requested_date"],
            "error": None,
        }
    )

    agent._persist_handover = AsyncMock()

    result = await agent.process_message(
        "Please reschedule my delivery."
    )

    assert result["is_human_handover"] is False
    assert result["handover_result"] is None
    agent._persist_handover.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_reports_handover_persistence_failure():
    agent = DeliveryAgent()

    agent.graph = MagicMock()
    agent.graph.ainvoke = AsyncMock(
        return_value={
            "conversation_id": "12345678-1234-5678-1234-567812345678",
            "intent": "order_not_recognized",
            "confidence": 0.95,
            "language": "en",
            "assistant_response": "Our support team will assist you.",
            "is_human_handover": True,
            "handover_reason": "Order not recognized.",
            "is_valid": None,
            "validation_errors": [],
            "missing_information": [],
            "error": None,
        }
    )

    agent._persist_handover = AsyncMock(
        return_value={
            "success": False,
            "status": "error",
        }
    )

    result = await agent.process_message(
        "I never ordered this."
    )

    assert result["is_human_handover"] is True
    assert result["handover_result"]["success"] is False
    assert result["handover_result"]["status"] == "error"
