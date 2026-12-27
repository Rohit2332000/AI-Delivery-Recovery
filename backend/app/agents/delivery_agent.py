
import logging
from typing import Any
from uuid import UUID

from app.agents.graph import delivery_recovery_graph
from app.agents.state import DeliveryAgentState
from app.database.session import AsyncSessionLocal
from app.services.human_handover_service import HumanHandoverService


logger = logging.getLogger(__name__)


class DeliveryAgent:
    """Main interface for the AI delivery recovery agent."""

    def __init__(self):
        self.graph = delivery_recovery_graph
        self.handover_service = HumanHandoverService()

    async def _persist_handover(
        self,
        conversation_id: str,
        reason: str,
    ) -> dict[str, Any]:
        try:
            parsed_id = UUID(conversation_id)

            async with AsyncSessionLocal() as session:
                return await self.handover_service.handover(
                    session=session,
                    conversation_id=parsed_id,
                    reason=reason,
                )

        except (ValueError, TypeError):
            logger.warning(
                "Handover persistence skipped: invalid conversation ID."
            )
            return {
                "success": False,
                "status": "invalid_conversation_id",
            }

        except Exception as exc:
            logger.error(
                "Handover persistence failed | error_type=%s",
                type(exc).__name__,
            )
            return {
                "success": False,
                "status": "error",
            }

    async def process_message(
    self,
    message: str,
    conversation_context: dict[str, Any] | None = None,
    tms_api_key: str | None = None,
) -> dict[str, Any]:
        """Process a customer message through the LangGraph workflow."""

        if not isinstance(message, str) or not message.strip():
            raise ValueError("Customer message cannot be empty.")

        initial_state: DeliveryAgentState = {
            **(conversation_context or {}),
            "tms_api_key": tms_api_key,
            "customer_message": message.strip(),
            "assistant_response": "",
            "messages": [],
            "is_opted_out": False,
            "is_human_handover": False,
            "error": None,
        }

        try:
            result = await self.graph.ainvoke(initial_state)

            handover_result = None

            if result.get("is_human_handover"):
                conversation_id = result.get("conversation_id")
                reason = (
                    result.get("handover_reason")
                    or "Human assistance is required."
                )

                if conversation_id:
                    handover_result = await self._persist_handover(
                        conversation_id=str(conversation_id),
                        reason=reason,
                    )
                else:
                    handover_result = {
                        "success": False,
                        "status": "missing_conversation_id",
                    }

            logger.info(
                "Delivery agent completed | intent=%s | handover=%s",
                result.get("intent", "unknown"),
                bool(result.get("is_human_handover")),
            )

            return {
                "recovery_action": result.get("recovery_action"),
                "recovery_result": result.get("recovery_result"),
                "is_opted_out": result.get("is_opted_out", False),
                "conversation_id": result.get("conversation_id"),
                "intent": result.get("intent"),
                "confidence": result.get("confidence", 0.0),
                "language": result.get("language"),
                "assistant_response": result.get(
                    "assistant_response", ""
                ),
                "is_human_handover": result.get(
                    "is_human_handover", False
                ),
                "handover_reason": result.get("handover_reason"),
                "handover_result": handover_result,
                "is_valid": result.get("is_valid"),
                "validation_errors": result.get(
                    "validation_errors", []
                ),
                "missing_information": result.get(
                    "missing_information", []
                ),
                "requested_date": result.get("requested_date"),
                "requested_slot": result.get("requested_slot"),
                "customer_confirmed": result.get(
                    "customer_confirmed", False
                ),
                "confirmation_pending": result.get(
                    "confirmation_pending", False
                ),
                "pending_intent": result.get("pending_intent"),
                "pending_requested_date": result.get(
                    "pending_requested_date"
                ),
                "pending_requested_slot": result.get(
                    "pending_requested_slot"
                ),
                "new_address": result.get("new_address"),
                "new_pincode": result.get("new_pincode"),
                "rto_reason": result.get("rto_reason"),
                "error": result.get("error"),
            }

        except Exception as exc:
            logger.exception(
                "Delivery agent execution failed | error_type=%s",
                type(exc).__name__,
            )

            return {
                "conversation_id": initial_state.get("conversation_id"),
                "intent": "other",
                "confidence": 0.0,
                "language": "unknown",
                "assistant_response": (
                    "Sorry, we're unable to process your request right now. "
                    "Our support team will assist you."
                ),
                "is_human_handover": True,
                "handover_reason": "Agent execution failed.",
                "handover_result": {
                    "success": False,
                    "status": "agent_execution_failed",
                },
                "error": "Agent execution failed.",
            }
