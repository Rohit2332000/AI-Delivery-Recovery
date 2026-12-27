
import logging
import re
from typing import Literal
from app.agents.state import DeliveryAgentState
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq

from app.config import settings


logger = logging.getLogger(__name__)


Intent = Literal[
    "reschedule",
    "address_correction",
    "prepaid_conversion",
    "rto_request",
    "opt_out",
    "order_not_recognized",
    "abuse",
    "delivery_status",
    "cod_not_ready",
    "customer_unavailable",
    "other",
]


Language = Literal[
    "en",
    "hi",
    "hinglish",
    "ta",
    "unknown",
]


class IntentResult(BaseModel):
    intent: Intent = Field(
        description="The customer's primary delivery-related intent."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0 and 1."
    )
    language: Language = Field(
        description="Language used by the customer."
    )
    requires_human: bool = Field(
        description="Whether the conversation requires human intervention."
    )
    reason: str = Field(
        description="Short explanation of the classification."
    )


class IntentClassifier:

    OPT_OUT_PHRASES = {
        "stop",
        "stop messaging",
        "stop messaging me",
        "do not message me",
        "don't message me",
        "dont message me",
        "unsubscribe",
        "opt out",
        "no more messages",
        "band karo",
        "message mat karo",
        "mujhe message mat karo",
        "मैसेज बंद करो",
        "संदेश बंद करो",
    }

    SYSTEM_PROMPT = """
You are an intent classifier for an Indian e-commerce delivery recovery system.

Classify the customer's message into exactly one supported intent.

Supported intents:
- reschedule: Customer wants delivery on another date or time.
- address_correction: Customer wants to correct their delivery address.
- prepaid_conversion: Customer wants to change COD to prepaid.
- rto_request: Customer explicitly wants to return or cancel delivery.
- opt_out: Customer asks not to receive further messages.
- order_not_recognized: Customer says they did not place or recognize the order.
- abuse: Customer uses abusive or threatening language.
- delivery_status: Customer asks about delivery status.
- cod_not_ready: Customer is not ready with cash for COD.
- customer_unavailable: Customer is unavailable to receive the delivery.
- other: None of the above.

Language:
- en: English.
- hi: Hindi written in Devanagari.
- hinglish: Hindi written using English/Roman characters, or mixed Hindi-English.
- ta: Tamil.
- unknown: Cannot confidently identify the language.

Important rules:
1. Understand English, Hindi, Hinglish, and Tamil.
2. Do not confuse "I don't want this order" with "I never ordered this".
3. "I never ordered this" should be order_not_recognized.
4. "I don't want this order" should be rto_request.
5. STOP and equivalent opt-out requests must be classified as opt_out.
6. Set requires_human=true for abuse and order_not_recognized.
7. Do not invent customer information.
8. Return only the structured classification.
"""

    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not configured.")

        self.llm = ChatGroq(
            model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=0,
        ).with_structured_output(IntentResult)


    @classmethod
    def detect_opt_out(cls, message: str) -> bool:
        """Detect opt-out phrases in English and Hindi."""

        normalized = re.sub(
            r"[^\w\s]",
            "",
            message.strip().lower(),
        )
        normalized = " ".join(normalized.split())

        # Exact phrase matching
        if normalized in cls.OPT_OUT_PHRASES:
            return True

        # Hindi opt-out variants
        hindi_opt_out_phrases = {
            "मैसेज बंद करो",
            "मैसेज बंद कर दो",
            "संदेश बंद करो",
            "मुझे मैसेज मत करो",
            "मुझे संदेश मत भेजो",
        }

        return normalized in hindi_opt_out_phrases

    @staticmethod
    def detect_prepaid_confirmation(message: str) -> bool:
        """Detect explicit customer agreement to pay online."""

        normalized = re.sub(
            r"[^\w\s]",
            "",
            message.strip().lower(),
        )
        normalized = " ".join(normalized.split())

        confirmation_phrases = {
            "i want to pay online",
            "i will pay online",
            "please convert to prepaid",
            "convert my order to prepaid",
            "i agree to pay online",
            "i confirm prepaid payment",
            "online payment karna hai",
            "online pay karunga",
            "online payment kar dunga",
            "prepaid kar do",
            "cod se prepaid kar do",
            "मैं ऑनलाइन भुगतान करना चाहता हूं",
            "मैं ऑनलाइन पेमेंट करूंगा",
            "प्रीपेड कर दो",
            "सीओडी से प्रीपेड कर दो",
        }

        return normalized in confirmation_phrases


    @staticmethod
    def detect_general_confirmation(message: str) -> bool:
        """Detect a clear affirmative confirmation."""

        normalized = re.sub(
            r"[^\w\s]",
            "",
            message.strip().lower(),
        )
        normalized = " ".join(normalized.split())

        confirmation_phrases = {
            "yes",
            "yes please",
            "confirm",
            "confirmed",
            "i confirm",
            "proceed",
            "go ahead",
            "okay",
            "ok",
            "sure",
            "haan",
            "han",
            "ha",
            "theek hai",
            "kar do",
            "जी",
            "हाँ",
            "हां",
            "ठीक है",
            "कन्फर्म",
        }

        return normalized in confirmation_phrases


    async def classify(self, message: str) -> IntentResult:
        """Classify a customer message."""

        if not message or not message.strip():
            raise ValueError("Customer message cannot be empty.")

        # Handle opt-out deterministically. Never depend on the LLM
        # to recognize a clear request to stop messaging.
        if self.detect_opt_out(message):
            return IntentResult(
                intent="opt_out",
                confidence=1.0,
                language="unknown",
                requires_human=False,
                reason="Customer explicitly requested no further messages.",
            )

        result = await self.llm.ainvoke(
            [
                ("system", self.SYSTEM_PROMPT),
                ("human", message.strip()),
            ]
        )

        if not isinstance(result, IntentResult):
            result = IntentResult.model_validate(result)

        logger.info(
            "Customer intent classified | intent=%s | confidence=%.2f",
            result.intent,
            result.confidence,
        )

        return result



async def detect_intent(
    state: DeliveryAgentState,
) -> dict:
    """Classify intent while preserving an explicitly pending confirmation."""

    message = state.get("customer_message", "").strip()

    if not message:
        return {
            "intent": "other",
            "confidence": 0.0,
            "language": "unknown",
            "requires_human": True,
            "intent_reason": "Customer message is empty.",
            "customer_confirmed": False,
            "error": "Customer message cannot be empty.",
        }

    try:
        classifier = IntentClassifier()
        # Always prioritize explicit opt-out, even during pending confirmation.
        if (
            state.get("confirmation_pending") is True
            and classifier.detect_opt_out(message)
        ):
            return {
                "intent": "opt_out",
                "confidence": 1.0,
                "language": state.get("language", "unknown"),
                "requires_human": False,
                "intent_reason": "Customer explicitly requested no further messages.",
                "customer_confirmed": False,
                "confirmation_pending": False,
                "pending_intent": None,
                "pending_requested_date": None,
                "pending_requested_slot": None,
                "is_opted_out": True,
    }
        # Only accept confirmation when a previous workflow is pending.
        if state.get("confirmation_pending") is True:
            if classifier.detect_general_confirmation(message):
                pending_intent = state.get("pending_intent")

                if pending_intent == "reschedule":
                    return {
                        "intent": pending_intent,
                        "confidence": 1.0,
                        "language": state.get("language", "unknown"),
                        "requires_human": False,
                        "intent_reason": "Customer confirmed the pending reschedule.",
                        "customer_confirmed": True,
                        "confirmation_pending": False,
                        "requested_date": state.get("pending_requested_date"),
                        "requested_slot": state.get("pending_requested_slot"),
                        "is_opted_out": False,
                    }

            # Explicit rejection cancels the pending confirmation.
            normalized = re.sub(
                r"[^\w\s]",
                "",
                message.lower().strip(),
            )
            normalized = " ".join(normalized.split())

            rejection_phrases = {
                "no",
                "no thanks",
                "cancel",
                "cancel it",
                "dont",
                "don't",
                "nahi",
                "nahin",
                "mat karo",
                "नहीं",
                "मत करो",
                "रद्द करो",
            }

            if normalized in rejection_phrases:
                return {
                    "intent": "other",
                    "confidence": 1.0,
                    "language": state.get("language", "unknown"),
                    "requires_human": False,
                    "intent_reason": "Customer rejected the pending confirmation.",
                    "customer_confirmed": False,
                    "confirmation_pending": False,
                    "pending_intent": None,
                    "pending_requested_date": None,
                    "pending_requested_slot": None,
                    "requested_date": None,
                    "requested_slot": None,
                    "is_opted_out": False,
                }
                # Preserve the pending reschedule if the customer sends
        # a message that is neither confirmation nor rejection.
        if state.get("confirmation_pending") is True:
            return {
                "intent": "reschedule",
                "confidence": 1.0,
                "language": state.get("language", "unknown"),
                "requires_human": False,
                "intent_reason": (
                    "Waiting for confirmation of the pending reschedule."
                ),
                "customer_confirmed": False,
                "confirmation_pending": True,
                "pending_intent": state.get("pending_intent"),
                "pending_requested_date": state.get(
                    "pending_requested_date"
                ),
                "pending_requested_slot": state.get(
                    "pending_requested_slot"
                ),
                "requested_date": state.get("pending_requested_date"),
                "requested_slot": state.get("pending_requested_slot"),
                "is_opted_out": False,
            }
                # Continue collecting information for an unfinished reschedule.
        if (
            state.get("pending_intent") == "reschedule"
            and state.get("confirmation_pending") is not True
            and not classifier.detect_opt_out(message)
        ):
            return {
                "intent": "reschedule",
                "confidence": 1.0,
                "language": state.get("language", "unknown"),
                "requires_human": False,
                "intent_reason": (
                    "Continuing collection of pending reschedule information."
                ),
                "customer_confirmed": False,
                "confirmation_pending": False,
                "pending_intent": "reschedule",
                "requested_date": (
                    state.get("pending_requested_date")
                    or state.get("requested_date")
                ),
                "requested_slot": (
                    state.get("pending_requested_slot")
                    or state.get("requested_slot")
                ),
                "is_opted_out": False,
            }
        result = await classifier.classify(message)

        customer_confirmed = False

        if result.intent == "prepaid_conversion":
            customer_confirmed = (
                classifier.detect_prepaid_confirmation(message)
            )

        return {
            "intent": result.intent,
            "confidence": result.confidence,
            "language": result.language,
            "requires_human": result.requires_human,
            "intent_reason": result.reason,
            "customer_confirmed": customer_confirmed,
            "is_opted_out": result.intent == "opt_out",
        }

    except Exception as exc:
        logger.exception(
            "Intent detection failed | error_type=%s",
            type(exc).__name__,
        )

        return {
            "intent": "other",
            "confidence": 0.0,
            "language": "unknown",
            "requires_human": True,
            "intent_reason": "Intent classification failed.",
            "customer_confirmed": False,
            "error": "Intent classification failed.",
        }
