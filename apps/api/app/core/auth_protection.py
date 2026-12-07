
import hashlib
import threading
import time

from collections import OrderedDict, deque

from fastapi import HTTPException, status


class InMemoryRateLimiter:
    """
    Process-local sliding-window rate limiter.

    Suitable for development and single-process deployments.
    Production deployments with multiple workers or instances
    should use a shared Redis or PostgreSQL-backed limiter.
    """

    def __init__(self, max_keys: int = 10000):
        self.max_keys = max_keys
        self._attempts = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def _hash_key(key: str) -> str:
        return hashlib.sha256(
            key.encode("utf-8")
        ).hexdigest()

    def enforce(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> None:
        now = time.monotonic()
        hashed_key = self._hash_key(key)

        with self._lock:
            attempts = self._attempts.get(hashed_key)

            if attempts is None:
                attempts = deque()
                self._attempts[hashed_key] = attempts

            while (
                attempts
                and now - attempts[0] >= window_seconds
            ):
                attempts.popleft()

            if len(attempts) >= limit:
                retry_after = max(
                    1,
                    int(
                        window_seconds
                        - (now - attempts[0])
                    ),
                )

                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again later.",
                    headers={
                        "Retry-After": str(retry_after)
                    },
                )

            attempts.append(now)
            self._attempts.move_to_end(hashed_key)

            while len(self._attempts) > self.max_keys:
                self._attempts.popitem(last=False)


auth_rate_limiter = InMemoryRateLimiter()


def get_client_identifier(client_host: str | None) -> str:
    if not client_host:
        return "unknown-client"

    return client_host.strip() or "unknown-client"
