"""In-process limiter for failed logins.

It keeps counters in memory, so each API process counts separately and a restart clears
them. That is enough to stop password guessing against a single deployment; behind several
replicas, put a shared limiter (e.g. at the reverse proxy or in Redis) in front as well.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class LoginRateLimiter:
    def __init__(self, max_failures: int, max_failures_per_ip: int, window_seconds: int):
        self.max_failures = max_failures
        self.max_failures_per_ip = max_failures_per_ip
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        entries = self._failures[key]
        while entries and now - entries[0] >= self.window_seconds:
            entries.popleft()
        if not entries:
            self._failures.pop(key, None)
        return entries

    def retry_after(self, email: str, client_ip: str | None) -> int:
        """Seconds until this email/IP may try again, or 0 if it is not blocked."""
        now = time.monotonic()
        waits = [0.0]
        with self._lock:
            for key, limit in self._keys(email, client_ip):
                entries = self._prune(key, now)
                if len(entries) >= limit:
                    waits.append(entries[0] + self.window_seconds - now)
        return max(0, int(max(waits) + 0.999))

    def record_failure(self, email: str, client_ip: str | None) -> None:
        now = time.monotonic()
        with self._lock:
            for key, _ in self._keys(email, client_ip):
                self._prune(key, now)
                self._failures[key].append(now)

    def reset(self, email: str) -> None:
        with self._lock:
            self._failures.pop(f"email:{email}", None)

    def _keys(self, email: str, client_ip: str | None) -> list[tuple[str, int]]:
        keys = [(f"email:{email}", self.max_failures)]
        if client_ip:
            keys.append((f"ip:{client_ip}", self.max_failures_per_ip))
        return keys
