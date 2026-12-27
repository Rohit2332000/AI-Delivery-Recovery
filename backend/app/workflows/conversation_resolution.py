
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.recovery_action import RecoveryAction


class ConversationResolutionWorkflow:

    @staticmethod
    def _result(
        success: bool,
        status: str,
        message: str,
        **extra: Any,
    ) -> dict[str, Any]:
        return {
            "success": success,
            "status": status,
            "message": message,
            **extra,
        }

    @staticmethod
    async def _get_conversation(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation | None:
        result = await session.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def _get_latest_action(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> RecoveryAction | None:
        result = await session.execute(
            select(RecoveryAction)
            .where(
                RecoveryAction.conversation_id == conversation_id
            )
            .order_by(RecoveryAction.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def resolve(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        outcome: str,
        reason: str | None = None,
    ) -> dict[str, Any]:

        allowed_outcomes = {
            "recovered",
            "human_handover",
            "no_response",
            "rto",
        }

        if outcome not in allowed_outcomes:
            return self._result(
                False,
                "rejected",
                "Unsupported conversation resolution outcome.",
            )

        try:
            conversation = await self._get_conversation(
                session,
                conversation_id,
            )

            if conversation is None:
                return self._result(
                    False,
                    "rejected",
                    "Conversation was not found.",
                )

            if conversation.status == "resolved":
                return self._result(
                    True,
                    "already_resolved",
                    "Conversation has already been resolved.",
                )

            if conversation.status in ("closed", "cancelled"):
                return self._result(
                    False,
                    "rejected",
                    "Conversation is already closed or cancelled.",
                )

            now = datetime.now(timezone.utc)

            # Successful recovery.
            if outcome == "recovered":
                latest_action = await self._get_latest_action(
                    session,
                    conversation_id,
                )

                if latest_action is None or latest_action.status not in (
                    "booked",
                    "completed",
                ):
                    return self._result(
                        False,
                        "rejected",
                        "A confirmed recovery action is required before resolving the conversation.",
                    )

                conversation.status = "resolved"
                conversation.resolved_at = now
                conversation.ai_paused = True

            # Human handover.
            elif outcome == "human_handover":
                conversation.is_human_handover = True
                conversation.ai_paused = True
                conversation.status = "human_handover"

            # No customer response.
            elif outcome == "no_response":
                conversation.ai_paused = True
                conversation.status = "no_response"

            # RTO resolution.
            elif outcome == "rto":
                latest_action = await self._get_latest_action(
                    session,
                    conversation_id,
                )

                if (
                    latest_action is None
                    or latest_action.action_type != "rto_request"
                    or latest_action.status not in ("booked", "completed")
                ):
                    return self._result(
                        False,
                        "rejected",
                        "A confirmed RTO action is required before resolving the conversation.",
                    )

                conversation.status = "resolved"
                conversation.resolved_at = now
                conversation.ai_paused = True

            await session.commit()

            return self._result(
                True,
                "completed",
                f"Conversation resolution recorded: {outcome}.",
                conversation_id=str(conversation_id),
                outcome=outcome,
                reason=reason,
            )

        except Exception:
            await session.rollback()

            return self._result(
                False,
                "error",
                "Conversation resolution failed.",
            )
