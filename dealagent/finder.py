"""The shopper version: someone asks for deals ("flower deals in Albuquerque", "pre-rolls near me"),
Claude turns that into search filters, and this module finds the matching live deals.

Filters are plain data, so the panel can change them (tap a chip off) and search again without Claude."""
from __future__ import annotations

import datetime as dt
import math
import re

from .posts import CATEGORIES

WHEN = ("", "today", "tomorrow", "this_weekend")
KINDS = ("", "deal", "event")
ASKING = ("", "location")
MAX_RESULTS = 60

FILTER_SCHEMA = {
    "type": "object",
    "properties": {
        "categories": {"type": "array", "items": {"type": "string", "enum": list(CATEGORIES)},
                       "description": "Deal categories they asked for; empty for any"},
        "keywords": {"type": "array", "items": {"type": "string"},
                     "description": "Product words to match in titles, e.g. 'edibles', 'gummies', 'vape', 'eighth', a brand or strain; empty for any"},
        "city": {"type": "string", "description": "A New Mexico city they named, spelled properly ('Albuquerque'); '' for any"},
        "near_me": {"type": "boolean", "description": "They asked for deals near them / close by / around here"},
        "radius_miles": {"type": "integer", "description": "Distance limit for near_me if they gave one, else 0"},
        "store": {"type": "string", "description": "A dispensary they named; '' for any"},
        "kind": {"type": "string", "enum": list(KINDS), "description": "'event' for events, pop-ups, raffles at a time; 'deal' for deals only; '' for both"},
        "when": {"type": "string", "enum": list(WHEN), "description": "When they want to use it; '' for any time"},
    },
    "required": ["categories", "keywords", "city", "near_me", "radius_miles", "store", "kind", "when"],
    "additionalProperties": False,
}

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "say": {"type": "string", "description": "One short spoken sentence: what you're showing, or a quick question"},
        "asking": {"type": "string", "enum": list(ASKING), "description": "'location' if you need to know where they are; else ''"},
        "filters": FILTER_SCHEMA,
    },
    "required": ["say", "asking", "filters"],
    "additionalProperties": False,
}

EMPTY = {"categories": [], "keywords": [], "city": "", "near_me": False, "radius_miles": 0, "store": "", "kind": "", "when": ""}


def clean_filters(f) -> dict:
    """Whatever came in (Claude or a tapped chip), as a safe filters dict."""
    f = f if isinstance(f, dict) else {}
    s = lambda k, n: re.sub(r"\s+", " ", f.get(k) if isinstance(f.get(k), str) else "").strip()[:n]
    cats = f.get("categories") if isinstance(f.get("categories"), list) else []
    words = f.get("keywords") if isinstance(f.get("keywords"), list) else []
    try:
        radius = max(0, min(200, int(f.get("radius_miles") or 0)))
    except (TypeError, ValueError):
        radius = 0
    return {
        "categories": [c for c in CATEGORIES if c in cats],
        "keywords": list(dict.fromkeys(w.strip().lower()[:40] for w in words if isinstance(w, str) and w.strip()))[:6],
        "city": s("city", 60), "near_me": f.get("near_me") is True, "radius_miles": radius, "store": s("store", 80),
        "kind": f.get("kind") if f.get("kind") in KINDS else "", "when": f.get("when") if f.get("when") in WHEN else "",
    }


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower().replace("&", "and")).strip()


def _stem(w: str) -> str:
    w = _norm(w)
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def _day(v) -> dt.date | None:
    if not isinstance(v, str) or len(v) < 10:
        return None
    try:
        return dt.date.fromisoformat(v[:10])
    except ValueError:
        return None


def _window(when: str, today: dt.date) -> tuple[dt.date, dt.date] | None:
    if when == "today":
        return today, today
    if when == "tomorrow":
        return today + dt.timedelta(days=1), today + dt.timedelta(days=1)
    if when == "this_weekend":
        sat = today + dt.timedelta(days=(5 - today.weekday()) % 7) if today.weekday() != 6 else today
        return (sat, sat + dt.timedelta(days=1)) if today.weekday() != 6 else (today, today)
    return None


def search(deals: list[dict], f: dict, today: dt.date, here: tuple[float, float] | None = None) -> list[dict]:
    """Deals that match the filters, nearest first when we know where they are, else ending soonest.
    Each deal: {id, kind, title, discount, description, fine_print, brand, categories[], store_name, city,
    lat, lng, starts_at, ends_at, repeat_days, image, url}."""
    out = []
    win = _window(f["when"], today)
    for d in deals:
        start, end = _day(d.get("starts_at")) or today, _day(d.get("ends_at"))
        if not end or end < today:
            continue
        if f["kind"] and d.get("kind", "deal") != f["kind"]:
            continue
        if f["categories"] and not set(f["categories"]) & set(d.get("categories") or []):
            continue
        if f["city"] and _norm(d.get("city")) != _norm(f["city"]):
            continue
        if f["store"] and _norm(f["store"]) not in _norm(d.get("store_name")):
            continue
        if win and (end < win[0] or start > win[1]):
            continue
        if win and d.get("repeat_days"):           # weekly deals: only if one of its days is in the window
            days = {x.strip() for x in str(d["repeat_days"]).split(",")}
            span = [win[0] + dt.timedelta(days=i) for i in range((win[1] - win[0]).days + 1)]
            if not any(x.strftime("%a") in days for x in span):
                continue
        if f["keywords"]:
            text = " ".join(_stem(w) for w in _norm(" ".join(str(d.get(k) or "") for k in
                                                         ("title", "description", "brand", "discount", "fine_print"))).split())
            if not all(_stem(w) in text for w in f["keywords"]):
                continue
        r = dict(d)
        if here and isinstance(d.get("lat"), (int, float)) and isinstance(d.get("lng"), (int, float)):
            r["miles"] = round(miles(here, (d["lat"], d["lng"])), 1)
            if f["near_me"] and f["radius_miles"] and r["miles"] > f["radius_miles"]:
                continue
        out.append(r)
    if here and f["near_me"]:
        out.sort(key=lambda r: (r.get("miles", 9e9), r.get("ends_at") or ""))
    else:
        out.sort(key=lambda r: (r.get("ends_at") or "", r.get("title") or ""))
    return out[:MAX_RESULTS]
