"""Streaming audio → mouth-shape features, one feature vector per video frame."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16000
FPS = 25
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS  # 640


@dataclass
class MouthShape:
    open: float = 0.0    # 0 closed … 1 wide open (jaw drop)
    width: float = 0.0   # -1 rounded ("oo") … +1 spread ("ee")
    energy: float = 0.0  # 0…1 loudness, for secondary motion
    press: float = 0.0   # 0…1 lips pressed together (p, b, m)
    tuck: float = 0.0    # 0…1 lower lip tucked under the upper teeth (f, v)
    teeth: float = 0.35  # fraction of the opening filled by upper teeth

    def as_array(self) -> np.ndarray:
        return np.array([self.open, self.width, self.energy, self.press, self.tuck, self.teeth], dtype=np.float32)


class AudioFeatureExtractor:
    """Stateful: feed it 640-sample chunks of 16 kHz mono float audio in order.

    Openness comes from loudness against an adaptive noise floor and peak, so it
    works for quiet and loud voices alike. Width comes from where the energy sits
    in the spectrum: rounded vowels (oo, oh) keep it low, spread vowels (ee, ih)
    push it up into the 1–3 kHz range. It is measured against a running average
    for the current voice, so it adapts to different speakers.
    """

    def __init__(self, attack: float = 0.7, release: float = 0.35):
        self.attack, self.release = attack, release
        self.floor_db = -60.0
        self.peak_db = -20.0
        self.state = MouthShape()
        self._window = np.hanning(SAMPLES_PER_FRAME * 2).astype(np.float32)
        self._prev = np.zeros(SAMPLES_PER_FRAME, dtype=np.float32)
        self._last_sample = 0.0
        self.tilt_mean = 0.5   # running average of this speaker's spectral tilt
        freqs = np.fft.rfftfreq(SAMPLES_PER_FRAME * 2, 1 / SAMPLE_RATE)
        self._low = (freqs >= 150) & (freqs < 900)
        self._mid = (freqs >= 900) & (freqs < 3000)
        self._high = (freqs >= 3500) & (freqs < 7500)

    def _smooth(self, cur: float, target: float) -> float:
        k = self.attack if target > cur else self.release
        return cur + k * (target - cur)

    def push(self, chunk: np.ndarray) -> MouthShape:
        chunk = np.asarray(chunk, dtype=np.float32)
        if len(chunk) != SAMPLES_PER_FRAME:
            chunk = np.resize(np.pad(chunk, (0, max(0, SAMPLES_PER_FRAME - len(chunk)))), SAMPLES_PER_FRAME)
        rms = float(np.sqrt(np.mean(chunk ** 2)) + 1e-9)
        db = 20 * np.log10(rms)

        # Adaptive range: floor drifts down fast / up slowly; peak the other way.
        self.floor_db += (0.3 if db < self.floor_db else 0.002) * (db - self.floor_db)
        self.peak_db += (0.5 if db > self.peak_db else 0.003) * (db - self.peak_db)
        self.peak_db = max(self.peak_db, self.floor_db + 25)

        level = np.clip((db - self.floor_db - 6) / (self.peak_db - self.floor_db - 6), 0, 1)

        # Pre-emphasis flattens speech's natural high-frequency roll-off so the
        # second formant (high for "ee", low for "oo") shows up in the balance.
        emph = np.append(chunk[0] - 0.97 * self._last_sample, chunk[1:] - 0.97 * chunk[:-1])
        self._last_sample = float(chunk[-1])
        spec = np.abs(np.fft.rfft(np.concatenate([self._prev, emph]) * self._window)) ** 2
        self._prev = emph
        low, mid, high = (float(spec[m].sum()) + 1e-9 for m in (self._low, self._mid, self._high))
        tilt = float(np.log10(mid / low))
        if level > 0.2:   # learn this voice's average while it is clearly speaking
            self.tilt_mean += 0.01 * (tilt - self.tilt_mean)
        width = float(np.tanh(2.0 * (tilt - self.tilt_mean)))
        hiss = high / (low + mid + high)       # fricatives: s, sh, f

        target_open = level ** 1.4 * (1 - 0.6 * hiss)
        if level < 0.05:
            width = 0.0
        s = self.state
        s.open = self._smooth(s.open, float(target_open))
        s.width = self._smooth(s.width, width * min(1.0, level * 3))
        s.energy = self._smooth(s.energy, float(level))
        return MouthShape(s.open, s.width, s.energy)


def pcm16_to_float(data: bytes) -> np.ndarray:
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
