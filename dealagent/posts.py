"""The shape of a deal or event post, checked on the server whatever Claude or the panel sends,
and the fields Bubble's backend workflow receives."""
from __future__ import annotations

import base64
import binascii
import datetime as dt
import hashlib
import json
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

KINDS = ("deal", "event")
# The categories shoppers filter by on DispoHype. A post can have several ("Flower" and "In-store deal").
CATEGORIES = ("Flower", "Concentrates", "Pre-rolls", "In-store deal", "Online deal", "Raffles", "Gift card")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_POSTS = 6
ASKING = ("deal", "categories", "description", "fine_print", "end_date")
MAX_DAYS_AHEAD = 400
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
IMAGE_MAX_BYTES = 2_000_000          # the panel shrinks photos to about 200 KB; this is the hard stop
_IMAGE = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")
_MAGIC = {"jpeg": (b"\xff\xd8\xff",), "png": (b"\x89PNG\r\n\x1a\n",), "webp": (b"RIFF",)}
LIMITS = {"title": 70, "description": 400, "brand": 60, "discount": 60, "fine_print": 300}

# JSON schema for Claude's structured output: every field required, "" when unknown.
POST_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": list(KINDS)},
        "title": {"type": "string", "description": "Short headline shoppers see, e.g. '20% off all Stiiizy pods'"},
        "description": {"type": "string", "description": "One or two plain sentences; '' if the title says it all"},
        "brand": {"type": "string"},
        "categories": {"type": "array", "items": {"type": "string", "enum": list(CATEGORIES)},
                       "description": "Every category that fits; empty if none does"},
        "discount": {"type": "string", "description": "The offer in a few words: '20% off', '$25 eighths', 'BOGO 50%'; '' for most events"},
        "start_date": {"type": "string", "description": "YYYY-MM-DD"},
        "end_date": {"type": "string", "description": "YYYY-MM-DD, same as start_date for a one-day post"},
        "repeat_days": {"type": "array", "items": {"type": "string", "enum": list(DAYS)},
                        "description": "Weekdays it runs between the dates; empty means every day"},
        "start_time": {"type": "string", "description": "HH:MM 24-hour, or '' for all day / store hours"},
        "end_time": {"type": "string", "description": "HH:MM 24-hour, or ''"},
        "fine_print": {"type": "string", "description": "Limits and conditions the staff member said, e.g. 'limit 2 per customer'"},
        "compliance_flags": {"type": "array", "items": {"type": "string"},
                             "description": "Plain-language problems with the wording; empty if none"},
    },
    "required": ["kind", "title", "description", "brand", "categories", "discount", "start_date", "end_date",
                 "repeat_days", "start_time", "end_time", "fine_print", "compliance_flags"],
    "additionalProperties": False,
}

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["draft", "publish", "cancel"]},
        "asking": {"type": "string", "enum": ["", "deal", "categories", "description", "fine_print", "end_date"],
                   "description": "The detail your question in 'say' asks for; '' when you aren't asking for one"},
        "say": {"type": "string", "description": "What the agent says back: one to three short spoken sentences"},
        "posts": {"type": "array", "items": POST_SCHEMA},
    },
    "required": ["action", "asking", "say", "posts"],
    "additionalProperties": False,
}


def tz(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "")
    except (ZoneInfoNotFoundError, ValueError):
        from . import config
        return ZoneInfo(config.DEFAULT_TZ)


def _date(s) -> dt.date | None:
    if not isinstance(s, str) or not _DATE.match(s):
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def clean(p, today: dt.date) -> tuple[dict | None, str | None]:
    """(post, None) if it can be published, else (None, why). Trims text; never invents values."""
    if not isinstance(p, dict):
        return None, "not a post"
    out: dict = {}
    out["kind"] = p.get("kind") if p.get("kind") in KINDS else None
    if not out["kind"]:
        return None, "say whether it's a deal or an event"
    for k, n in LIMITS.items():
        v = p.get(k, "")
        out[k] = re.sub(r"\s+", " ", v).strip()[:n] if isinstance(v, str) else ""
    if not out["title"]:
        return None, "it needs a title"
    cats = p.get("categories") or []
    out["categories"] = [c for c in CATEGORIES if isinstance(cats, list) and c in cats]
    days = p.get("repeat_days") or []
    out["repeat_days"] = [d for d in DAYS if isinstance(days, list) and d in days]
    start, end = _date(p.get("start_date")), _date(p.get("end_date") or p.get("start_date"))
    if not start or not end:
        return None, f"“{out['title']}” needs dates"
    if end < start:
        return None, f"“{out['title']}” ends before it starts"
    if end < today:
        return None, f"“{out['title']}” has already ended"
    if (end - today).days > MAX_DAYS_AHEAD:
        return None, f"“{out['title']}” runs too far ahead"
    out["start_date"], out["end_date"] = start.isoformat(), end.isoformat()
    for k in ("start_time", "end_time"):
        v = p.get(k, "")
        out[k] = v if isinstance(v, str) and _TIME.match(v) else ""
    if out["start_time"] and out["end_time"] and start == end and out["end_time"] <= out["start_time"]:
        return None, f"“{out['title']}” ends before it starts"
    out["image"] = image(p.get("image"))
    flags = p.get("compliance_flags") or []
    out["compliance_flags"] = [str(f).strip()[:200] for f in flags if isinstance(f, str) and f.strip()][:5] \
        if isinstance(flags, list) else []
    return out, None


def image(v) -> str:
    """The feature photo as a data URL if it really is a JPEG, PNG or WebP of a sane size, else ""."""
    m = _IMAGE.match(v) if isinstance(v, str) and len(v) < IMAGE_MAX_BYTES * 4 // 3 + 40 else None
    if not m:
        return ""
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except (binascii.Error, ValueError):
        return ""
    if not raw or len(raw) > IMAGE_MAX_BYTES or not raw.startswith(_MAGIC[m.group(1)]):
        return ""
    return v


def key(store_id: str, post: dict) -> str:
    """Same store + same post content = same key, so a repeat send is not a second post."""
    body = {k: post[k] for k in sorted(post) if k not in ("compliance_flags", "image")}
    body["image"] = hashlib.sha256(post.get("image", "").encode()).hexdigest() if post.get("image") else ""
    return hashlib.sha256(f"{store_id}\n{json.dumps(body, sort_keys=True)}".encode()).hexdigest()[:32]


def for_bubble(post: dict, store_id: str, zone: str, transcript: str, post_key: str) -> dict:
    """The body sent to Bubble's backend workflow. Dates are full timestamps in the store's time zone."""
    z = tz(zone)
    s_time = dt.time.fromisoformat(post["start_time"]) if post["start_time"] else dt.time(0, 0)
    e_time = dt.time.fromisoformat(post["end_time"]) if post["end_time"] else dt.time(23, 59)
    starts = dt.datetime.combine(dt.date.fromisoformat(post["start_date"]), s_time, z)
    ends = dt.datetime.combine(dt.date.fromisoformat(post["end_date"]), e_time, z)
    out = {
        "store": store_id,
        "kind": post["kind"],
        "title": post["title"],
        "description": post["description"],
        "brand": post["brand"],
        "categories": ",".join(post["categories"]),
        "discount": post["discount"],
        "starts_at": starts.isoformat(),
        "ends_at": ends.isoformat(),
        "repeat_days": ",".join(post["repeat_days"]),
        "start_time": post["start_time"],
        "end_time": post["end_time"],
        "fine_print": post["fine_print"],
        "needs_review": bool(post["compliance_flags"]),
        "review_notes": " | ".join(post["compliance_flags"]),
        "transcript": transcript[:2000],
        "agent_key": post_key,
    }
    if post.get("image"):            # Bubble takes a file as {filename, contents (base64), private}
        kind, b64 = _IMAGE.match(post["image"]).groups()
        out["image"] = {"filename": f"deal-{post_key[:12]}.{'jpg' if kind == 'jpeg' else kind}", "contents": b64, "private": False}
    return out


def shape(p) -> dict | None:
    """Coerce a draft into the post shape without judging it, so the panel can show and edit it."""
    if not isinstance(p, dict):
        return None
    out = {}
    for k, spec in POST_SCHEMA["properties"].items():
        v = p.get(k)
        if spec["type"] == "array":
            out[k] = [str(x)[:200] for x in v][:7] if isinstance(v, list) else []
        else:
            out[k] = str(v)[:LIMITS.get(k, 20)] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
    if out["kind"] not in KINDS:
        out["kind"] = "deal"
    return out
