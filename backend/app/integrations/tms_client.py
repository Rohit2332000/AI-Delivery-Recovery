import asyncio
import logging
from typing import Any

import httpx

from app.config import settings
from app.core.exceptions import (
    TMSAPIError,
    TMSAuthenticationError,
    TMSRateLimitError,
)
from app.core.rate_limiter import AsyncRateLimiter
from app.core.retry import get_retry_delay, is_retryable_status


logger = logging.getLogger(__name__)


class TMSClient:
    def __init__(self, api_key: str | None = None):
        self.base_url = settings.TMS_BASE_URL.rstrip("/")
        self.api_key = api_key or settings.TMS_API_KEY
        if not self.api_key:
            raise ValueError("TMS_API_KEY is not configured.")

        self.timeout = httpx.Timeout(20.0, connect=10.0)

        self.rate_limiter = AsyncRateLimiter(
            max_requests=30,
            period_seconds=60,
        )

        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    async def _request(
        self,
        method: str,
        endpoint: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """
        Execute a TMS request.

        GET requests receive bounded retries for temporary failures.
        Write requests are never automatically retried.
        """

        method = method.upper()
        is_read_request = method == "GET"

        headers = {}

        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        max_attempts = 4 if is_read_request else 1

        for attempt in range(max_attempts):
            await self.rate_limiter.acquire()

            try:
                response = await self.client.request(
                    method=method,
                    url=endpoint,
                    params=params,
                    json=json,
                    headers=headers,
                )

            except httpx.RequestError as exc:
                if is_read_request and attempt < max_attempts - 1:
                    await asyncio.sleep(get_retry_delay(attempt))
                    continue

                # For writes, the remote server may have processed the
                # request even if the client did not receive a response.
                raise TMSAPIError(
                    f"TMS transport error; outcome may be unknown: "
                    f"{type(exc).__name__}"
                ) from exc

            if response.status_code in {401, 403}:
                raise TMSAuthenticationError(
                    "TMS authentication failed. Check the API key."
                )

            if response.status_code == 429:
                if is_read_request and attempt < max_attempts - 1:
                    delay = get_retry_delay(
                        attempt,
                        response.headers.get("Retry-After"),
                    )
                    await asyncio.sleep(delay)
                    continue

                raise TMSRateLimitError(
                    "TMS rate limit exceeded. Retry later."
                )

            if (
                is_read_request
                and is_retryable_status(response.status_code)
                and attempt < max_attempts - 1
            ):
                await asyncio.sleep(get_retry_delay(attempt))
                continue

            if not response.is_success:
                # Do not include the response body in logs or exception
                # messages; it may contain customer information.
                raise TMSAPIError(
                    f"TMS returned HTTP {response.status_code}.",
                    status_code=response.status_code,
                )

            if response.status_code == 204:
                return None

            try:
                return response.json()
            except ValueError as exc:
                raise TMSAPIError(
                    "TMS returned an invalid JSON response.",
                    status_code=response.status_code,
                ) from exc

        raise TMSAPIError("TMS request failed after retries.")

    async def get_ndrs(
        self,
        status: str = "open",
        page: int = 1,
        per_page: int = 50,
    ) -> dict:
        """Fetch one page of NDR events."""

        if status not in {"open", "closed"}:
            raise ValueError("NDR status must be open or closed.")

        if page < 1:
            raise ValueError("Page must be greater than zero.")

        if not 1 <= per_page <= 50:
            raise ValueError("per_page must be between 1 and 50.")

        result = await self._request(
            "GET",
            "/v1/ndr",
            params={
                "status": status,
                "page": page,
                "per_page": per_page,
            },
        )

        if not isinstance(result, dict):
            raise TMSAPIError("Unexpected NDR response format.")

        return result

    async def get_ndr_by_awb(self, awb: str) -> dict:
        """Fetch NDR information for a particular AWB."""

        return await self._request(
            "GET",
            "/v1/ndr",
            params={"awb": awb},
        )

    async def get_shipment(self, awb: str) -> dict:
        """Fetch shipment details."""

        return await self._request(
            "GET",
            f"/v1/shipments/{awb}",
        )


    async def reconcile_reattempt(
        self,
        awb: str,
        requested_date: str,
        requested_slot: str,
    ) -> dict:
        """
        Reconcile an uncertain reattempt using TMS shipment data.

        Never submits a new booking.
        Only confirms an exact date-and-slot match.
        """

        shipment = await self.get_shipment(awb)

        if not isinstance(shipment, dict):
            return {
                "status": "unknown",
                "confirmed": False,
                "reason": "Invalid TMS shipment response.",
            }

        next_attempt = shipment.get("next_attempt")

        if isinstance(next_attempt, dict):
            booked_date = str(
                next_attempt.get("date", "")
            )[:10]

            booked_slot = next_attempt.get("slot")

            if (
                booked_date == requested_date
                and booked_slot == requested_slot
            ):
                return {
                    "status": "booked",
                    "confirmed": True,
                    "next_attempt": next_attempt,
                }

            # Another booking exists, but it does not match
            # the requested date and slot.
            return {
                "status": "conflict",
                "confirmed": False,
                "reason": "A different reattempt is already scheduled.",
                "next_attempt": next_attempt,
            }

        # The current TMS timeline does not expose a verified
        # reattempt booking event. Do not infer failure from absence.
        return {
            "status": "unknown",
            "confirmed": False,
            "reason": (
                "TMS does not provide sufficient evidence "
                "to confirm or reject the previous booking."
            ),
        }

    async def check_pincode(self, pincode: str) -> dict:
        """Check whether a delivery pincode is serviceable."""

        if not pincode.isdigit() or len(pincode) != 6:
            raise ValueError("A valid six-digit pincode is required.")

        return await self._request(
            "GET",
            f"/v1/pincodes/{pincode}",
        )

    async def create_reattempt(
        self,
        awb: str,
        date: str,
        slot: str,
        note: str,
        idempotency_key: str,
    ) -> dict:
        """Schedule a delivery reattempt."""

        if slot not in {"morning", "afternoon", "evening"}:
            raise ValueError("Invalid delivery slot.")

        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            json={
                "date": date,
                "slot": slot,
                "note": note,
            },
            idempotency_key=idempotency_key,
        )

    async def update_address(
        self,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> dict:
        """Update the shipment delivery address."""

        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/address",
            json={
                "line1": line1,
                "landmark": landmark,
                "city": city,
                "pincode": pincode,
            },
            idempotency_key=idempotency_key,
        )

    async def convert_to_prepaid(
        self,
        awb: str,
        idempotency_key: str,
    ) -> dict:
        """Convert shipment payment mode to prepaid."""

        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            json={"mode": "prepaid"},
            idempotency_key=idempotency_key,
        )

    async def mark_rto(
        self,
        awb: str,
        reason: str,
        idempotency_key: str,
    ) -> dict:
        """Request return to origin."""

        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            json={"reason": reason},
            idempotency_key=idempotency_key,
        )

    async def opt_out(
        self,
        awb: str,
        idempotency_key: str,
    ) -> dict:
        """Register customer opt-out with TMS."""

        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            json={},
            idempotency_key=idempotency_key,
        )

    async def register_webhook(self, webhook_url: str) -> dict:
        """Register the NDR webhook endpoint with the TMS."""

        if not webhook_url.startswith("https://"):
            raise ValueError("Webhook URL must use HTTPS.")

        result = await self._request(
            "POST",
            "/v1/webhooks",
            json={
                "url": webhook_url,
            },
        )

        if not isinstance(result, dict):
            raise TMSAPIError(
                "Unexpected webhook registration response."
            )

        return result

async def register_webhook(self, webhook_url: str) -> dict:
    """Register the NDR-created webhook with TMS."""

    if not webhook_url.startswith("https://"):
        raise ValueError("Webhook URL must use HTTPS.")

    result = await self._request(
        "POST",
        "/v1/webhooks",
        json={"url": webhook_url},
    )

    if not isinstance(result, dict):
        raise TMSAPIError("Unexpected webhook registration response.")

    return result
