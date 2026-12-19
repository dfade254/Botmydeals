"""Featured products, posted by brands (the brand version of posts.py): the shape Claude fills in,
the checks every product passes on the server, and the fields Bubble's backend workflow receives."""
from __future__ import annotations

import datetime as dt
import difflib
import json
import pathlib
import re

from .posts import _IMAGE, image, key  # noqa: F401  (key is used via this module)

TYPES = ("Flower", "Pre-rolls", "Vapes", "Concentrates", "Edibles", "Beverages", "Tinctures", "Topicals", "Accessories")
STRAINS = ("", "Indica", "Sativa", "Hybrid", "CBD")
MAX_POSTS = 6
LIMITS = {"name": 80, "size": 40, "thc": 40, "price": 40, "description": 500}
ASKING = ("product", "product_type", "description", "where_to_buy")
EVERYWHERE = "All our retailers"
MAX_WHERE = 300

# New Mexico's licensed dispensaries: [{"name", "city", "address"}], from the Cannabis Control Division.
DISPENSARIES_FILE = pathlib.Path(__file__).with_name("data") / "nm_dispensaries.json"


def dispensaries() -> list[dict]:
    try:
        rows = json.loads(DISPENSARIES_FILE.read_text())
    except (OSError, ValueError):
        return []
    return [r for r in rows if isinstance(r, dict) and r.get("name")]


def label(r: dict) -> str:
    """How a dispensary is shown and stored: "Name — City" (chains have a location in many cities)."""
    return f"{r['name']} — {r['city']}" if r.get("city") else r["name"]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower().replace("&", "and")).strip()


def match_where(entries, rows: list[dict] | None = None) -> list[str]:
    """Turn what they said ("Ultra Health", "R. Greenleaf in Albuquerque") into dispensaries from the list.
    A chain name alone means all its locations; with a city, only those. Names not on the list are kept as said."""
    rows = dispensaries() if rows is None else rows
    out: list[str] = []
    for e in entries if isinstance(entries, list) else []:
        e = re.sub(r"\s+", " ", str(e)).strip()[:120]
        if not e:
            continue
        if _norm(e) in ("all our retailers", "everywhere", "all retailers", "all dispensaries"):
            return [EVERYWHERE]
        if e in (label(r) for r in rows):
            found = [e]
        else:
            parts = re.split(r"\s+(?:—|in)\s+|,\s*", e, maxsplit=1)
            name, city = parts[0], (parts[1] if len(parts) > 1 else "")
            names = sorted({_norm(r["name"]) for r in rows})
            best = difflib.get_close_matches(_norm(name), names, n=1, cutoff=0.82)
            hits = [r for r in rows if best and _norm(r["name"]) == best[0]
                    and (not city or _norm(r.get("city", "")) == _norm(city))]
            found = [label(r) for r in hits] or [e]
        out += [f for f in found if f not in out]
    return out[:MAX_WHERE]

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
        "where_to_buy": {"type": "array", "items": {"type": "string"},
                         "description": "Dispensaries where shoppers can find it, one per item, as said ('Ultra Health', "
                                        "'R. Greenleaf in Albuquerque'), or ['All our retailers']; the server matches them to the state's list"},
        "compliance_flags": {"type": "array", "items": {"type": "string"},
                             "description": "Plain-language problems with the wording; empty if none"},
    },
    "required": ["name", "product_type", "strain", "size", "thc", "price", "description", "where_to_buy",
                 "compliance_flags"],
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
    where = p.get("where_to_buy") or []
    out["where_to_buy"] = list(dict.fromkeys(str(w).strip()[:120] for w in where if isinstance(w, str) and w.strip()))[:MAX_WHERE] \
        if isinstance(where, list) else []
    out["image"] = image(p.get("image"))
    flags = p.get("compliance_flags") or []
    out["compliance_flags"] = [str(f).strip()[:200] for f in flags if isinstance(f, str) and f.strip()][:5] \
        if isinstance(flags, list) else []
    out["title"] = out["name"]                       # what the panel's "done" list shows
    return out, None


def for_bubble(post: dict, brand_id: str, zone: str, transcript: str, post_key: str) -> dict:
    """The body sent to Bubble's dealagent_create_product workflow. A featured product has no end date:
    it stays up until the brand or DispoHype takes it down."""
    out = {
        "brand": brand_id,
        "name": post["name"],
        "product_type": post["product_type"],
        "strain": post["strain"],
        "size": post["size"],
        "thc": post["thc"],
        "price": post["price"],
        "description": post["description"],
        "where_to_buy": post["where_to_buy"],          # a list of "Name — City", or ["All our retailers"]
        "needs_review": bool(post["compliance_flags"]),
        "review_notes": " | ".join(post["compliance_flags"]),
        "transcript": transcript[:2000],
        "agent_key": post_key,
    }
    if post.get("image"):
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
            out[k] = [str(x)[:200] for x in v][:MAX_WHERE if k == "where_to_buy" else 5] if isinstance(v, list) else []
        else:
            out[k] = str(v)[:LIMITS.get(k, 20)] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
    return out
