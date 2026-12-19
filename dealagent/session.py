"""Short-lived session links. Bubble asks for one (with the shared API key) for the store whose
staff member is signed in; the panel then acts for that store only. Nothing is stored: the link
carries the store and an expiry, signed with SESSION_SECRET."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from . import config


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sig(body: str) -> str:
    return _b64(hmac.new(config.SESSION_SECRET.encode(), body.encode(), hashlib.sha256).digest())


def mint(store_id: str, store_name: str, tz: str, user: str = "", kind: str = "store") -> tuple[str, int]:
    """kind is "store" (deals and events) or "brand" (featured products); s is the store's or brand's id."""
    exp = int(time.time() + config.SESSION_HOURS * 3600)
    body = _b64(json.dumps({"s": store_id, "n": store_name, "z": tz, "u": user, "k": kind, "e": exp}, separators=(",", ":")).encode())
    return f"{body}.{_sig(body)}", exp


def read(token: str | None) -> dict | None:
    """The session's {s, n, z, u, k, e}, or None if the link is forged or expired."""
    if not token or token.count(".") != 1 or not config.SESSION_SECRET:
        return None
    body, sig = token.split(".")
    if not hmac.compare_digest(sig, _sig(body)):
        return None
    try:
        data = json.loads(_unb64(body))
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("e", 0) > time.time() else None
