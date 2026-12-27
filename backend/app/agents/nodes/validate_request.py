
import re
from datetime import date, timedelta
from typing import Any

from app.agents.state import DeliveryAgentState


ALLOWED_SLOTS = {"morning", "afternoon", "evening"}


def validate_reattempt_date(value: Any) -> str | None:
    if not value:
        return "Delivery date is required."

    try:
        requested_date = date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return "Invalid date format. Use YYYY-MM-DD."

    today = date.today()
    latest_date = today + timedelta(days=3)

    if requested_date < today:
        return "Delivery date cannot be in the past."

    if requested_date > latest_date:
        return "Delivery can only be scheduled within the next 3 days."

    if requested_date.weekday() == 6:
        return "Delivery cannot be scheduled on Sunday."

    return None


def validate_address(address: dict) -> list[str]:
    errors = []

    if not isinstance(address, dict):
        return ["A valid address is required."]

    if not address.get("line1"):
        errors.append("House number and address are required.")

    if not address.get("landmark"):
        errors.append("A nearby landmark is required.")

    if not address.get("city"):
        errors.append("City is required.")

    pincode = str(address.get("pincode") or "").strip()

    if not re.fullmatch(r"[1-9][0-9]{5}", pincode):
        errors.append("A valid 6-digit Indian pincode is required.")

    return errors


async def validate_request(
    state: DeliveryAgentState,
) -> dict:
    """Validate recovery requests before execution."""

    intent = state.get("intent", "other")
    errors = []

    if intent == "reschedule":
        date_error = validate_reattempt_date(
            state.get("requested_date")
        )

        if date_error:
            errors.append(date_error)

        slot = str(state.get("requested_slot") or "").lower().strip()

        if slot not in ALLOWED_SLOTS:
            errors.append(
                "Choose morning, afternoon, or evening."
            )

    elif intent == "address_correction":
        errors.extend(
            validate_address(state.get("new_address") or {})
        )

    elif intent == "prepaid_conversion":
        if not state.get("awb"):
            errors.append("Shipment AWB is required.")

    elif intent in {"rto_request", "opt_out"}:
        if not state.get("awb"):
            errors.append("Shipment AWB is required.")

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors,
    }
