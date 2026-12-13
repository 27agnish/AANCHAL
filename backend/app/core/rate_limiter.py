"""Bounded in-memory sliding-window rate limiter with trusted proxy support."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import ApiError


def resolve_client_ip(request: Request) -> str:
    """Resolve client IP without trusting spoofable headers from untrusted peers."""
    settings = get_settings()
    peer_ip = request.client.host if request.client else "unknown"
    if peer_ip in settings.trusted_proxies:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return peer_ip


class SlidingWindowRateLimiter:
    """Thread-safe bounded sliding-window rate limiter."""

    def __init__(self, max_keys: int = 10_000) -> None:
        self._lock = threading.Lock()
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._max_keys = max_keys

    def check_and_record(
        self,
        scope: str,
        key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        max_attempts = limit if limit is not None else settings.rate_limit_max_attempts
        window = window_seconds if window_seconds is not None else settings.rate_limit_window_seconds
        bucket_key = f"{scope}:{key.lower()}"
        now = time.monotonic()
        cutoff = now - window

        with self._lock:
            bucket = self._buckets.get(bucket_key)
            if bucket is None:
                if len(self._buckets) >= self._max_keys:
                    self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[bucket_key] = bucket
            else:
                self._buckets.move_to_end(bucket_key)

            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= max_attempts:
                raise ApiError(
                    429,
                    "RATE_LIMIT_EXCEEDED",
                    "Too many requests. Please try again shortly.",
                    {"retryAfterSeconds": window},
                )
            bucket.append(now)

    def reset_all(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()
