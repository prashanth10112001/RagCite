import asyncio
import math
from collections import deque
from time import monotonic


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int):

        super().__init__("Rate limit exceeded")

        self.retry_after = retry_after


class SlidingWindowRateLimiter:
    def __init__(
        self,
        max_keys: int = 10000,
        window_seconds: float = 60,
    ):

        self.max_keys = max_keys
        self.window_seconds = window_seconds

        self._requests: dict[
            str,
            deque[float],
        ] = {}

        self._lock = asyncio.Lock()

        self._last_cleanup = monotonic()

    def _prune(
        self,
        timestamps: deque[float],
        now: float,
    ) -> None:

        cutoff = now - self.window_seconds

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

    def _cleanup(self, now: float) -> None:

        expired_keys = []

        for key, timestamps in self._requests.items():
            self._prune(
                timestamps,
                now,
            )

            if not timestamps:
                expired_keys.append(key)

        for key in expired_keys:
            del self._requests[key]

        self._last_cleanup = now

    async def check(
        self,
        key: str,
        limit: int,
    ) -> None:

        async with self._lock:
            now = monotonic()

            if now - self._last_cleanup >= self.window_seconds:
                self._cleanup(now)

            if key not in self._requests:
                if len(self._requests) >= self.max_keys:
                    self._cleanup(now)

                if len(self._requests) >= self.max_keys:
                    raise RateLimitExceeded(retry_after=math.ceil(self.window_seconds))

                self._requests[key] = deque()

            timestamps = self._requests[key]

            self._prune(
                timestamps,
                now,
            )

            if len(timestamps) >= limit:
                retry_after = math.ceil(timestamps[0] + self.window_seconds - now)

                raise RateLimitExceeded(
                    retry_after=max(
                        1,
                        retry_after,
                    )
                )

            timestamps.append(now)
