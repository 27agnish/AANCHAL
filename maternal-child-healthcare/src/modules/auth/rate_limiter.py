"""Thread-safe in-memory sliding-window rate limiter for login and OTP endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from src.shared.config import get_settings
from src.shared.responses import ApiError


class InMemoryRateLimiter:
    """Tracks failed or sensitive attempts over a rolling time window."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, window_seconds: int, now: float) -> deque[float]:
        bucket = self._buckets[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        return bucket

    def assert_allowed(self, scope: str, identifier: str) -> None:
        """Raise 429 TOO_MANY_ATTEMPTS if key exceeded limit in current window."""
        settings = get_settings()
        max_attempts = settings.RATE_LIMIT_MAX_ATTEMPTS
        window_seconds = settings.RATE_LIMIT_WINDOW_SECONDS
        bucket_key = f"{scope}:{identifier.lower()}"
        now = time.monotonic()

        with self._lock:
            bucket = self._prune(bucket_key, window_seconds, now)
            if len(bucket) >= max_attempts:
                raise ApiError(
                    429,
                    "TOO_MANY_ATTEMPTS",
                    "Too many attempts. Please wait 15 minutes before trying again.",
                    {"retryAfterSeconds": window_seconds},
                )

    def record_attempt(self, scope: str, identifier: str) -> None:
        """Record a failed or rate-limited attempt."""
        settings = get_settings()
        bucket_key = f"{scope}:{identifier.lower()}"
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(bucket_key, settings.RATE_LIMIT_WINDOW_SECONDS, now)
            bucket.append(now)

    def clear(self, scope: str, identifier: str) -> None:
        """Clear attempts after a successful authentication."""
        bucket_key = f"{scope}:{identifier.lower()}"
        with self._lock:
            self._buckets.pop(bucket_key, None)

    def reset_all(self) -> None:
        """Clear all rate-limit buckets (used in test isolation)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()
