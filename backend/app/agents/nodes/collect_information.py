
import re
from datetime import date, timedelta

from app.agents.state import DeliveryAgentState


REQUIRED_INFORMATION = {
    "reschedule": ["requested_date", "requested_slot"],
    "address_correction": ["new_address"],
    "prepaid_conversion": [],
    "rto_request": [],
    "opt_out": [],
    "order_not_recognized": [],
    "abuse": [],
    "delivery_status": [],
    "cod_not_ready": [],
}


def extract_delivery_date(message: str) -> str | None:
    """Extract relative and explicitly written delivery dates."""

    normalized = message.lower().strip()
    today = date.today()

    date_patterns = {
        r"\b(today|aaj|आज)\b": 0,
        r"\b(tomorrow|kal|कल)\b": 1,
        r"\b(day after tomorrow|parso|परसों)\b": 2,
    }

    for pattern, offset in date_patterns.items():
        if re.search(pattern, normalized):
            return (today + timedelta(days=offset)).isoformat()

    # ISO format: 2026-12-28
    iso_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", normalized)

    if iso_match:
        try:
            return date.fromisoformat(iso_match.group()).isoformat()
        except ValueError:
            return None

    # Formats such as 28 dec, 28 december 2026, Monday 28 Dec.
    month_match = re.search(
        r"\b(\d{1,2})\s+"
        r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
        r"jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|"
        r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"(?:\s+(\d{4}))?\b",
        normalized,
    )

    if month_match:
        day = int(month_match.group(1))
        month_text = month_match.group(2)
        year = int(month_match.group(3)) if month_match.group(3) else today.year

        for fmt in ("%d %b %Y", "%d %B %Y"):
            try:
                parsed = date.fromisoformat(
                    date(
                        year,
                        __import__("datetime").datetime.strptime(
                            month_text.title(),
                            "%b" if len(month_text) == 3 else "%B",
                        ).month,
                        day,
                    ).isoformat()
                )
                return parsed.isoformat()
            except ValueError:
                continue

    return None


def extract_delivery_slot(message: str) -> str | None:
    """Extract the supported delivery time slot."""

    normalized = message.lower().strip()

    slot_patterns = {
        "morning": (
            r"\b(morning|subah)\b",
            r"सुबह",
        ),
        "afternoon": (
            r"\b(afternoon|dopahar)\b",
            r"दोपहर",
            r"\b(?:1[0-7]|[1-9])\s*(?:baje|bajey|pm)\b",
        ),
        "evening": (
            r"\b(evening|shaam)\b",
            r"शाम",
            r"\b(?:6|7|8|9|10|11|12)\s*(?:baje|bajey|pm)\b",
        ),
    }

    for slot, patterns in slot_patterns.items():
        if any(re.search(pattern, normalized) for pattern in patterns):
            return slot

    return None




def extract_address(message: str) -> dict[str, str]:
    """Extract structured address details from a customer message."""

    address = {
        "line1": "",
        "landmark": "",
        "city": "",
        "pincode": "",
    }

    # Extract Indian six-digit pincode.
    pincode_match = re.search(r"\b([1-9][0-9]{5})\b", message)

    if pincode_match:
        address["pincode"] = pincode_match.group(1)

    # Extract address between "address" and "near".
    line_match = re.search(
        r"(?:address\s+(?:to\s+)?|(?:flat|house|h\.?no\.?)\s*)"
        r"(.+?)\s*,?\s*(?=near\b|landmark\b)",
        message,
        re.IGNORECASE,
    )

    if line_match:
        address["line1"] = line_match.group(1).strip(" ,.-")

    # Extract landmark.
    landmark_match = re.search(
        r"(?:near|landmark)\s*[:,-]?\s*(.+?)"
        r"(?=\s*,?\s*(?:city\b|pincode\b|pin\b)|$)",
        message,
        re.IGNORECASE,
    )

    if landmark_match:
        address["landmark"] = landmark_match.group(1).strip(" ,.-")

    # Extract city.
    city_match = re.search(
        r"\bcity\s*[:,-]?\s*([A-Za-z ]+?)"
        r"(?=\s*,?\s*(?:pincode\b|pin\b)|$)",
        message,
        re.IGNORECASE,
    )

    if city_match:
        address["city"] = city_match.group(1).strip(" ,.-")

    return address



async def collect_information(
    state: DeliveryAgentState,
) -> dict:
    """Extract and identify information required for recovery."""

    intent = state.get("intent", "other")
    message = state.get("customer_message", "")

    updates = {}

    if intent == "reschedule":
        if not state.get("requested_date"):
            extracted_date = extract_delivery_date(message)

            if extracted_date:
                updates["requested_date"] = extracted_date

        if not state.get("requested_slot"):
            extracted_slot = extract_delivery_slot(message)

            if extracted_slot:
                updates["requested_slot"] = extracted_slot

    elif intent == "address_correction":
        existing_address = state.get("new_address") or {}

        if not existing_address:
            extracted_address = extract_address(message)

            if any(extracted_address.values()):
                updates["new_address"] = extracted_address

        else:
            updates["new_address"] = existing_address

    # Check existing state together with newly extracted values.
    missing_fields = []

    for field in REQUIRED_INFORMATION.get(intent, []):
        value = updates.get(field, state.get(field))

        if value is None or value == "":
            missing_fields.append(field)

        elif isinstance(value, dict):
            required_address_fields = (
                ["line1", "landmark", "city", "pincode"]
                if field == "new_address"
                else []
            )

            for address_field in required_address_fields:
                if not str(value.get(address_field) or "").strip():
                    missing_fields.append(address_field)

    updates["missing_information"] = missing_fields
    updates["information_complete"] = len(missing_fields) == 0

    return updates
