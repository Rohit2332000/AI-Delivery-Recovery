
import logging

from app.agents.state import DeliveryAgentState


logger = logging.getLogger(__name__)


HANDOVER_REASONS = {
    "abuse": "Customer used abusive or threatening language.",
    "order_not_recognized": "Customer does not recognize the order.",
}


async def human_handover(
    state: DeliveryAgentState,
) -> dict:
    """Mark a conversation for human operator intervention."""

    intent = state.get("intent", "other")

    reason = (
        state.get("handover_reason")
        or HANDOVER_REASONS.get(intent)
        or state.get("intent_reason")
        or "Human assistance is required."
    )

    logger.info(
        "Human handover requested | conversation_id=%s | intent=%s",
        state.get("conversation_id", "unknown"),
        intent,
    )

    return {
        "is_human_handover": True,
        "handover_reason": reason,
        "assistant_response": (
            "I'm transferring your conversation to our support team. "
            "A team member will assist you shortly."
        ),
    }
