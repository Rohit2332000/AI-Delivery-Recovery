from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recovery_action import RecoveryAction
from app.models.shipment_event import ShipmentEvent


class ShipmentEventService:

    @staticmethod
    async def record_recovery_event(
        session: AsyncSession,
        recovery_action: RecoveryAction,
        result: dict[str, Any],
    ) -> ShipmentEvent:
        """Record the persisted outcome of a recovery action."""

        action_id = str(recovery_action.id)
        status = str(result.get("status", recovery_action.status))
        action_type = recovery_action.action_type

        # Avoid creating duplicate timeline events for the same action.
        existing_query = select(ShipmentEvent).where(
            ShipmentEvent.shipment_id == recovery_action.shipment_id,
            ShipmentEvent.details["recovery_action_id"].astext == action_id,
        )

        existing = await session.scalar(existing_query)

        event_type = f"recovery_{status}"

        titles = {
            "booked": "Recovery action booked",
            "completed": "Recovery action completed",
            "processing": "Recovery action processing",
            "unknown": "Recovery outcome uncertain",
            "failed": "Recovery action failed",
            "rejected": "Recovery action rejected",
        }

        title = titles.get(status, "Recovery action updated")

        # Do not expose raw customer data or the full TMS response.
        description = (
            f"{action_type.replace('_', ' ').capitalize()}: "
            f"{result.get('message', 'Recovery action status updated.')}"
        )

        details = {
            "recovery_action_id": action_id,
            "action_type": action_type,
            "status": status,
            "success": result.get("success") is True,
        }

        if existing:
            existing.event_type = event_type
            existing.title = title
            existing.description = description
            existing.details = details
            existing.source = "tms" if status in {"booked", "completed"} else "system"

            await session.commit()
            await session.refresh(existing)
            return existing

        event = ShipmentEvent(
            shipment_id=recovery_action.shipment_id,
            event_type=event_type,
            title=title,
            description=description,
            source=(
                "tms"
                if status in {"booked", "completed"}
                else "system"
            ),
            details=details,
        )

        session.add(event)
        await session.commit()
        await session.refresh(event)

        return event