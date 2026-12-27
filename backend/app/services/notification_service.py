
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from app.models.shipment_event import ShipmentEvent
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from sqlalchemy.orm import selectinload
from app.models.message import Message
from app.models.ndr import NDR


logger = logging.getLogger(__name__)


class NotificationService:
    """Manage customer-facing messages in the web chat channel."""

    REMINDER_DELAY_HOURS = 24

    INITIAL_TEMPLATES = {
        "en": (
            "Hello {name}, we're contacting you about your delivery "
            "for order {awb}. Our delivery partner reported an issue: "
            "{reason}. Would you like help resolving this so we can "
            "complete your delivery?"
        ),
        "hi": (
            "नमस्ते {name}, आपके ऑर्डर {awb} की डिलीवरी में समस्या "
            "आई है। डिलीवरी पार्टनर के अनुसार समस्या है: {reason}। "
            "क्या हम आपकी डिलीवरी पूरी करने में मदद कर सकते हैं?"
        ),
        "hinglish": (
            "Hello {name}, aapke order {awb} ki delivery mein issue "
            "aaya hai: {reason}. Kya hum aapki delivery complete "
            "karne mein help kar sakte hain?"
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் ஆர்டர் {awb} விநியோகத்தில் "
            "ஒரு சிக்கல் ஏற்பட்டுள்ளது: {reason}. உங்கள் "
            "விநியோகத்தை முடிக்க நாங்கள் உதவலாமா?"
        ),
    }

    REMINDER_TEMPLATES = {
        "en": (
            "Hello {name}, we're following up about your delivery "
            "for order {awb}. Please reply if you still need help "
            "with your delivery."
        ),
        "hi": (
            "नमस्ते {name}, आपके ऑर्डर {awb} की डिलीवरी के बारे "
            "में हम फिर से संपर्क कर रहे हैं। यदि आपको अभी भी "
            "मदद चाहिए, तो कृपया जवाब दें।"
        ),
        "hinglish": (
            "Hello {name}, hum aapke order {awb} ki delivery ke "
            "baare mein follow up kar rahe hain. Agar help chahiye "
            "to please reply karein."
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் ஆர்டர் {awb} விநியோகம் "
            "குறித்து மீண்டும் தொடர்பு கொள்கிறோம். உதவி "
            "தேவைப்பட்டால் பதிலளிக்கவும்."
        ),
    }

    @staticmethod
    def _language(language: str | None) -> str:
        language = (language or "en").lower().strip()
        return language if language in ("en", "hi", "hinglish", "ta") else "en"

    @staticmethod
    def _safe_name(name: str | None) -> str:
        if not name or name.strip().lower() == "unknown":
            return "Customer"
        return name.strip()[:80]

    @staticmethod
    def _safe_reason(reason: str | None) -> str:
        return (reason or "delivery could not be completed").strip()[:200]

    @staticmethod
    async def _get_conversation(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation | None:
        result = await session.execute(
            select(Conversation)
            .options(
                selectinload(Conversation.customer),
                selectinload(Conversation.shipment),
                selectinload(Conversation.ndr),
            )
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def _has_initial_message(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> bool:
        result = await session.execute(
            select(Message.id).where(
                Message.conversation_id == conversation_id,
                Message.sender_type == "assistant",
                Message.message_metadata["notification_type"].astext == "initial",
            ).limit(1)
        )
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def _has_reminder(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> bool:
        result = await session.execute(
            select(Message.id).where(
                Message.conversation_id == conversation_id,
                Message.sender_type == "assistant",
                Message.message_metadata["notification_type"].astext == "reminder",
            ).limit(1)
        )
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def _has_customer_reply(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> bool:
        result = await session.execute(
            select(Message.id).where(
                Message.conversation_id == conversation_id,
                Message.sender_type == "customer",
            ).limit(1)
        )
        return result.scalar_one_or_none() is not None

    @classmethod
    async def send_initial_message(
        cls,
        session: AsyncSession,
        conversation_id: UUID,
    ) -> dict:
        """Create and persist the first customer-facing chat message."""

        async with session.begin():
            conversation = await cls._get_conversation(
                session, conversation_id
            )

            if conversation is None:
                return {"success": False, "status": "not_found"}

            if conversation.customer.is_opted_out:
                return {"success": False, "status": "opted_out"}

            if conversation.ai_paused or conversation.is_human_handover:
                return {"success": False, "status": "paused"}

            if conversation.status != "active":
                return {"success": False, "status": "inactive"}

            if await cls._has_initial_message(session, conversation.id):
                return {"success": True, "status": "already_sent"}

            shipment = conversation.shipment
            ndr = conversation.ndr
            customer = conversation.customer

            if shipment is None or ndr is None or customer is None:
                return {"success": False, "status": "missing_data"}

            language = cls._language(
                customer.preferred_language or conversation.language
            )

            template = cls.INITIAL_TEMPLATES[language]

            content = template.format(
                name=cls._safe_name(customer.name),
                awb=shipment.tms_awb,
                reason=cls._safe_reason(
                    ndr.reason_description or ndr.reason_code
                ),
            )

            message = Message(
                conversation_id=conversation.id,
                sender_type="assistant",
                content=content,
                language=language,
                message_metadata={
                    "notification_type": "initial",
                    "channel": "web_chat",
                    "delivery_status": "persisted",
                },
            )

            session.add(message)

            now = datetime.now(timezone.utc)
            conversation.language = language
            conversation.last_message_at = now

            if ndr.status == "open":
                ndr.status = "contacted"

            await session.flush()

            session.add(
                ShipmentEvent(
                    shipment_id=shipment.id,
                    event_type="customer_contacted",
                    title="Customer contacted",
                    description="Initial delivery recovery message persisted.",
                    source="web_chat",
                    details={
                        "conversation_id": str(conversation.id),
                        "message_id": str(message.id),
                        "language": language,
                        "channel": "web_chat",
                    },
                )
            )

            await session.flush()

            logger.info(
                "Initial notification persisted | conversation_id=%s",
                conversation.id,
            )

            return {
                "success": True,
                "status": "persisted",
                "conversation_id": str(conversation.id),
                "message_id": str(message.id),
                "language": language,
                "channel": "web_chat",
            }

    @classmethod
    async def send_reminder(
        cls,
        session: AsyncSession,
        conversation_id: UUID,
        delay_hours: int | None = None,
    ) -> dict:
        """Send at most one reminder when the customer has not replied."""

        delay = (
            cls.REMINDER_DELAY_HOURS
            if delay_hours is None
            else max(0, delay_hours)
        )

        async with session.begin():
            conversation = await cls._get_conversation(
                session, conversation_id
            )

            if conversation is None:
                return {"success": False, "status": "not_found"}

            if conversation.customer.is_opted_out:
                return {"success": False, "status": "opted_out"}

            if conversation.ai_paused or conversation.is_human_handover:
                return {"success": False, "status": "paused"}

            if conversation.status != "active":
                return {"success": False, "status": "inactive"}

            if await cls._has_reminder(session, conversation.id):
                return {"success": True, "status": "already_sent"}

            if await cls._has_customer_reply(session, conversation.id):
                return {"success": False, "status": "customer_replied"}

            initial_result = await session.execute(
                select(Message)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.sender_type == "assistant",
                    Message.message_metadata["notification_type"].astext == "initial",
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            )

            initial_message = initial_result.scalar_one_or_none()

            if initial_message is None:
                return {"success": False, "status": "initial_not_sent"}

            now = datetime.now(timezone.utc)
            initial_time = initial_message.created_at

            if initial_time.tzinfo is None:
                initial_time = initial_time.replace(tzinfo=timezone.utc)

            if now < initial_time + timedelta(hours=delay):
                return {"success": False, "status": "too_early"}

            shipment = conversation.shipment
            customer = conversation.customer

            if shipment is None or customer is None:
                return {"success": False, "status": "missing_data"}

            language = cls._language(
                customer.preferred_language or conversation.language
            )

            content = cls.REMINDER_TEMPLATES[language].format(
                name=cls._safe_name(customer.name),
                awb=shipment.tms_awb,
            )

            message = Message(
                conversation_id=conversation.id,
                sender_type="assistant",
                content=content,
                language=language,
                message_metadata={
                    "notification_type": "reminder",
                    "channel": "web_chat",
                    "delivery_status": "persisted",
                },
            )

            session.add(message)
            conversation.last_message_at = now

            await session.flush()

            session.add(
                ShipmentEvent(
                    shipment_id=shipment.id,
                    event_type="customer_reminder",
                    title="Customer reminder sent",
                    description="Delivery recovery reminder persisted.",
                    source="web_chat",
                    details={
                        "conversation_id": str(conversation.id),
                        "message_id": str(message.id),
                        "language": language,
                        "channel": "web_chat",
                    },
                )
            )

            await session.flush()

            logger.info(
                "Reminder persisted | conversation_id=%s",
                conversation.id,
            )

            return {
                "success": True,
                "status": "persisted",
                "conversation_id": str(conversation.id),
                "message_id": str(message.id),
                "language": language,
                "channel": "web_chat",
            }
