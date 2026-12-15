"""Voice (Cartesia) and listening (Deepgram), each paid per use, so each is cached or capped.

- Scripted lines are recorded once per bot (record_lines) and served as files.
- Claude's answers get live voice, cached by text: a repeated answer is free.
- Push-to-talk clips are transcribed only when the browser can't do it for free.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import subprocess

import httpx

from . import config, store

CARTESIA_URL = "https://api.cartesia.ai/tts/bytes"
CARTESIA_VERSION = "2026-03-01"          # pinned; check docs.cartesia.ai before changing it
CARTESIA_MODEL = "sonic-3"
DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", str(t)).strip()


def _name(text: str) -> str:
    voice = "espeak" if config.FAKE else config.CARTESIA_VOICE_ID
    return hashlib.sha1(f"{voice}\n{norm(text)}".encode()).hexdigest()[:20]


async def _synth(text: str) -> tuple[bytes, str]:
    """(audio, extension). Raises on failure."""
    if config.FAKE:
        wav = await asyncio.to_thread(lambda: subprocess.run(
            ["espeak-ng", "-v", "en-us", "-s", "165", "--stdout", text], check=True, capture_output=True).stdout)
        return wav, "wav"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(CARTESIA_URL, headers={
            "X-API-Key": config.CARTESIA_API_KEY, "Cartesia-Version": CARTESIA_VERSION, "Content-Type": "application/json"},
            json={"model_id": CARTESIA_MODEL, "transcript": text, "language": "en",
                  "voice": {"mode": "id", "id": config.CARTESIA_VOICE_ID},
                  "output_format": {"container": "mp3", "sample_rate": 44100, "bit_rate": 128000}})
        r.raise_for_status()
        return r.content, "mp3"


async def live(slug: str, text: str) -> tuple[bytes, str]:
    """Voice for one line, from the cache when this exact line was voiced before."""
    cache = config.DATA / "tts_cache"
    cache.mkdir(parents=True, exist_ok=True)
    name = _name(text)
    for ext in ("mp3", "wav"):
        f = cache / f"{name}.{ext}"
        if f.exists():
            return f.read_bytes(), ext
    audio, ext = await _synth(norm(text))
    (cache / f"{name}.{ext}").write_bytes(audio)
    store.add_spend(slug, "voice", len(text) * config.PRICE["tts_char"], len(text))
    return audio, ext


def narration_dir(slug: str):
    return config.DATA / "narration" / slug


def manifest(slug: str) -> dict:
    f = narration_dir(slug) / "manifest.json"
    lines = json.loads(f.read_text())["lines"] if f.exists() else []
    return {"base": f"/narration/{slug}/", "lines": lines}


async def record_lines(slug: str, lines: list[str]) -> dict:
    """Record every line that has no recording yet. Returns the new manifest."""
    d = narration_dir(slug)
    d.mkdir(parents=True, exist_ok=True)
    have = {x["text"]: x["file"] for x in manifest(slug)["lines"] if (d / x["file"]).exists()}
    keep = {}
    for t in lines:
        t = norm(t)
        if t in have:
            keep[t] = have[t]
            continue
        if not store.within_budget(slug):
            break
        audio, ext = await _synth(t)
        name = f"{_name(t)}.{ext}"
        (d / name).write_bytes(audio)
        store.add_spend(slug, "recording", len(t) * config.PRICE["tts_char"], len(t))
        keep[t] = name
    (d / "manifest.json").write_text(json.dumps({"lines": [{"text": t, "file": f} for t, f in keep.items()]}))
    for f in d.iterdir():                              # drop recordings of lines that were edited away
        if f.name != "manifest.json" and f.name not in keep.values():
            f.unlink()
    return manifest(slug)


async def transcribe(slug: str, audio: bytes, mime: str) -> str:
    if config.FAKE:
        return "Is there a refund?"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(DEEPGRAM_URL, params={"model": "nova-3", "smart_format": "true", "language": "en"},
                         headers={"Authorization": f"Token {config.DEEPGRAM_API_KEY}", "Content-Type": mime}, content=audio)
        r.raise_for_status()
        j = r.json()
    secs = float(j.get("metadata", {}).get("duration") or 0)
    store.add_spend(slug, "listening", secs * config.PRICE["stt_sec"], secs)
    alts = (j.get("results", {}).get("channels") or [{}])[0].get("alternatives") or [{}]
    return str(alts[0].get("transcript") or "").strip()
