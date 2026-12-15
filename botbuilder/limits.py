"""Per-visitor rate limits (in memory: run one server process, or move this to Redis)."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from . import config

# name: [(max requests, per seconds), ...]
RULES = {
    "create": [(5, 3600)],
    "ask": [(12, 60), (150, 86400)],
    "tts": [(40, 60), (600, 86400)],
    "stt": [(12, 60), (120, 86400)],
    "event": [(120, 60)],
    "lead": [(10, 3600)],
    "owner": [(60, 60)],
}
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def ip(request: Request) -> str:
    if config.TRUST_PROXY:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def check(request: Request, name: str) -> None:
    now = time.time()
    q = _hits[(name, ip(request))]
    longest = max(s for _, s in RULES[name])
    while q and now - q[0] > longest:
        q.popleft()
    for n, secs in RULES[name]:
        if sum(1 for t in q if now - t <= secs) >= n:
            raise HTTPException(429, "Too many requests. Please wait a moment.")
    q.append(now)


def reset() -> None:
    _hits.clear()
