"""Visemes: mouth shapes for speech sounds, and timelines of them.

The 15 viseme names follow the widely used set: sil PP FF TH DD kk CH SS nn RR
aa E I O U (plus "@" for the neutral schwa). Several TTS services emit these
names, or IDs that map onto them, so timelines can come straight from a TTS.

A frame's mouth shape is a blend of the visemes around it (coarticulation): each
segment's influence is its overlap with a Gaussian window centred on the frame,
times a "dominance". Highly visible consonants (p/b/m closure, f/v lip tuck) are
dominant, so the lips really do close on a short /b/ between two open vowels.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .audio import SAMPLE_RATE, MouthShape


@dataclass(frozen=True)
class Viseme:
    open: float
    width: float
    press: float = 0.0   # lips pressed together (p, b, m)
    tuck: float = 0.0    # lower lip under the upper teeth (f, v)
    teeth: float = 0.35  # how much of the opening the upper teeth fill
    dominance: float = 1.0


VISEMES: dict[str, Viseme] = {
    "sil": Viseme(0.0, 0.0, teeth=0.0, dominance=0.8),
    "PP": Viseme(0.0, 0.0, press=1.0, teeth=0.0, dominance=4.0),
    "FF": Viseme(0.1, 0.15, tuck=1.0, teeth=0.95, dominance=3.0),
    "TH": Viseme(0.24, 0.1, teeth=0.8, dominance=1.5),
    "DD": Viseme(0.22, 0.15, teeth=0.6),
    "kk": Viseme(0.3, 0.0, teeth=0.4, dominance=0.7),
    "CH": Viseme(0.24, -0.6, teeth=0.8, dominance=2.0),
    "SS": Viseme(0.16, 0.45, teeth=0.9, dominance=1.5),
    "nn": Viseme(0.2, 0.1, teeth=0.5, dominance=0.8),
    "RR": Viseme(0.2, -0.5, teeth=0.4, dominance=1.2),
    "aa": Viseme(0.95, 0.1, teeth=0.3),
    "E": Viseme(0.55, 0.55, teeth=0.45),
    "I": Viseme(0.3, 0.9, teeth=0.55),
    "O": Viseme(0.7, -0.7, teeth=0.2, dominance=1.2),
    "U": Viseme(0.3, -1.0, teeth=0.1, dominance=1.5),
    "@": Viseme(0.4, 0.0, teeth=0.35, dominance=0.6),
}

_NAMES = {k.lower(): k for k in VISEMES}

# espeak-ng phoneme mnemonics (English) → viseme(s). Diphthongs map to two
# visemes that split the phoneme's duration.
_ESPEAK = {
    "p": "PP", "b": "PP", "m": "PP", "f": "FF", "v": "FF", "T": "TH", "D": "TH",
    "t": "DD", "d": "DD", "t#": "DD", "d#": "DD", "n": "nn", "n-": "nn", "l": "nn", "l-": "nn",
    "k": "kk", "g": "kk", "N": "kk", "x": "kk", "tS": "CH", "dZ": "CH", "S": "CH", "Z": "CH",
    "s": "SS", "z": "SS", "r": "RR", "r-": "RR", "R": "RR", "w": "U", "j": "I", "h": None,
    "a": "aa", "aa": "aa", "A": "aa", "A:": "aa", "V": "aa", "0": "O", "O": "O", "O:": "O",
    "E": "E", "e": "E", "i": "I", "i:": "I", "I": "I", "I2": "I", "u": "U", "u:": "U", "U": "U",
    "@": "@", "@2": "@", "@5": "@", "3": "@", "3:": "RR", "a#": "@", "@L": "nn",
    "aI": ("aa", "I"), "aU": ("aa", "U"), "oU": ("O", "U"), "eI": ("E", "I"), "OI": ("O", "I"),
    "e@": ("E", "@"), "i@": ("I", "@"), "i@3": ("I", "@"), "U@": ("U", "@"), "A@": ("aa", "@"),
    "O@": ("O", "@"), "aI@": ("aa", "@"), "aU@": ("aa", "@"),
}

# Azure Speech viseme IDs (0–21) → visemes, per Azure's published table.
AZURE = ["sil", "aa", "aa", "O", "E", "RR", "I", "U", "O", ("aa", "U"), ("O", "I"), ("aa", "I"),
         "@", "RR", "nn", "SS", "CH", "TH", "FF", "DD", "kk", "PP"]


def espeak_to_visemes(ph: str):
    ph = ph.strip("'ˈ,%=")
    if ph.startswith("_") or ph in ("", ":"):
        return "sil"
    if ph in _ESPEAK:
        return _ESPEAK[ph]
    for k in (ph.rstrip(":#23"), ph[:2], ph[:1]):
        if k in _ESPEAK:
            return _ESPEAK[k]
    return "@"


def _expand(start: float, end: float, v) -> list[tuple[float, float, str]]:
    if v is None:
        return []
    if isinstance(v, tuple):
        mid = start + (end - start) * 0.55
        return [(start, mid, v[0]), (mid, end, v[1])]
    return [(start, end, v)]


def from_espeak(phonemes) -> list[tuple[float, float, str]]:
    """[(start, end, espeak phoneme)] → [(start, end, viseme)]."""
    out = []
    for s, e, ph in phonemes:
        out += _expand(s, e, espeak_to_visemes(ph))
    return out


def from_azure(events, total: float | None = None) -> list[tuple[float, float, str]]:
    """[(offset seconds, viseme id)] as Azure's VisemeReceived events give them."""
    events = sorted(events)
    out = []
    for k, (t, vid) in enumerate(events):
        end = events[k + 1][0] if k + 1 < len(events) else (total if total else t + 0.1)
        out += _expand(t, end, AZURE[int(vid)])
    return out


def from_words(words, voice: str = "en-us") -> list[tuple[float, float, str]]:
    """[(start, end, word)] (word timestamps from any TTS or aligner) → visemes.

    Each word is converted to phonemes, which are spread across its span; vowels
    get twice the time of consonants."""
    from .tts import text_to_phonemes

    out = []
    for s, e, word in words:
        phs = [p for w in text_to_phonemes(word, voice) for p in w]
        vis = [espeak_to_visemes(p) for p in phs]
        weights = [2.0 if isinstance(v, tuple) or v in ("aa", "E", "I", "O", "U", "@") else 1.0 for v in vis]
        total = sum(weights) or 1.0
        t = s
        for v, w in zip(vis, weights):
            d = (e - s) * w / total
            out += _expand(t, t + d, v)
            t += d
    return out


def _gauss_mass(a: float, b: float, sigma: float) -> float:
    k = 1 / (sigma * math.sqrt(2))
    return 0.5 * (math.erf(b * k) - math.erf(a * k))


class VisemeTrack:
    """Viseme segments on the session's audio clock (sample positions)."""

    def __init__(self, sigma: float = 0.03):
        self.sigma = sigma
        self.segments: list[tuple[int, int, str]] = []

    def add(self, offset_samples: int, segments) -> None:
        for s, e, v in segments:
            v = _NAMES.get(str(v).lower(), "@")
            self.segments.append((offset_samples + int(s * SAMPLE_RATE), offset_samples + int(e * SAMPLE_RATE), v))
        self.segments.sort()

    def covers(self, sample: int) -> bool:
        pad = int(3 * self.sigma * SAMPLE_RATE)
        return any(s - pad <= sample < e + pad for s, e, _ in self.segments)

    def truncate(self, at_sample: int) -> None:
        """Forget everything from `at_sample` on (speech that was cut off)."""
        self.segments = [(s, min(e, at_sample), v) for s, e, v in self.segments if s < at_sample]

    def prune(self, before_sample: int) -> None:
        self.segments = [seg for seg in self.segments if seg[1] > before_sample]

    def shape_at(self, sample: int) -> MouthShape | None:
        t = sample / SAMPLE_RATE
        reach = 4 * self.sigma
        acc = dict(open=0.0, width=0.0, press=0.0, tuck=0.0, teeth=0.0)
        total = 0.0
        covered = 0.0
        for s, e, name in self.segments:
            a, b = s / SAMPLE_RATE - t, e / SAMPLE_RATE - t
            if b < -reach or a > reach:
                continue
            m = _gauss_mass(a, b, self.sigma)
            covered += m
            v = VISEMES[name]
            w = m * v.dominance
            for k in acc:
                acc[k] += w * getattr(v, k)
            total += w
        if covered < 0.05:
            return None
        # Time not covered by any segment counts as silence.
        rest = max(0.0, 1.0 - covered) * VISEMES["sil"].dominance
        total += rest
        return MouthShape(open=acc["open"] / total, width=acc["width"] / total, energy=0.0,
                          press=acc["press"] / total, tuck=acc["tuck"] / total, teeth=acc["teeth"] / total)
