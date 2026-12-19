"""Creates a post in Bubble by calling a backend workflow (Workflow API) with a Bubble API token."""
from __future__ import annotations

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
