"""Where avatar frames get rendered.

The warp loop is Python-heavy, so threads in one process share one core (the
GIL). Live conversations therefore render in worker processes, one per core;
each worker hosts several conversations. LocalRenderer renders in-process
(tests, single-user dev).

Both renderers have the same async interface:
    frame_index                    next frame to render
    await render(audio, visemes)   -> [(frame index, jpeg bytes)]
    await cut(visemes, at_sample)  forget speech from at_sample on (rewinds if needed)
    close()
"""
from __future__ import annotations

import asyncio
import itertools
import multiprocessing as mp
import os
import threading

import numpy as np

from avatar_engine.audio import SAMPLES_PER_FRAME

JPEG_QUALITY = 78


def _apply_cut(session, visemes, at: int) -> None:
    for segs, off in visemes:
        session.add_visemes(segs, off)
    if at < session.samples_consumed:
        session.rewind(at // SAMPLES_PER_FRAME)
    else:
        session.track.truncate(at)


def _render(session, audio, visemes):
    from avatar_engine.engine import encode_jpeg
    for segs, off in visemes:
        session.add_visemes(segs, off)
    return [(i, encode_jpeg(f, JPEG_QUALITY)) for i, f in session.push_audio(audio)]


class LocalRenderer:
    def __init__(self, avatar):
        from avatar_engine.engine import AvatarSession
        self.session = AvatarSession(avatar)

    @property
    def frame_index(self) -> int:
        return self.session.frame_index

    async def render(self, audio: np.ndarray, visemes: list) -> list[tuple[int, bytes]]:
        return await asyncio.to_thread(_render, self.session, audio, visemes)

    async def cut(self, visemes: list, at: int) -> None:
        _apply_cut(self.session, visemes, at)

    def close(self) -> None:
        pass


def _worker(conn) -> None:
    import cv2
    cv2.setNumThreads(1)
    from avatar_engine.engine import AvatarSession
    sessions = {}
    while True:
        try:
            op, sid, args = conn.recv()
        except EOFError:
            return
        try:
            if op == "open":
                sessions[sid] = AvatarSession(args)
                out = None
            elif op == "render":
                out = _render(sessions[sid], *args)
            elif op == "cut":
                _apply_cut(sessions[sid], *args)
                out = None
            elif op == "close":
                sessions.pop(sid, None)
                out = None
            else:
                raise ValueError(op)
            conn.send((True, out))
        except Exception as e:  # report, keep serving other sessions
            conn.send((False, f"{type(e).__name__}: {e}"))


class _Worker:
    def __init__(self, ctx):
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_worker, args=(child,), daemon=True)
        self.proc.start()
        child.close()
        self.lock = threading.Lock()
        self.sessions = 0

    def call(self, op, sid, args=None):
        with self.lock:
            self.conn.send((op, sid, args))
            ok, out = self.conn.recv()
        if not ok:
            raise RuntimeError(f"render worker: {out}")
        return out


class RenderPool:
    def __init__(self, size: int | None = None):
        self.size = size or int(os.environ.get("BOTBUILDER_RENDER_WORKERS", 0)) or os.cpu_count() or 2
        self._workers: list[_Worker] = []
        self._ids = itertools.count()
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if not self._workers:
                ctx = mp.get_context("spawn")
                self._workers = [_Worker(ctx) for _ in range(self.size)]

    def pick(self) -> _Worker:
        self.start()
        return min(self._workers, key=lambda w: w.sessions)

    def renderer(self, avatar) -> "PooledRenderer":
        return PooledRenderer(self, avatar)

    def shutdown(self) -> None:
        for w in self._workers:
            w.proc.terminate()
        self._workers = []


class PooledRenderer:
    def __init__(self, pool: RenderPool, avatar):
        self.worker = pool.pick()
        self.worker.sessions += 1
        self.sid = next(pool._ids)
        self.frame_index = 0
        self._opened = asyncio.to_thread(self.worker.call, "open", self.sid, avatar)
        self._closed = False

    async def _ready(self):
        if self._opened is not None:
            await self._opened
            self._opened = None

    async def render(self, audio, visemes):
        await self._ready()
        frames = await asyncio.to_thread(self.worker.call, "render", self.sid, (audio, visemes))
        if frames:
            self.frame_index = frames[-1][0] + 1
        return frames

    async def cut(self, visemes, at):
        await self._ready()
        await asyncio.to_thread(self.worker.call, "cut", self.sid, (visemes, at))
        if at < self.frame_index * SAMPLES_PER_FRAME:
            self.frame_index = at // SAMPLES_PER_FRAME

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self.worker.sessions -= 1
            try:
                self.worker.call("close", self.sid)
            except Exception:
                pass
