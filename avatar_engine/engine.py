"""Session-level glue: audio in, frames out, plus offline video rendering."""
from __future__ import annotations

import subprocess
import tempfile
import wave

import cv2
import numpy as np

from .audio import FPS, SAMPLE_RATE, SAMPLES_PER_FRAME, AudioFeatureExtractor, pcm16_to_float
from .face import Avatar
from .renderer import Renderer, WarpRenderer
from .visemes import VisemeTrack


class AvatarSession:
    """One live conversation: feed audio as it arrives, get one frame per 40 ms.

    Frame i always corresponds to audio samples [i*640, (i+1)*640), so a client
    can keep lips in sync by showing frame i when its audio clock reaches i/25 s.
    """

    def __init__(self, avatar: Avatar, renderer: Renderer | None = None):
        self.avatar = avatar
        self.renderer = renderer or WarpRenderer()
        self.features = AudioFeatureExtractor()
        self.track = VisemeTrack()
        self._buf = np.zeros(0, dtype=np.float32)
        self.frame_index = 0

    @property
    def samples_consumed(self) -> int:
        """Position of the session's audio clock: samples turned into frames so far."""
        return self.frame_index * SAMPLES_PER_FRAME

    def add_visemes(self, segments, offset_samples: int | None = None) -> None:
        """Attach [(start s, end s, viseme)] to the audio stream.

        Times are relative to `offset_samples` on the session's audio clock
        (default: the next sample that has not been rendered yet). Send visemes
        before (or with) the audio they describe; frames already rendered are
        not redone."""
        if offset_samples is None:
            offset_samples = self.samples_consumed + len(self._buf)
        self.track.add(int(offset_samples), segments)

    def push_audio(self, samples: np.ndarray) -> list[tuple[int, np.ndarray]]:
        self._buf = np.concatenate([self._buf, np.asarray(samples, dtype=np.float32)])
        frames = []
        while len(self._buf) >= SAMPLES_PER_FRAME:
            chunk, self._buf = self._buf[:SAMPLES_PER_FRAME], self._buf[SAMPLES_PER_FRAME:]
            frames.append(self._step(chunk))
        return frames

    def push_pcm16(self, data: bytes) -> list[tuple[int, np.ndarray]]:
        return self.push_audio(pcm16_to_float(data))

    def rewind(self, frame_index: int) -> None:
        """Go back to `frame_index` and drop audio and visemes from there on.

        For barge-in: frames rendered ahead of playback for speech that is now
        cancelled get rendered again (as silence or new speech)."""
        frame_index = max(0, min(frame_index, self.frame_index))
        self.frame_index = frame_index
        self._buf = np.zeros(0, dtype=np.float32)
        self.track.truncate(self.samples_consumed)

    def idle_frame(self) -> tuple[int, np.ndarray]:
        """A frame for silence (keeps blinking going when nobody is talking)."""
        return self._step(np.zeros(SAMPLES_PER_FRAME, dtype=np.float32))

    def mouth_for(self, chunk: np.ndarray):
        """Mouth shape for the next frame: from visemes if we have them, else audio."""
        heard = self.features.push(chunk)
        centre = self.samples_consumed + SAMPLES_PER_FRAME // 2
        shape = self.track.shape_at(centre) if self.track.segments else None
        if shape is None:
            return heard
        # Visemes decide the shape; loudness scales it a little, so emphasis
        # and trailing-off still show.
        shape.open *= float(np.clip(0.65 + 0.6 * heard.energy, 0.65, 1.15))
        shape.energy = heard.energy
        return shape

    def _step(self, chunk: np.ndarray) -> tuple[int, np.ndarray]:
        mouth = self.mouth_for(chunk)
        frame = self.renderer.render(self.avatar, mouth, self.frame_index / FPS)
        i = self.frame_index
        self.frame_index += 1
        if i % 50 == 0:
            self.track.prune(self.samples_consumed - SAMPLE_RATE)
        return i, frame


def load_audio(path: str) -> np.ndarray:
    """Decode any audio file to 16 kHz mono float32 using ffmpeg."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-"],
        check=True, capture_output=True,
    ).stdout
    return pcm16_to_float(out)


def render_video(avatar: Avatar, audio: np.ndarray, out_path: str, renderer: Renderer | None = None,
                 visemes=None) -> int:
    """Render a lip-synced MP4 from an avatar and 16 kHz mono audio.

    `visemes`: optional [(start s, end s, viseme)] for the audio; without them the
    mouth is driven by audio analysis alone."""
    session = AvatarSession(avatar, renderer)
    if visemes:
        session.add_visemes(visemes, 0)
    w, h = avatar.size
    with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
        with wave.open(wav.name, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
             "-r", str(FPS), "-i", "-", "-i", wav.name, "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-crf", "20", "-c:a", "aac", "-shortest", out_path],
            stdin=subprocess.PIPE,
        )
        n = 0
        pad = (-len(audio)) % SAMPLES_PER_FRAME
        for _, frame in session.push_audio(np.pad(audio, (0, pad))):
            proc.stdin.write(frame.tobytes())
            n += 1
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    return n


def encode_jpeg(frame: np.ndarray, quality: int = 80) -> bytes:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("jpeg encode failed")
    return buf.tobytes()
