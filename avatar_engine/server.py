"""HTTP + WebSocket API.

    uvicorn avatar_engine.server:app --port 8000

POST /avatars            multipart: image=<photo>, consent=true  → {"id": ..., "warnings": [...]}
GET  /avatars/{id}.jpg   the cropped avatar image
POST /tts                {"text": ...} → {"sample_rate", "audio" (base64 PCM16), "visemes"}
                         Reference TTS (espeak-ng) with exact phoneme timings.
WS   /ws/{id}            send binary: PCM16 mono 16 kHz audio, any chunk size
                         send text (JSON), optional, before the audio it describes:
                           {"type": "visemes", "segments": [[start_s, end_s, "PP"], ...]}
                           {"type": "words",   "words":    [[start_s, end_s, "hello"], ...]}
                           {"type": "azure",   "events":   [[offset_s, viseme_id], ...]}
                         Times are seconds from "offset" (a sample position on the audio
                         you send; default: the next sample you send).
                         receive: binary frames = uint32 LE frame index + JPEG bytes
                         Frame i matches audio samples [i*640, (i+1)*640): show it when
                         your playback clock reaches i/25 s after the first sample.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import struct
import uuid

import cv2
import numpy as np
from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import face as F
from .audio import SAMPLES_PER_FRAME
from .engine import AvatarSession, encode_jpeg
from .face import Avatar, NoFaceFound, build_avatar
from . import visemes as V

DATA_DIR = os.environ.get("AVATAR_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
WEB_DIR = os.path.join(os.path.dirname(__file__), "..", "web")
MAX_UPLOAD = 10 * 1024 * 1024

app = FastAPI(title="Avatar Engine")
_avatars: dict[str, Avatar] = {}


def _path(avatar_id: str, ext: str) -> str:
    return os.path.join(DATA_DIR, f"{avatar_id}.{ext}")


def _save(avatar_id: str, av: Avatar) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    cv2.imwrite(_path(avatar_id, "jpg"), av.image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    np.savez(_path(avatar_id, "npz"), landmarks=av.landmarks, triangles=av.triangles,
             n_face=av.n_face, face_height=av.face_height)


def _load(avatar_id: str) -> Avatar:
    if avatar_id in _avatars:
        return _avatars[avatar_id]
    if not all(c in "0123456789abcdef" for c in avatar_id) or not os.path.exists(_path(avatar_id, "npz")):
        raise KeyError(avatar_id)
    z = np.load(_path(avatar_id, "npz"))
    av = Avatar(image=cv2.imread(_path(avatar_id, "jpg")), landmarks=z["landmarks"],
                n_face=int(z["n_face"]), triangles=z["triangles"], face_height=float(z["face_height"]))
    _avatars[avatar_id] = av
    return av


def _warnings(av: Avatar) -> list[str]:
    p, H = av.landmarks, av.face_height
    out = []
    gap = float(np.max(p[F.LIPS_LOWER_INNER, 1] - p[F.LIPS_UPPER_INNER, 1]))
    if gap > 0.03 * H:
        out.append("Mouth is open in this photo; a closed, neutral mouth animates best.")
    roll = np.degrees(np.arctan2(*(p[263] - p[33])[::-1]))
    if abs(roll) > 12:
        out.append("Head is tilted; a straight-on photo animates best.")
    if H < 150:
        out.append("Face is small in the photo; results will look soft. Use a closer, higher-resolution photo.")
    return out


@app.post("/avatars")
async def create_avatar(image: UploadFile = File(...), consent: bool = Form(False)):
    if not consent:
        raise HTTPException(400, "consent is required: confirm you have the right to animate this person's face")
    data = await image.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "image too large (max 10 MB)")
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "could not decode image")
    try:
        av = await asyncio.to_thread(build_avatar, img)
    except NoFaceFound:
        raise HTTPException(422, "no face found in the image")
    avatar_id = uuid.uuid4().hex
    _avatars[avatar_id] = av
    await asyncio.to_thread(_save, avatar_id, av)
    return {"id": avatar_id, "size": av.size, "warnings": _warnings(av)}


@app.get("/avatars/{avatar_id}.jpg")
async def avatar_image(avatar_id: str):
    try:
        _load(avatar_id)
    except KeyError:
        raise HTTPException(404, "unknown avatar")
    return FileResponse(_path(avatar_id, "jpg"), media_type="image/jpeg")


@app.post("/tts")
async def tts(text: str = Body(..., embed=True), voice: str = Body("en-us", embed=True)):
    from .tts import synthesize

    text = text.strip()
    if not text or len(text) > 2000:
        raise HTTPException(400, "text must be 1-2000 characters")
    sp = await asyncio.to_thread(synthesize, text, voice)
    pcm = (np.clip(sp.audio, -1, 1) * 32767).astype("<i2").tobytes()
    return {"sample_rate": 16000, "audio": base64.b64encode(pcm).decode(),
            "visemes": [[round(a, 4), round(b, 4), v] for a, b, v in V.from_espeak(sp.phonemes)]}


def _parse_timing(msg: dict) -> tuple[list, int | None]:
    """A JSON timing message → (viseme segments, offset in samples or None)."""
    kind = msg.get("type")
    if kind == "visemes":
        segs = [(float(a), float(b), str(v)) for a, b, v in msg["segments"]]
    elif kind == "words":
        segs = V.from_words([(float(a), float(b), str(w)) for a, b, w in msg["words"]], msg.get("voice", "en-us"))
    elif kind == "azure":
        segs = V.from_azure([(float(t), int(i)) for t, i in msg["events"]], msg.get("total"))
    else:
        raise ValueError(f"unknown message type {kind!r}")
    off = msg.get("offset")
    return segs, None if off is None else int(off)


@app.websocket("/ws/{avatar_id}")
async def stream(ws: WebSocket, avatar_id: str):
    try:
        av = _load(avatar_id)
    except KeyError:
        await ws.close(code=4404)
        return
    await ws.accept()
    session = AvatarSession(av)
    # Audio and timing messages share one queue so timings apply to the audio
    # that follows them, in the order the client sent them.
    queue: asyncio.Queue[bytes | tuple | None] = asyncio.Queue(maxsize=64)

    async def render_loop():
        # Rendering runs off the event loop; frames go back in order.
        while (data := await queue.get()) is not None:
            if isinstance(data, tuple):
                session.add_visemes(*data)
                continue
            # Render in two-frame slices so frames stream back as soon as they
            # exist, even when a client sends seconds of audio at once.
            step = 2 * 2 * SAMPLES_PER_FRAME  # bytes of PCM16 per slice
            for k in range(0, len(data), step):
                frames = await asyncio.to_thread(
                    lambda d=data[k:k + step]: [(i, encode_jpeg(f)) for i, f in session.push_pcm16(d)])
                for i, jpg in frames:
                    await ws.send_bytes(struct.pack("<I", i) + jpg)

    task = asyncio.create_task(render_loop())
    odd = b""  # a sample split across two messages
    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if msg.get("text"):
                try:
                    segs, off = await asyncio.to_thread(_parse_timing, json.loads(msg["text"]))
                except (ValueError, KeyError, TypeError) as e:
                    await ws.send_text(json.dumps({"type": "error", "error": str(e)}))
                    continue
                await queue.put((segs, off))
            elif msg.get("bytes"):
                b = odd + msg["bytes"]
                cut = len(b) // 2 * 2
                b, odd = b[:cut], b[cut:]
                await queue.put(b)
    except WebSocketDisconnect:
        pass
    finally:
        await queue.put(None)
        task.cancel()


@app.get("/healthz")
async def healthz():
    return Response("ok")


app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
