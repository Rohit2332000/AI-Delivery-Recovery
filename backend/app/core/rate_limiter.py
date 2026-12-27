import asyncio
import time
from collections import deque


class AsyncRateLimiter:
    def __init__(
        self,
        max_requests: int = 30,
        period_seconds: float = 60.0,
    ):
        self.max_requests = max_requests
        self.period_seconds = period_seconds

        self._timestamps = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait until a request can safely be made."""

        while True:
            async with self._lock:
                now = time.monotonic()

                while (
                    self._timestamps
                    and now - self._timestamps[0] >= self.period_seconds
                ):
                    self._timestamps.popleft()

                if len(self._timestamps) < self.max_requests:
                    self._timestamps.append(now)
                    return

                wait_time = (
                    self.period_seconds
                    - (now - self._timestamps[0])
                )

            await asyncio.sleep(max(wait_time, 0.05))