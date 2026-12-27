
import re
from datetime import date, timedelta
from typing import Any

from app.utils.constants import MAX_RESCHEDULE_DAYS, RESCHEDULE_BLOCKED_WEEKDAY


class ValidationService:
    """Reusable validation for delivery recovery requests."""

    ALLOWED_SLOTS = {"morning", "afternoon", "evening"}

    @staticmethod
    def validate_reattempt_date(
        value: Any,
        today: date | None = None,
    ) -> str | None:
        if not value:
            return "Delivery date is required."

        try:
            requested_date = date.fromisoformat(str(value))
        except (TypeError, ValueError):
            return "Invalid date format. Use YYYY-MM-DD."

        current_date = today or date.today()
        latest_date = current_date + timedelta(
            days=MAX_RESCHEDULE_DAYS
        )

        if requested_date < current_date:
            return "Delivery date cannot be in the past."

        if requested_date > latest_date:
            return (
                f"Delivery can only be scheduled within "
                f"the next {MAX_RESCHEDULE_DAYS} days."
            )

        if requested_date.weekday() == RESCHEDULE_BLOCKED_WEEKDAY:
            return "Delivery cannot be scheduled on Sunday."

        return None

    @staticmethod
    def validate_address(address: Any) -> list[str]:
        errors = []

        if not isinstance(address, dict):
            return ["A valid address is required."]

        if not str(address.get("line1") or "").strip():
            errors.append("House number and address are required.")

        if not str(address.get("landmark") or "").strip():
            errors.append("A nearby landmark is required.")

        if not str(address.get("city") or "").strip():
            errors.append("City is required.")

        pincode = str(address.get("pincode") or "").strip()

        if not re.fullmatch(r"[1-9][0-9]{5}", pincode):
            errors.append(
                "A valid 6-digit Indian pincode is required."
            )

        return errors

    @classmethod
    def validate_delivery_slot(cls, slot: Any) -> str | None:
        normalized = str(slot or "").strip().lower()

        if normalized not in cls.ALLOWED_SLOTS:
            return "Choose morning, afternoon, or evening."

        return None

    @classmethod
    def validate_reschedule(
        cls,
        requested_date: Any,
        requested_slot: Any,
        today: date | None = None,
    ) -> list[str]:
        errors = []

        date_error = cls.validate_reattempt_date(
            requested_date,
            today=today,
        )

        if date_error:
            errors.append(date_error)

        slot_error = cls.validate_delivery_slot(requested_slot)

        if slot_error:
            errors.append(slot_error)

        return errors
