"""Bot Builder tests. Face-dependent ones need AVATAR_TEST_FACE=<portrait>."""
from __future__ import annotations

import asyncio
import json
import os
import struct
from types import SimpleNamespace as NS

import numpy as np
import pytest

from botbuilder_v1 import brain as B
from botbuilder_v1 import db, prompts
from botbuilder_v1.voice import SentenceSplitter, speakable

FACE = os.environ.get("AVATAR_TEST_FACE")
needs_face = pytest.mark.skipif(not FACE, reason="set AVATAR_TEST_FACE to a portrait image")


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("BOTBUILDER_OFFLINE", "1")
    monkeypatch.setenv("AVATAR_DATA_DIR", str(tmp_path))


CONTENT = {"about": "We teach pottery online.", "offer": "The course is 99 dollars with a 30-day refund.",
           "faq": [{"q": "Do I need a kiln?", "a": "No, every project uses air-dry clay."}],
           "slides": [{"title": "Clay basics", "body": "Air-dry clay needs no kiln. Keep it covered."},
                      {"title": "Tools", "body": "You need a knife, a sponge and a rolling pin."}],
           "lessons": []}


def make_bot(type="sales", checkout="https://example.com/pay", **kw):
    bot, token = db.create_bot(type=type, name="Ava", business="Clay Co", content=dict(CONTENT, **kw),
                               avatar_id=None, checkout_url=checkout)
    return bot, token


# ---- text plumbing ---------------------------------------------------------
def test_splitter_streams_sentences_and_early_comma():
    s = SentenceSplitter()
    out = []
    for tok in ["Sure, the course ", "costs 99 dollars, ", "and it has a refund. ", "Want", " the link? Ok"]:
        out += s.push(tok)
    out += s.flush()
    assert out[0] == "Sure, the course costs 99 dollars,"        # first piece may end at a comma
    assert out[1:] == ["and it has a refund.", "Want the link?", "Ok"]


def test_speakable_strips_urls_and_markdown():
    assert speakable("**Go** to https://x.com/a now") == "Go to the link on screen now"


# ---- prompts and tools -----------------------------------------------------
def test_tools_depend_on_bot():
    sales, _ = make_bot("sales", slides=[])
    names = [t["name"] for t in prompts.tools(sales)]
    assert names == ["show_checkout_link", "save_lead"]
    nopay, _ = make_bot("sales", checkout=None, slides=[])
    assert "show_checkout_link" not in [t["name"] for t in prompts.tools(nopay)]
    course, _ = make_bot("course", lessons=[{"title": "L1", "body": "b"}])
    assert [t["name"] for t in prompts.tools(course)][-1] == "mark_lesson_complete"
    for t in prompts.tools(course):
        assert t["strict"] and t["eager_input_streaming"] and t["input_schema"]["additionalProperties"] is False
    sp = prompts.system_prompt(course)
    assert "AI" in sp and "Do I need a kiln?" in sp and "Lesson 0: L1" in sp


def test_validate_tool_input():
    bot, _ = make_bot("webinar")
    slide = next(t for t in prompts.tools(bot) if t["name"] == "show_slide")
    assert B.validate_tool_input(slide, {"index": 1}) is None
    assert "missing" in B.validate_tool_input(slide, {})
    assert "integer" in B.validate_tool_input(slide, {"index": "1"})
    assert "integer" in B.validate_tool_input(slide, {"index": True})
    assert "unexpected" in B.validate_tool_input(slide, {"index": 1, "x": 2})


# ---- Claude brain against a fake SDK client --------------------------------
class FakeStream:
    def __init__(self, turn):
        self.turn = turn

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def __aiter__(self):
        return self._events()

    async def _events(self):
        for t in self.turn.get("text", []):
            await asyncio.sleep(0)
            yield NS(type="text", text=t)

    async def get_final_message(self):
        content = [NS(type="text", text="".join(self.turn.get("text", [])))]
        for i, (name, inp) in enumerate(self.turn.get("tools", [])):
            content.append(NS(type="tool_use", id=f"tu{i}", name=name, input=inp))
        return NS(stop_reason=self.turn.get("stop", "tool_use" if self.turn.get("tools") else "end_turn"),
                  content=content)


class FakeClient:
    def __init__(self, turns):
        self.turns, self.calls = list(turns), []
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **kw):
        self.calls.append({**kw, "messages": list(kw["messages"])})
        return FakeStream(self.turns.pop(0))


async def collect(brain, text, tools_run):
    async def run_tool(name, args):
        tools_run.append((name, args))
        return "ok"
    return "".join([t async for t in brain.reply(text, run_tool)])


def test_claude_brain_streams_runs_tools_and_continues():
    bot, _ = make_bot("webinar")
    fake = FakeClient([{"text": ["Here is ", "slide one. "], "tools": [("show_slide", {"index": 0})]},
                       {"text": ["It covers clay."]}])
    br = B.ClaudeBrain(bot, client=fake)
    ran = []
    said = asyncio.run(collect(br, "start", ran))
    assert said == "Here is slide one. It covers clay."
    assert ran == [("show_slide", {"index": 0})]
    first = fake.calls[0]
    assert first["model"] == "claude-opus-5-5" and first["output_config"] == {"effort": "low"}
    assert first["fallbacks"] == "default" and first["betas"] == ["server-side-fallback-2026-07-01"]
    assert first["system"][0]["cache_control"] == {"type": "ephemeral"}
    # second call carries the assistant turn and the tool result
    roles = [m["role"] for m in fake.calls[1]["messages"]]
    assert roles == ["user", "assistant", "user"]
    assert fake.calls[1]["messages"][2]["content"][0]["tool_use_id"] == "tu0"


def test_claude_brain_rejects_bad_tool_input_without_running_it():
    bot, _ = make_bot("webinar")
    fake = FakeClient([{"text": ["x "], "tools": [("show_slide", {"index": "zero"})]}, {"text": ["ok"]}])
    br = B.ClaudeBrain(bot, client=fake)
    ran = []
    asyncio.run(collect(br, "start", ran))
    assert ran == []
    res = fake.calls[1]["messages"][2]["content"][0]
    assert res["is_error"] and "integer" in res["content"]


def test_claude_brain_refusal_speaks_fallback_line():
    bot, _ = make_bot()
    br = B.ClaudeBrain(bot, client=FakeClient([{"text": [], "stop": "refusal"}]))
    said = asyncio.run(collect(br, "bad", []))
    assert "can't help" in said and br.messages[-1]["role"] == "assistant"


def test_claude_brain_interrupt_leaves_valid_history():
    bot, _ = make_bot()

    class Slow(FakeStream):
        async def _events(self):
            yield NS(type="text", text="The course costs ")
            await asyncio.sleep(10)

    fake = FakeClient([{}])
    fake.beta = NS(messages=NS(stream=lambda **kw: Slow({})))
    br = B.ClaudeBrain(bot, client=fake)

    async def go():
        async def consume():
            async for _ in br.reply("price?", lambda n, a: None):
                pass
        t = asyncio.create_task(consume())
        await asyncio.sleep(0.05)
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t
    asyncio.run(go())
    assert [m["role"] for m in br.messages] == ["user", "assistant"]
    assert "The course costs" in br.messages[-1]["content"] and "interrupted" in br.messages[-1]["content"]


# ---- offline brain ---------------------------------------------------------
def test_offline_brain_answers_and_uses_tools():
    bot, _ = make_bot("webinar")
    br = B.OfflineBrain(bot)
    ran = []
    assert "air-dry" in asyncio.run(collect(br, "Do I need a kiln?", ran))
    assert "AI" in asyncio.run(collect(br, "are you a real person?", ran))
    asyncio.run(collect(br, "yes, begin", ran))
    asyncio.run(collect(br, "I'd like to buy", ran))
    asyncio.run(collect(br, "sure, my email is a@b.co", ran))
    assert [n for n, _ in ran] == ["show_slide", "show_checkout_link", "save_lead"]


# ---- storage ---------------------------------------------------------------
def test_owner_token_and_usage():
    bot, token = make_bot()
    assert db.check_owner(bot, token) and not db.check_owner(bot, "nope") and not db.check_owner(bot, "")
    assert token not in json.dumps(bot.__dict__)          # only the hash is stored
    c = db.start_conversation(bot)
    db.end_conversation(c, 90)
    assert abs(db.minutes_used(bot) - 1.5) < 1e-6
    assert bot.minutes_allowance == 50


# ---- engine: rewind for barge-in -------------------------------------------
@needs_face
def test_session_rewind_rerenders_from_cut():
    import cv2
    from avatar_engine.engine import AvatarSession
    from avatar_engine.face import build_avatar
    from avatar_engine import visemes as V
    s = AvatarSession(build_avatar(cv2.imread(FACE)))
    s.add_visemes([(0.0, 0.4, "aa")], 0)
    s.push_audio(np.zeros(640 * 10, np.float32))
    s.rewind(4)
    assert s.frame_index == 4 and all(e <= 4 * 640 for _, e, _ in s.track.segments)
    i, _ = s.idle_frame()
    assert i == 4


# ---- the app, end to end ---------------------------------------------------
@needs_face
def test_create_edit_talk_flow(monkeypatch):
    from fastapi.testclient import TestClient
    from botbuilder_v1 import app as A
    from botbuilder_v1 import live as L
    monkeypatch.setenv("ADMIN_PASSWORD", "pw")
    monkeypatch.setattr(L, "LEAD", 0.2)
    c = TestClient(A.app)
    with open(FACE, "rb") as f:
        img = f.read()
    form = {"type": "sales", "name": "Ava", "business": "Clay Co", "about": CONTENT["about"],
            "offer": CONTENT["offer"], "faq": json.dumps(CONTENT["faq"]), "checkout_url": "https://example.com/pay"}
    assert c.post("/api/bots", data=form, files={"image": ("f.png", img)}).status_code == 400   # no consent
    assert c.post("/api/bots", data={**form, "consent": "true", "checkout_url": "http://x"},
                  files={"image": ("f.png", img)}).status_code == 400                         # not https
    r = c.post("/api/bots", data={**form, "consent": "true"}, files={"image": ("f.png", img)})
    assert r.status_code == 200, r.text
    slug, token = r.json()["slug"], r.json()["token"]
    assert c.get(f"/talk/{slug}").status_code == 200
    assert c.get(f"/api/bots/{slug}/owner").status_code == 403
    assert c.get(f"/api/bots/{slug}/owner", headers={"X-Owner-Token": token}).status_code == 200
    r = c.put(f"/api/bots/{slug}", headers={"X-Owner-Token": token}, json={"name": "Ava 2"})
    assert r.json()["bot"]["name"] == "Ava 2"
    assert c.get("/api/admin/bots", headers={"X-Admin-Password": "bad"}).status_code == 403
    assert c.get("/api/admin/bots", headers={"X-Admin-Password": "pw"}).json()["bots"][0]["slug"] == slug

    with c.websocket_connect(f"/live/{slug}") as ws:
        hello = json.loads(ws.receive_text())
        assert hello["type"] == "hello" and hello["brain"] == "offline"
        got = {"F": [], "A": [], "json": []}

        def pump(until):
            while True:
                m = ws.receive()
                if m.get("bytes"):
                    b = m["bytes"]
                    got[chr(b[0])].append(struct.unpack("<I", b[1:5])[0])
                elif m.get("text"):
                    got["json"].append(json.loads(m["text"]))
                    if until(got["json"][-1]):
                        return got["json"][-1]

        greet = pump(lambda j: j["type"] == "say")
        assert "AI assistant" in greet["text"]
        # Wait for some speech audio, then barge in.
        while len(got["A"]) < 3:
            m = ws.receive()
            if m.get("bytes") and m["bytes"][:1] == b"A":
                got["A"].append(struct.unpack("<I", m["bytes"][1:5])[0])
        ws.send_text(json.dumps({"type": "user", "text": "I want to buy", "at": got["A"][0]}))
        cut = pump(lambda j: j["type"] == "cut")
        assert cut["at"] % 640 == 0 and cut["at"] > got["A"][0]
        ui = pump(lambda j: j["type"] == "ui")
        assert ui["action"] == "checkout" and ui["url"] == "https://example.com/pay"
        frames_after = []
        while len(frames_after) < 5:
            m = ws.receive()
            if m.get("bytes") and m["bytes"][:1] == b"F":
                frames_after.append(struct.unpack("<I", m["bytes"][1:5])[0])
        assert frames_after[0] == cut["at"] // 640          # re-rendered from the cut
        assert frames_after == list(range(frames_after[0], frames_after[0] + 5))
    owner = c.get(f"/api/bots/{slug}/owner", headers={"X-Owner-Token": token}).json()
    lines = owner["conversations"][0]["lines"]
    assert any(l["role"] == "user" and "buy" in l["text"] for l in lines)
    assert any(l["role"] == "tool" for l in lines)
