"""Reference text-to-speech with exact phoneme timings, via libespeak-ng.

espeak-ng sounds robotic, but it reports every phoneme with its position in the
audio, which makes it a good reference for wiring up a production TTS that
provides timings (most do: phoneme/viseme events, or word/character timestamps).
"""
from __future__ import annotations

import ctypes
import ctypes.util
import subprocess
import threading
from dataclasses import dataclass

import numpy as np
from scipy.signal import resample_poly

from .audio import SAMPLE_RATE


class _EventId(ctypes.Union):
    _fields_ = [("number", ctypes.c_int), ("name", ctypes.c_char_p), ("string", ctypes.c_char * 8)]


class _Event(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("unique_identifier", ctypes.c_uint),
                ("text_position", ctypes.c_int), ("length", ctypes.c_int),
                ("audio_position", ctypes.c_int), ("sample", ctypes.c_int),
                ("user_data", ctypes.c_void_p), ("id", _EventId)]


_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(_Event))
_EV_END_LIST, _EV_PHONEME = 0, 7
_SYNCHRONOUS, _PHONEME_EVENTS, _CHARS_UTF8, _POS_CHARACTER, _RATE = 2, 0x0001, 1, 1, 1

_lock = threading.Lock()
_lib = None
_rate = 22050
_chunks: list[np.ndarray] = []
_events: list[tuple[float, str]] = []


@_CALLBACK
def _on_synth(wav, n, events):
    if n > 0:
        _chunks.append(np.ctypeslib.as_array(wav, shape=(n,)).copy())
    i = 0
    while events[i].type != _EV_END_LIST:
        ev = events[i]
        if ev.type == _EV_PHONEME:
            _events.append((ev.audio_position / 1000.0, ev.id.string.decode("ascii", "replace")))
        i += 1
    return 0


def _load():
    global _lib, _rate
    if _lib is None:
        path = ctypes.util.find_library("espeak-ng") or "libespeak-ng.so.1"
        lib = ctypes.CDLL(path)
        _rate = lib.espeak_Initialize(_SYNCHRONOUS, 200, None, _PHONEME_EVENTS)
        if _rate <= 0:
            raise RuntimeError("espeak-ng failed to initialise")
        lib.espeak_SetSynthCallback(_on_synth)
        lib.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
                                     ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        _lib = lib
    return _lib


@dataclass
class Speech:
    audio: np.ndarray                         # 16 kHz mono float32
    phonemes: list[tuple[float, float, str]]  # (start s, end s, espeak phoneme)


def synthesize(text: str, voice: str = "en-us", rate: int = 160) -> Speech:
    with _lock:
        lib = _load()
        _chunks.clear()
        _events.clear()
        lib.espeak_SetVoiceByName(voice.encode())
        lib.espeak_SetParameter(_RATE, rate, 0)
        data = text.encode("utf-8") + b"\0"
        lib.espeak_Synth(data, len(data), 0, _POS_CHARACTER, 0, _CHARS_UTF8, None, None)
        lib.espeak_Synchronize()
        raw = np.concatenate(_chunks).astype(np.float32) / 32768 if _chunks else np.zeros(0, np.float32)
        events = list(_events)
    g = np.gcd(SAMPLE_RATE, _rate)
    audio = resample_poly(raw, SAMPLE_RATE // g, _rate // g).astype(np.float32)
    dur = len(audio) / SAMPLE_RATE
    phonemes = []
    for k, (t, ph) in enumerate(events):
        end = events[k + 1][0] if k + 1 < len(events) else dur
        if ph and end > t:
            phonemes.append((t, end, ph))
    return Speech(audio, phonemes)


def text_to_phonemes(text: str, voice: str = "en-us") -> list[list[str]]:
    """Grapheme-to-phoneme, one list of espeak phonemes per word.

    For a TTS that gives word timestamps but no phonemes: spread each word's
    phonemes over its time span (see visemes.from_words)."""
    out = subprocess.run(["espeak-ng", "-q", "-v", voice, "-x", "--sep=_", text],
                         capture_output=True, text=True, check=True).stdout
    return [[p.strip("'ˈ,%=") for p in w.split("_") if p.strip("'ˈ,%=")] for w in out.split()]
