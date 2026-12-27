
import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TMSAPIError, TMSDataError
from app.integrations.tms_client import TMSClient
from app.services.ndr_service import NDRService
from app.services.notification_service import NotificationService


logger = logging.getLogger(__name__)


class PollingService:

    @staticmethod
    def extract_events(response: dict) -> list[dict]:
        """Extract the NDR event collection from a TMS response."""

        for key in ("ndr_events", "data", "results", "items"):
            value = response.get(key)

            if isinstance(value, list):
                return value

            if isinstance(value, dict):
                nested = value.get("items")

                if isinstance(nested, list):
                    return nested

        raise TMSDataError(
            "Could not find an NDR event list in the TMS response."
        )

    @staticmethod
    async def poll_ndrs(
        tms_client: TMSClient,
        session: AsyncSession,
        status: str = "open",
        per_page: int = 50,
    ) -> dict:
        """Fetch, persist and initiate outreach for new NDR events."""

        page = 1
        pages_processed = 0
        total_fetched = 0
        total_created = 0
        total_duplicates = 0
        total_failed = 0
        total_notifications = 0
        total_notification_failures = 0

        start_time = time.perf_counter()

        logger.info("Starting NDR ingestion | status=%s", status)

        while True:
            page_start = time.perf_counter()

            logger.info("Fetching NDR page %s...", page)

            response = await tms_client.get_ndrs(
                status=status,
                page=page,
                per_page=per_page,
            )

            events = PollingService.extract_events(response)

            pages_processed += 1
            total_fetched += len(events)

            page_created = 0
            page_duplicates = 0
            page_failed = 0

            for event in events:
                try:
                    result = await NDRService.ingest_event(
                        session=session,
                        event=event,
                    )

                    if result["created"]:
                        page_created += 1
                        total_created += 1

                        try:
                            notification_result = (
                                await NotificationService.send_initial_message(
                                    session=session,
                                    conversation_id=__import__(
                                        "uuid"
                                    ).UUID(result["conversation_id"]),
                                )
                            )

                            if notification_result.get("success"):
                                total_notifications += 1
                            else:
                                total_notification_failures += 1

                            logger.info(
                                "Polling notification processed | status=%s",
                                notification_result.get("status"),
                            )

                        except Exception as notification_exc:
                            total_notification_failures += 1

                            logger.exception(
                                "Polling notification failed | error_type=%s",
                                type(notification_exc).__name__,
                            )

                    else:
                        page_duplicates += 1
                        total_duplicates += 1

                except TMSDataError:
                    page_failed += 1
                    total_failed += 1

                    logger.warning(
                        "Skipping invalid NDR event on page %s.",
                        page,
                    )

            page_elapsed = time.perf_counter() - page_start

            logger.info(
                "Page %s completed | fetched=%s | created=%s | "
                "duplicates=%s | failed=%s | time=%.2fs",
                page,
                len(events),
                page_created,
                page_duplicates,
                page_failed,
                page_elapsed,
            )

            next_page = response.get("next_page")

            if next_page is None:
                break

            try:
                next_page = int(next_page)
            except (ValueError, TypeError) as exc:
                raise TMSAPIError(
                    "TMS returned an invalid next_page value."
                ) from exc

            if next_page <= page:
                raise TMSAPIError(
                    "TMS pagination did not advance."
                )

            page = next_page

        elapsed = time.perf_counter() - start_time

        result = {
            "status": status,
            "pages_processed": pages_processed,
            "total_fetched": total_fetched,
            "total_created": total_created,
            "total_duplicates": total_duplicates,
            "total_failed": total_failed,
            "total_notifications": total_notifications,
            "total_notification_failures": total_notification_failures,
            "elapsed_seconds": round(elapsed, 2),
        }

        logger.info("NDR ingestion completed | %s", result)

        return result
