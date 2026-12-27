
from enum import StrEnum


class RecoveryIntent(StrEnum):
    RESCHEDULE = "reschedule"
    ADDRESS_CORRECTION = "address_correction"
    PREPAID_CONVERSION = "prepaid_conversion"
    RTO_REQUEST = "rto_request"
    OPT_OUT = "opt_out"
    ABUSE = "abuse"
    ORDER_NOT_RECOGNIZED = "order_not_recognized"
    UNKNOWN = "unknown"


class RecoveryStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    BOOKED = "booked"
    COMPLETED = "completed"
    FAILED = "failed"
    UNKNOWN = "unknown"


class ConversationStatus(StrEnum):
    ACTIVE = "active"
    RESOLVED = "resolved"
    HANDED_OVER = "handed_over"
    CLOSED = "closed"


class NDRStatus(StrEnum):
    OPEN = "open"
    CONTACTED = "contacted"
    RESOLVED = "resolved"


SUPPORTED_LANGUAGES = ("en", "hi", "hinglish", "ta")

TMS_MAX_REQUESTS = 30
TMS_RATE_LIMIT_WINDOW_SECONDS = 60

NDR_POLL_INTERVAL_SECONDS = 60

MAX_RESCHEDULE_DAYS = 3
RESCHEDULE_BLOCKED_WEEKDAY = 6  # Sunday
