"""A recorded clip -> text, with Deepgram (about $0.008 a minute)."""
from __future__ import annotations

import httpx

from . import config, store

DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"
# Words Deepgram should expect, so brand names come through right.
KEYTERMS = ["pre-roll", "pre-rolls", "BOGO", "eighth", "eighths", "dab", "live resin", "rosin", "gummies",
            "carts", "dispo", "budtender", "indica", "sativa", "hybrid", "THC", "CBD"]


async def transcribe(store_id: str, audio: bytes, mime: str) -> str:
    if config.FAKE:
        return "20 percent off on all Stiiizy pods"
    params = [("model", "nova-3"), ("smart_format", "true"), ("language", "en")] + [("keyterm", k) for k in KEYTERMS]
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(DEEPGRAM_URL, params=params, content=audio,
                         headers={"Authorization": f"Token {config.DEEPGRAM_API_KEY}", "Content-Type": mime})
        r.raise_for_status()
        j = r.json()
    secs = float(j.get("metadata", {}).get("duration") or 0)
    store.add_spend(store_id, "listening", secs * config.PRICE["stt_sec"], secs)
    alts = (j.get("results", {}).get("channels") or [{}])[0].get("alternatives") or [{}]
    return str(alts[0].get("transcript") or "").strip()
