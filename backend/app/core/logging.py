
import json
import logging
from typing import Any

from app.core.pii_masking import mask_pii


def get_logger(name: str) -> logging.Logger:
    """Return a named application logger."""
    return logging.getLogger(name)


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    **context: Any,
) -> None:
    """
    Log a structured event after masking sensitive information.

    Avoid logging raw request bodies, credentials, or TMS response bodies.
    """
    safe_context = mask_pii(context)

    logger.log(
        level,
        "%s | context=%s",
        event,
        json.dumps(
            safe_context,
            default=str,
            ensure_ascii=False,
        ),
    )


def log_info(
    logger: logging.Logger,
    event: str,
    **context: Any,
) -> None:
    log_event(logger, logging.INFO, event, **context)


def log_warning(
    logger: logging.Logger,
    event: str,
    **context: Any,
) -> None:
    log_event(logger, logging.WARNING, event, **context)


def log_error(
    logger: logging.Logger,
    event: str,
    **context: Any,
) -> None:
    log_event(logger, logging.ERROR, event, **context)
