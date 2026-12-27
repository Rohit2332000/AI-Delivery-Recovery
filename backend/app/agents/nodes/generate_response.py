
import logging
from typing import Any

from langchain_groq import ChatGroq
from app.core.pii_masking import mask_pii

from app.agents.prompts import RESPONSE_GENERATION_PROMPT
from app.agents.state import DeliveryAgentState
from app.config import settings


logger = logging.getLogger(__name__)


class ResponseGenerator:

    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not configured.")

        self.llm = ChatGroq(
            model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=0.2,
        )

    async def generate(self, context: dict[str, Any]) -> str:
        result = await self.llm.ainvoke(
            [
                ("system", RESPONSE_GENERATION_PROMPT),
                ("human", str(context)),
            ]
        )

        content = result.content

        if not isinstance(content, str):
            raise ValueError("LLM returned an invalid response.")

        response = content.strip()

        if not response:
            raise ValueError("LLM returned an empty response.")

        return response


async def generate_response(state: DeliveryAgentState) -> dict:
    """LangGraph node: generate a customer-facing recovery response."""

    language = state.get("language") or state.get("preferred_language") or "en"

    context = {
        "language": language,
        "customer_name": state.get("customer_name", ""),
        "customer_message": state.get("customer_message", ""),
        "intent": state.get("intent", "unknown"),

        # Verified shipment information
        "awb": state.get("awb", ""),
        "ndr_reason": state.get("ndr_reason", "unknown"),
        "ndr_status": state.get("ndr_status", "unknown"),
        "payment_mode": state.get("payment_mode", ""),
        "cod_amount": state.get("cod_amount", 0),
        "delivery_address": state.get("delivery_address", {}),

        # Conversation and recovery information
        "response_context": state.get("response_context", ""),
        "missing_information": state.get("missing_information", []),
        "recovery_result": state.get("recovery_result"),
        "validation_errors": state.get("validation_errors", []),
        "is_human_handover": state.get("is_human_handover", False),
        "handover_reason": state.get("handover_reason"),
        "error": state.get("error"),
    }

        # Mask personal information before sending context to the LLM.
    context = mask_pii(context)

    # Customer names are not needed for response generation.
    context["customer_name"] = "Customer"

    # Never generate another customer message after opt-out.
    if state.get("is_opted_out") or state.get("intent") == "opt_out":
        return {"assistant_response": ""}

    try:
        generator = ResponseGenerator()
        response = await generator.generate(context)

        logger.info(
            "Customer response generated | intent=%s | language=%s",
            state.get("intent", "unknown"),
            language,
        )

        return {"assistant_response": response}

    except Exception as exc:
        logger.exception(
            "Response generation failed | error_type=%s",
            type(exc).__name__,
        )

        # Safe fallback: never claim recovery succeeded.
        return {
            "assistant_response": (
                "We're sorry, but we're unable to process your request "
                "right now. Our support team will assist you."
            )
        }
