
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.conversation import Conversation
from app.models.operator import Operator


class HumanHandoverService:

    @staticmethod
    async def _find_available_operator(
        session: AsyncSession,
    ) -> Operator | None:
        active_assignments = (
            select(
                Conversation.assigned_operator_id.label("operator_id"),
                func.count(Conversation.id).label("assignment_count"),
            )
            .where(
                Conversation.assigned_operator_id.is_not(None),
                Conversation.status.in_(
                    ["active", "human_handover", "no_response"]
                ),
            )
            .group_by(Conversation.assigned_operator_id)
            .subquery()
        )

        result = await session.execute(
            select(Operator)
            .outerjoin(
                active_assignments,
                Operator.id == active_assignments.c.operator_id,
            )
            .where(
                Operator.is_active.is_(True),
                Operator.role == "operator",
            )
            .order_by(
                func.coalesce(
                    active_assignments.c.assignment_count,
                    0,
                ).asc(),
                Operator.created_at.asc(),
                Operator.id.asc(),
            )
            .limit(1)
            .with_for_update(skip_locked=True, of=Operator)
        )

        return result.scalar_one_or_none()

    async def handover(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        reason: str,
    ) -> dict[str, Any]:

        if not reason or not reason.strip():
            return {
                "success": False,
                "status": "rejected",
                "message": "A handover reason is required.",
            }

        try:
            result = await session.execute(
                select(Conversation)
                .where(Conversation.id == conversation_id)
                .with_for_update()
            )
            conversation = result.scalar_one_or_none()

            if conversation is None:
                return {
                    "success": False,
                    "status": "rejected",
                    "message": "Conversation was not found.",
                }

            if conversation.status in ("resolved", "closed", "cancelled"):
                return {
                    "success": False,
                    "status": "rejected",
                    "message": "Conversation is already closed.",
                }

            # Idempotent behavior: do not assign another operator.
            if (
                conversation.is_human_handover
                and conversation.assigned_operator_id is not None
            ):
                return {
                    "success": True,
                    "status": "already_assigned",
                    "message": "Conversation is already assigned to an operator.",
                    "operator_id": str(
                        conversation.assigned_operator_id
                    ),
                }

            operator = await self._find_available_operator(session)

            if operator is None:
                conversation.is_human_handover = True
                conversation.ai_paused = True
                conversation.status = "human_handover"

                session.add(
                    AuditLog(
                        entity_type="conversation",
                        entity_id=conversation.id,
                        action="human_handover_unassigned",
                        description=reason.strip(),
                        details={
                            "assignment_status": "pending",
                        },
                    )
                )

                await session.commit()

                return {
                    "success": True,
                    "status": "pending_assignment",
                    "message": "AI paused. No active operator is currently available.",
                }

            conversation.is_human_handover = True
            conversation.ai_paused = True
            conversation.status = "human_handover"
            conversation.assigned_operator_id = operator.id

            session.add(
                AuditLog(
                    operator_id=operator.id,
                    entity_type="conversation",
                    entity_id=conversation.id,
                    action="human_handover_assigned",
                    description=reason.strip(),
                    details={
                        "assignment_status": "assigned",
                    },
                )
            )

            await session.commit()

            return {
                "success": True,
                "status": "assigned",
                "message": "Conversation successfully assigned to a human operator.",
                "operator_id": str(operator.id),
            }

        except Exception:
            await session.rollback()

            return {
                "success": False,
                "status": "error",
                "message": "Human handover failed.",
            }
