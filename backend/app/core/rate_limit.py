"""A small brake on public endpoints. Kept in memory: the server runs as one process."""
from collections import deque
import time

from fastapi import Request

from app.core.exceptions import AppError

_calls: dict[tuple[str, str], deque[float]] = {}


def reset() -> None:
    _calls.clear()


def limit(name: str, per_minute: int):
    async def dependency(request: Request) -> None:
        now, key = time.monotonic(), (name, request.client.host if request.client else "")
        if len(_calls) > 10_000:
            for old in [k for k, v in _calls.items() if not v or now - v[-1] > 60]:
                del _calls[old]
        calls = _calls.setdefault(key, deque())
        while calls and now - calls[0] > 60:
            calls.popleft()
        if len(calls) >= per_minute:
            raise AppError(429, "TOO_MANY_REQUESTS", "Too many attempts. Wait a minute and try again.")
        calls.append(now)

    return dependency
