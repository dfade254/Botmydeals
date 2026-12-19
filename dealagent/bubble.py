"""Creates a post in Bubble by calling a backend workflow (Workflow API) with a Bubble API token."""
from __future__ import annotations

import datetime as dt
import json
import time
from zoneinfo import ZoneInfo

import httpx

from . import config


class BubbleError(Exception):
    pass


async def create_post(body: dict, workflow: str | None = None) -> str:
    """Run the backend workflow; returns the new post's unique id (or "" if the workflow returns none)."""
    if config.FAKE:
        return "fake-" + body["agent_key"][:8]
    url = f"{config.BUBBLE_WF_BASE}/{workflow or config.BUBBLE_WF_NAME}"
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(url, json=body, headers={"Authorization": f"Bearer {config.BUBBLE_API_TOKEN}"})
    except httpx.HTTPError as e:
        raise BubbleError(f"could not reach Bubble: {type(e).__name__}") from e
    if r.status_code >= 400:
        raise BubbleError(f"Bubble answered {r.status_code}: {r.text[:300]}")
    try:
        j = r.json()
    except ValueError:
        return ""
    resp = j.get("response") if isinstance(j, dict) else None
    return str((resp or {}).get("post_id") or "") if isinstance(resp, dict) else ""


_deals_cache: tuple[float, list[dict]] = (0.0, [])


def _local_day(v) -> str:
    """Bubble's Data API gives dates in UTC ("2026-12-21T06:59:00.000Z" is 11:59pm on the 20th in New Mexico)."""
    if not isinstance(v, str) or not v:
        return ""
    try:
        t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return v[:10]
    return (t.astimezone(ZoneInfo(config.SHOPPER_TZ)) if t.tzinfo else t).date().isoformat()


def _deal(o: dict) -> dict:
    """A Bubble Post (Data API JSON) as the coupon fields the shopper panel shows."""
    img = o.get("image") or ""
    cats = o.get("categories") or []
    num = lambda v: float(v) if isinstance(v, (int, float)) else None
    return {
        "id": o.get("_id", ""), "kind": o.get("kind") or "deal", "title": o.get("title") or "",
        "discount": o.get("discount") or "", "description": o.get("description") or "", "fine_print": o.get("fine_print") or "",
        "brand": o.get("brand") or "", "categories": cats if isinstance(cats, list) else [],
        "store_name": o.get("store_name") or "", "city": o.get("city") or "",
        "lat": num(o.get("lat")), "lng": num(o.get("lng")),
        "starts_at": _local_day(o.get("starts_at")), "ends_at": _local_day(o.get("ends_at")), "repeat_days": o.get("repeat_days") or "",
        "image": ("https:" + img) if isinstance(img, str) and img.startswith("//") else img,
        "url": config.DEAL_URL.format(id=o.get("_id", "")),
        "status": str(o.get("status") or ""),
    }


async def live_deals() -> list[dict]:
    """Every live deal that hasn't ended, read from Bubble's Data API. Cached for a minute, so a busy
    page of shoppers costs Bubble one read a minute."""
    global _deals_cache
    if config.FAKE:
        from . import samples
        return samples.deals()
    if time.time() - _deals_cache[0] < 60:
        return _deals_cache[1]
    url = f"{config.BUBBLE_DATA_BASE}/{config.BUBBLE_DEAL_TYPE}"
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    cons = json.dumps([{"key": "ends_at", "constraint_type": "greater than", "value": now}])
    out, cursor = [], 0
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            while cursor < 2000:                                   # Bubble pages by 100
                r = await c.get(url, params={"constraints": cons, "cursor": cursor, "limit": 100},
                                headers={"Authorization": f"Bearer {config.BUBBLE_API_TOKEN}"})
                if r.status_code >= 400:
                    raise BubbleError(f"Bubble answered {r.status_code}: {r.text[:300]}")
                body = r.json().get("response", {})
                out += [_deal(o) for o in body.get("results", [])]
                if not body.get("remaining"):
                    break
                cursor += len(body.get("results", [])) or 100
    except httpx.HTTPError as e:
        raise BubbleError(f"could not reach Bubble: {type(e).__name__}") from e
    out = [d for d in out if d["status"].lower() in ("", "live")]
    _deals_cache = (time.time(), out)
    return out
