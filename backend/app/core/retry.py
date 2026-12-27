import random


def get_retry_delay(
    attempt: int,
    retry_after: str | None = None,
) -> float:
    """
    Calculate retry delay.

    Retry-After is preferred when supplied by TMS.
    Otherwise, use exponential backoff with jitter.
    """

    if retry_after:
        try:
            return max(0.0, min(float(retry_after), 60.0))
        except ValueError:
            pass

    base_delay = min(2 ** attempt, 30)

    return base_delay + random.uniform(0, 0.5)


def is_retryable_status(status_code: int) -> bool:
    """Only temporary server failures are retryable here."""

    return status_code in {500, 502, 503, 504}