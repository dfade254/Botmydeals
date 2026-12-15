"""Text → speech audio + viseme timings. Pluggable.

A voice is any object with:  async synth(text) -> (audio float32 16 kHz mono, [(start s, end s, viseme)])
EspeakVoice is the offline reference. A hosted TTS (Cartesia, ElevenLabs,
Azure) plugs in the same way: resample to 16 kHz, and turn its word or viseme
timestamps into segments with avatar_engine.visemes.from_words / from_azure.
"""
from __future__ import annotations

import asyncio
import re

import numpy as np

from avatar_engine import visemes as V

_URL = re.compile(r"https?://\S+|www\.\S+")
_MD = re.compile(r"[*_#`>\[\]]+")


def speakable(text: str) -> str:
    """Strip what should never be read aloud."""
    text = _URL.sub("the link on screen", text)
    text = _MD.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


class EspeakVoice:
    def __init__(self, voice: str = "en-us", rate: int = 165):
        self.voice, self.rate = voice, rate

    async def synth(self, text: str):
        from avatar_engine.tts import synthesize

        sp = await asyncio.to_thread(synthesize, text, self.voice, self.rate)
        return sp.audio.astype(np.float32), V.from_espeak(sp.phonemes)


class SentenceSplitter:
    """Cuts a token stream into speakable pieces as early as is natural.

    The first piece may end at a comma (gets the avatar talking sooner);
    after that, pieces end at sentence ends."""

    def __init__(self, first_min: int = 24, min_len: int = 12, max_len: int = 220):
        self.buf = ""
        self.first = True
        self.first_min, self.min_len, self.max_len = first_min, min_len, max_len

    def push(self, text: str) -> list[str]:
        self.buf += text
        out = []
        while True:
            cut = self._find_cut()
            if cut is None:
                break
            piece, self.buf = self.buf[:cut].strip(), self.buf[cut:]
            if piece:
                out.append(piece)
                self.first = False
        return out

    def flush(self) -> list[str]:
        piece, self.buf = self.buf.strip(), ""
        return [piece] if piece else []

    def _find_cut(self) -> int | None:
        b = self.buf
        for m in re.finditer(r"[.!?…]+[\"')\]]*\s|\n", b):
            if len(b[:m.end()].strip()) >= self.min_len:
                return m.end()
        if self.first:
            for m in re.finditer(r"[,;:—]\s", b):
                if m.end() >= self.first_min:
                    return m.end()
        if len(b) > self.max_len:
            sp = b.rfind(" ", 0, self.max_len)
            return sp + 1 if sp > 0 else self.max_len
        return None
