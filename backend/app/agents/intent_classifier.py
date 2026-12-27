import unicodedata
import logging
import re
from typing import Literal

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

Language = Literal["en", "hi", "hinglish", "ta", "unknown"]


class IntentResult(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    language: Language
    requires_human: bool
    reason: str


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
You classify customer messages for an Indian e-commerce delivery
recovery system.

Choose exactly one intent:
reschedule, address_correction, prepaid_conversion, rto_request,
opt_out, order_not_recognized, abuse, delivery_status,
cod_not_ready, customer_unavailable, other.

Languages:
en = English
hi = Hindi in Devanagari
hinglish = Hindi in Roman script or mixed Hindi-English
ta = Tamil
unknown = Cannot identify

Rules:
- "I don't want this order" means rto_request.
- "I never ordered this" means order_not_recognized.
- STOP means opt_out.
- abuse and order_not_recognized require human intervention.
- Understand English, Hindi, Hinglish and Tamil.
- Never invent customer information.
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
        """Detect opt-out phrases while preserving Hindi characters."""

        normalized = unicodedata.normalize(
            "NFC",
            message.strip().lower(),
        )

        # Remove punctuation without removing Unicode letters or marks.
        normalized = "".join(
            char
            for char in normalized
            if char.isalnum()
            or char.isspace()
            or unicodedata.category(char).startswith("M")
        )

        normalized = " ".join(normalized.split())

        phrases = {
            unicodedata.normalize("NFC", phrase.lower())
            for phrase in cls.OPT_OUT_PHRASES
        }

        phrases.update({
            "मैसेज बंद कर दो",
            "मुझे संदेश मत भेजो",
        })

        return normalized in phrases


    async def classify(self, message: str) -> IntentResult:
        if not message or not message.strip():
            raise ValueError("Customer message cannot be empty.")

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
            "Intent classified | intent=%s | confidence=%.2f",
            result.intent,
            result.confidence,
        )

        return result
