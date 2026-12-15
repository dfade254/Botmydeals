"""One live conversation over one WebSocket: the server owns the clock.

Server → client
  binary  b"A" + uint32 LE sample position + PCM16 mono 16 kHz   (speech only)
  binary  b"F" + uint32 LE frame index + JPEG                     (25 fps, always)
  text    {"type": "hello", "bot": {...}, "brain": "claude"|"offline", "sample_rate": 16000, "fps": 25}
          {"type": "say", "role": "bot"|"user", "text": ..., "at": sample}   transcript
          {"type": "ui", "action": "checkout"|"slide"|"progress", ..., "at": sample}
          {"type": "cut", "at": sample}   drop audio/frames from this sample on (barge-in)
          {"type": "limit", "text": ...}  out of minutes / conversation too long
Client → server
  text    {"type": "user", "text": "...", "at": <sample the client is playing>}
          {"type": "stop", "at": <sample>}

Frame i covers samples [i*640, (i+1)*640). The client plays audio chunk p at
anchor + p/16000 on its AudioContext and shows the frame for its current
sample, so lips stay in sync whatever the network does. The server renders
up to LEAD seconds ahead of real time; when the visitor cuts in, it rewinds
the avatar to just past what they have heard and re-renders from there.
"""
from __future__ import annotations

import asyncio
import json
import re
import struct
import time

import numpy as np
from fastapi import WebSocket

from avatar_engine.audio import FPS, SAMPLE_RATE, SAMPLES_PER_FRAME
from avatar_engine.face import Avatar

from . import db, prompts
from .brain import make_brain
from .render import LocalRenderer
from .voice import EspeakVoice, SentenceSplitter, speakable

LEAD = 0.6                      # seconds rendered ahead of real time
SLICE = 2                       # frames rendered per step
CUT_MARGIN = int(0.12 * SAMPLE_RATE)
MAX_CONVERSATION_S = 20 * 60
MAX_USER_TEXT = 500
_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


class LiveConversation:
    def __init__(self, ws: WebSocket, bot: db.Bot, avatar: Avatar, brain=None, voice=None, renderer=None):
        self.ws, self.bot = ws, bot
        self.renderer = renderer or LocalRenderer(avatar)
        self.brain = brain or make_brain(bot)
        self.voice = voice or EspeakVoice(bot.voice)
        self.pending = np.zeros(0, np.float32)    # speech not yet rendered
        self.pending_visemes: list[tuple[list, int]] = []
        self.ui_queue: list[dict] = []
        self.speech_end = 0                        # sample where queued speech ends
        self.turn: asyncio.Task | None = None
        self.conv_id = db.start_conversation(bot)
        self.started = time.monotonic()
        self.closed = False
        self._send_lock = asyncio.Lock()
        self._render_lock = asyncio.Lock()   # rewinds never interleave with a render

    # ---- clock ---------------------------------------------------------
    @property
    def generated(self) -> int:
        return self.renderer.frame_index * SAMPLES_PER_FRAME

    def queue_end(self) -> int:
        """Sample position where newly queued speech would start."""
        return max(self.generated + len(self.pending), self.generated)

    async def send_json(self, obj: dict) -> None:
        async with self._send_lock:
            await self.ws.send_text(json.dumps(obj))

    async def send_bytes(self, data: bytes) -> None:
        async with self._send_lock:
            await self.ws.send_bytes(data)

    async def clock(self) -> None:
        t0 = time.monotonic()
        base = self.generated
        while not self.closed:
            target = base + int((time.monotonic() - t0 + LEAD) * SAMPLE_RATE)
            if self.generated + SLICE * SAMPLES_PER_FRAME > target:
                await asyncio.sleep(0.01)
                continue
            async with self._render_lock:
                n = SLICE * SAMPLES_PER_FRAME
                start = self.generated
                chunk = np.zeros(n, np.float32)
                take = min(n, len(self.pending))
                if take:
                    chunk[:take] = self.pending[:take]
                    self.pending = self.pending[take:]
                visemes, self.pending_visemes = self.pending_visemes, []
                frames = await self.renderer.render(chunk, visemes)
                if take:
                    pcm = (np.clip(chunk[:take], -1, 1) * 32767).astype("<i2").tobytes()
                    await self.send_bytes(b"A" + struct.pack("<I", start) + pcm)
                for i, jpg in frames:
                    await self.send_bytes(b"F" + struct.pack("<I", i) + jpg)
            if time.monotonic() - self.started > MAX_CONVERSATION_S:
                await self.send_json({"type": "limit", "text": "This conversation has reached its time limit."})
                self.closed = True

    # ---- speech --------------------------------------------------------
    async def speak(self, text: str) -> None:
        text = speakable(text)
        if not text:
            return
        audio, segs = await self.voice.synth(text)
        at = self.queue_end()
        self.pending = np.concatenate([self.pending, audio])
        self.pending_visemes.append((segs, at))
        self.speech_end = at + len(audio)
        await self.send_json({"type": "say", "role": "bot", "text": text, "at": at})

    def ui_at(self) -> int:
        """UI actions appear when playback reaches the speech queued so far."""
        return self.queue_end()

    async def cut(self, heard: int) -> None:
        """Stop talking just past what the visitor has heard."""
        if self.turn and not self.turn.done():
            self.turn.cancel()
            try:
                await self.turn
            except (asyncio.CancelledError, Exception):
                pass
        async with self._render_lock:
            at = max(0, int(heard) + CUT_MARGIN)
            at = -(-at // SAMPLES_PER_FRAME) * SAMPLES_PER_FRAME      # frame boundary, rounded up
            if self.speech_end <= at:
                return                                                 # nothing left unheard
            visemes, self.pending_visemes = self.pending_visemes, []
            if at < self.generated:
                self.pending = np.zeros(0, np.float32)
            else:
                self.pending = self.pending[:at - self.generated]
            await self.renderer.cut(visemes, at)
            self.speech_end = at
            await self.send_json({"type": "cut", "at": at})

    # ---- tools ---------------------------------------------------------
    async def run_tool(self, name: str, args: dict) -> str:
        c = self.bot.content
        if name == "show_checkout_link":
            if not self.bot.checkout_url:
                return "No checkout link is configured."
            await self.send_json({"type": "ui", "action": "checkout", "url": self.bot.checkout_url, "at": self.ui_at()})
            db.add_line(self.conv_id, "tool", "showed checkout link")
            return "The checkout button is now on the visitor's screen."
        if name == "show_slide":
            i, slides = args["index"], c.get("slides", [])
            if not 0 <= i < len(slides):
                return f"There is no slide {i}; slides are 0 to {len(slides) - 1}."
            await self.send_json({"type": "ui", "action": "slide", "index": i, "title": slides[i].get("title", ""),
                                  "body": slides[i].get("body", ""), "at": self.ui_at()})
            db.add_line(self.conv_id, "tool", f"showed slide {i}")
            return f"Slide {i} is on screen."
        if name == "save_lead":
            email = args["email"].strip()
            if not _EMAIL.match(email):
                return "That does not look like a valid email address; ask the visitor to repeat it."
            db.add_lead(self.bot, self.conv_id, email, args.get("note", "")[:300])
            db.add_line(self.conv_id, "tool", f"saved lead {email}")
            return "Saved."
        if name == "mark_lesson_complete":
            i, lessons = args["lesson"], c.get("lessons", [])
            if not 0 <= i < len(lessons):
                return f"There is no lesson {i}."
            db.mark_lesson(self.bot, self.conv_id, i)
            await self.send_json({"type": "ui", "action": "progress", "lesson": i, "at": self.ui_at()})
            return f"Lesson {i} marked complete."
        return "Unknown tool."

    # ---- turns ---------------------------------------------------------
    async def respond(self, user_text: str) -> None:
        splitter = SentenceSplitter()
        said = []
        try:
            async for delta in self.brain.reply(user_text, self.run_tool):
                for piece in splitter.push(delta):
                    said.append(piece)
                    await self.speak(piece)
            for piece in splitter.flush():
                said.append(piece)
                await self.speak(piece)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # LLM/network failure: say so instead of going silent
            print(f"[botbuilder] reply failed: {type(e).__name__}: {e}")
            said.append("Sorry, I lost my train of thought. Could you say that again?")
            await self.speak(said[-1])
        finally:
            if said:
                db.add_line(self.conv_id, "bot", " ".join(said))

    async def on_user(self, text: str, heard: int) -> None:
        text = text.strip()[:MAX_USER_TEXT]
        if not text:
            return
        await self.cut(heard)
        db.add_line(self.conv_id, "user", text)
        await self.send_json({"type": "say", "role": "user", "text": text, "at": heard})
        self.turn = asyncio.create_task(self.respond(text))

    async def run(self) -> None:
        bot = self.bot
        await self.send_json({"type": "hello", "bot": bot.public(), "sample_rate": SAMPLE_RATE, "fps": FPS,
                              "brain": type(self.brain).__name__.replace("Brain", "").lower()})
        clock = asyncio.create_task(self.clock())
        self.turn = asyncio.create_task(self.speak(prompts.greeting(bot)))
        try:
            while not self.closed:
                msg = await self.ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if not msg.get("text"):
                    continue
                try:
                    m = json.loads(msg["text"])
                    kind, heard = m.get("type"), int(m.get("at", 0))
                except (ValueError, TypeError, AttributeError):
                    continue
                if kind == "user":
                    await self.on_user(str(m.get("text", "")), heard)
                elif kind == "stop":
                    await self.cut(heard)
            if clock.done() and clock.exception():
                raise clock.exception()
        finally:
            self.closed = True
            clock.cancel()
            self.renderer.close()
            if self.turn:
                self.turn.cancel()
            db.end_conversation(self.conv_id, time.monotonic() - self.started)
