"""Featured products, posted by brands (the brand version of posts.py): the shape Claude fills in,
the checks every product passes on the server, and the fields Bubble's backend workflow receives."""
from __future__ import annotations

import datetime as dt
import re

from .posts import MAX_DAYS_AHEAD, _date, image, key, tz  # noqa: F401  (key and image are used via this module)

TYPES = ("Flower", "Pre-rolls", "Vapes", "Concentrates", "Edibles", "Beverages", "Tinctures", "Topicals", "Accessories")
STRAINS = ("", "Indica", "Sativa", "Hybrid", "CBD")
MAX_POSTS = 6
LIMITS = {"name": 80, "size": 40, "thc": 40, "price": 40, "description": 500, "where_to_buy": 300}
ASKING = ("product", "product_type", "description", "where_to_buy", "end_date")

PRODUCT_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "description": "Product name shoppers see, without the brand: 'Blue Dream 1g pod'"},
        "product_type": {"type": "string", "enum": [""] + list(TYPES)},
        "strain": {"type": "string", "enum": list(STRAINS)},
        "size": {"type": "string", "description": "'1g', '3.5g', '10-pack 100mg'; '' if not said"},
        "thc": {"type": "string", "description": "Potency as said: '85% THC', '10mg THC per gummy'; '' if not said"},
        "price": {"type": "string", "description": "Suggested price as said: '$35'; '' if not said"},
        "description": {"type": "string", "description": "One to three plain sentences for shoppers"},
        "where_to_buy": {"type": "string", "description": "Where shoppers can find it, as said: 'All our retailers', 'Green Room and Happy Dispensary'"},
        "start_date": {"type": "string", "description": "YYYY-MM-DD the feature starts"},
        "end_date": {"type": "string", "description": "YYYY-MM-DD the feature ends"},
        "compliance_flags": {"type": "array", "items": {"type": "string"},
                             "description": "Plain-language problems with the wording; empty if none"},
    },
    "required": ["name", "product_type", "strain", "size", "thc", "price", "description", "where_to_buy",
                 "start_date", "end_date", "compliance_flags"],
    "additionalProperties": False,
}

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["draft", "publish", "cancel"]},
        "asking": {"type": "string", "enum": [""] + list(ASKING),
                   "description": "The detail your question in 'say' asks for; '' when you aren't asking for one"},
        "say": {"type": "string", "description": "What the agent says back: one to three short spoken sentences"},
        "posts": {"type": "array", "items": PRODUCT_SCHEMA},
    },
    "required": ["action", "asking", "say", "posts"],
    "additionalProperties": False,
}


def clean(p, today: dt.date) -> tuple[dict | None, str | None]:
    """(product, None) if it can be published, else (None, why). Trims text; never invents values."""
    if not isinstance(p, dict):
        return None, "not a product"
    out: dict = {}
    for k, n in LIMITS.items():
        v = p.get(k, "")
        out[k] = re.sub(r"\s+", " ", v).strip()[:n] if isinstance(v, str) else ""
    if not out["name"]:
        return None, "it needs a product name"
    out["product_type"] = p.get("product_type") if p.get("product_type") in TYPES else ""
    out["strain"] = p.get("strain") if p.get("strain") in STRAINS else ""
    start, end = _date(p.get("start_date")), _date(p.get("end_date") or p.get("start_date"))
    if not start or not end:
        return None, f"“{out['name']}” needs dates"
    if end < start:
        return None, f"“{out['name']}” ends before it starts"
    if end < today:
        return None, f"“{out['name']}” has already ended"
    if (end - today).days > MAX_DAYS_AHEAD:
        return None, f"“{out['name']}” runs too far ahead"
    out["start_date"], out["end_date"] = start.isoformat(), end.isoformat()
    out["image"] = image(p.get("image"))
    flags = p.get("compliance_flags") or []
    out["compliance_flags"] = [str(f).strip()[:200] for f in flags if isinstance(f, str) and f.strip()][:5] \
        if isinstance(flags, list) else []
    out["title"] = out["name"]                       # what the panel's "done" list shows
    return out, None


def for_bubble(post: dict, brand_id: str, zone: str, transcript: str, post_key: str) -> dict:
    """The body sent to Bubble's dealagent_create_product workflow."""
    z = tz(zone)
    out = {
        "brand": brand_id,
        "name": post["name"],
        "product_type": post["product_type"],
        "strain": post["strain"],
        "size": post["size"],
        "thc": post["thc"],
        "price": post["price"],
        "description": post["description"],
        "where_to_buy": post["where_to_buy"],
        "featured_from": dt.datetime.combine(dt.date.fromisoformat(post["start_date"]), dt.time(0, 0), z).isoformat(),
        "featured_until": dt.datetime.combine(dt.date.fromisoformat(post["end_date"]), dt.time(23, 59), z).isoformat(),
        "needs_review": bool(post["compliance_flags"]),
        "review_notes": " | ".join(post["compliance_flags"]),
        "transcript": transcript[:2000],
        "agent_key": post_key,
    }
    if post.get("image"):
        from .posts import _IMAGE
        kind, b64 = _IMAGE.match(post["image"]).groups()
        out["image"] = {"filename": f"product-{post_key[:12]}.{'jpg' if kind == 'jpeg' else kind}", "contents": b64, "private": False}
    return out


def shape(p) -> dict | None:
    """Coerce a draft into the product shape without judging it, so the panel can show and edit it."""
    if not isinstance(p, dict):
        return None
    out = {}
    for k, spec in PRODUCT_SCHEMA["properties"].items():
        v = p.get(k)
        if spec["type"] == "array":
            out[k] = [str(x)[:200] for x in v][:5] if isinstance(v, list) else []
        else:
            out[k] = str(v)[:LIMITS.get(k, 20)] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
    return out
