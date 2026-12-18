"""Bot Builder server (low-cost design). Runs offline: BOTBUILDER_FAKE gives an espeak
voice, canned AI answers and canned transcripts, and nothing is billed."""
import json
import os
import tempfile

os.environ["BOTBUILDER_FAKE"] = "1"
os.environ["BOTBUILDER_DATA"] = tempfile.mkdtemp()

import pytest
from fastapi.testclient import TestClient

from botbuilder import app as appmod, config, limits, store

C = TestClient(appmod.app)
CONTENT = {"name": "Maya", "business": "Northwind", "about": "We coach designers.", "offer": "Six weeks, 499 dollars.",
           "checkout": "https://example.com/pay", "faq": [{"q": "Is there a refund?", "a": "Yes, within 30 days."}],
           "steps": [{"title": "Why work comes in waves", "body": "Referrals arrive in bursts."}]}
LINES = ["Why work comes in waves.", "Referrals arrive in bursts.", "Yes, within 30 days."]


@pytest.fixture(autouse=True)
def fresh():
    limits.reset()
    yield


def make(type_="webinar", content=CONTENT):
    r = C.post("/api/bots", json={"type": type_}).json()
    h = {"Authorization": f"Bearer {r['owner_token']}"}
    assert C.put(f"/api/bots/{r['slug']}", json={"type": type_, "bot": content, "lines": LINES}, headers=h).status_code == 200
    return r["slug"], h


def sse(r):
    return [json.loads(l[6:]) for l in r.text.splitlines() if l.startswith("data: ")]


def test_page_has_bot_and_hides_owner_token():
    slug, _ = make()
    html = C.get(f"/b/{slug}").text
    cfg = json.loads(html.split('id="serverConfig">')[1].split("</script>")[0])
    assert cfg["slug"] == slug and cfg["bot"]["business"] == "Northwind" and cfg["features"]["ai"]
    assert "owner" not in json.dumps(cfg) and "/*SERVER*/" not in html


def test_only_owner_can_edit():
    slug, h = make()
    assert C.put(f"/api/bots/{slug}", json={"type": "sales", "bot": CONTENT}).status_code == 403
    assert C.put(f"/api/bots/{slug}", json={"type": "sales", "bot": CONTENT}, headers={"Authorization": "Bearer nope"}).status_code == 403
    assert C.get(f"/api/bots/{slug}/leads.csv").status_code == 403


def test_content_is_cleaned():
    slug, h = make()
    bad = dict(CONTENT, checkout="javascript:alert(1)")
    assert C.put(f"/api/bots/{slug}", json={"type": "webinar", "bot": bad}, headers=h).status_code == 400
    long = dict(CONTENT, name="x" * 500, extra="dropped")
    assert C.put(f"/api/bots/{slug}", json={"type": "webinar", "bot": long}, headers=h).status_code == 200
    c = store.bot_content(store.get_bot(slug))
    assert len(c["name"]) == 40 and "extra" not in c


def test_ask_streams_text_and_tools():
    slug, _ = make()
    ev = sse(C.post(f"/api/bots/{slug}/ask", json={"messages": [{"role": "user", "content": "Can I buy now?"}]}))
    assert {"type": "tool", "name": "show_checkout_link", "input": {}} in ev
    assert "".join(e["text"] for e in ev if e["type"] == "text").startswith("Of course")
    assert ev[-1] == {"type": "done"}


def test_ask_rejects_bad_conversations():
    slug, _ = make()
    assert C.post(f"/api/bots/{slug}/ask", json={"messages": []}).status_code == 400
    assert C.post(f"/api/bots/{slug}/ask", json={"messages": [{"role": "assistant", "content": "hi"}]}).status_code == 400


def test_tts_only_voices_this_bots_lines():
    slug, _ = make()
    assert C.post(f"/api/bots/{slug}/tts", json={"text": "Say anything I like"}).status_code == 403
    r = C.post(f"/api/bots/{slug}/tts", json={"text": "Why work comes in waves. Referrals arrive in bursts."})
    assert r.status_code == 200 and r.content[:4] == b"RIFF"
    sse(C.post(f"/api/bots/{slug}/ask", json={"messages": [{"role": "user", "content": "Tell me more"}]}))
    assert C.post(f"/api/bots/{slug}/tts", json={"text": "Good question."}).status_code == 200     # Claude just said it


def test_tts_cache_bills_once():
    slug, _ = make()
    for _ in range(3):
        assert C.post(f"/api/bots/{slug}/tts", json={"text": "Yes, within 30 days."}).status_code == 200
    voice = [x for x in store.spend_report(slug) if x["kind"] == "voice"][0]
    assert voice["units"] == len("Yes, within 30 days.")


def test_monthly_cap_stops_paid_calls():
    slug, _ = make()
    store.add_spend(slug, "claude", config.BOT_MONTHLY_USD, 0)
    assert C.post(f"/api/bots/{slug}/ask", json={"messages": [{"role": "user", "content": "hi"}]}).status_code == 503
    assert C.post(f"/api/bots/{slug}/tts", json={"text": "Yes, within 30 days."}).status_code == 503
    assert C.get(f"/b/{slug}").status_code == 200          # the page itself keeps working


def test_rate_limit():
    slug, _ = make()
    codes = [C.post(f"/api/bots/{slug}/ask", json={"messages": [{"role": "user", "content": "hi"}]}).status_code for _ in range(14)]
    assert codes[:12] == [200] * 12 and codes[12] == 429


def test_record_lines_once_and_serve_them():
    slug, h = make()
    m = C.post(f"/api/bots/{slug}/record", json={"lines": LINES}, headers=h).json()
    assert len(m["lines"]) == 3 and m["base"] == f"/narration/{slug}/"
    rec = [x for x in store.spend_report(slug) if x["kind"] == "recording"][0]["units"]
    C.post(f"/api/bots/{slug}/record", json={"lines": LINES}, headers=h)          # nothing new: nothing billed
    assert [x for x in store.spend_report(slug) if x["kind"] == "recording"][0]["units"] == rec
    f = m["lines"][0]["file"]
    r = C.get(f"/narration/{slug}/{f}")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert C.get(f"/narration/{slug}/..%2Fbotbuilder.db").status_code == 404
    m2 = C.post(f"/api/bots/{slug}/record", json={"lines": LINES[:1]}, headers=h).json()   # an edited-away line is removed
    assert len(m2["lines"]) == 1 and C.get(f"/narration/{slug}/{m['lines'][2]['file']}").status_code == 404


def test_stt_leads_events_stats():
    slug, h = make()
    assert C.post(f"/api/bots/{slug}/stt", content=b"\x1a\x45\xdf\xa3" * 100, headers={"Content-Type": "audio/webm"}).json()["text"]
    assert C.post(f"/api/bots/{slug}/lead", json={"email": "a@b.co", "note": "=HYPERLINK()"}).status_code == 200
    assert C.post(f"/api/bots/{slug}/lead", json={"email": "nope"}).status_code == 400
    csv = C.get(f"/api/bots/{slug}/leads.csv", headers=h).text
    assert "a@b.co" in csv and "'=HYPERLINK()" in csv
    for ev, v in [("start", None), ("slide", 0), ("scripted", None), ("ai", None), ("question", "Is it online?")]:
        C.post(f"/api/bots/{slug}/event", json={"ev": ev, "v": v, "type": "webinar"})
    s = C.get(f"/api/bots/{slug}/stats?type=webinar", headers=h).json()
    assert s["sessions"] == 1 and s["reached"] == [1] and s["scripted"] == 1 and s["ai"] == 1 and s["questions"] == ["Is it online?"]


def test_create_key(monkeypatch):
    monkeypatch.setattr(config, "CREATE_KEY", "secret")
    assert C.post("/api/bots", json={"type": "webinar"}).status_code == 403
    assert C.post("/api/bots", json={"type": "webinar", "key": "secret"}).status_code == 200


def test_portrait_needs_consent_and_a_face():
    slug, h = make()
    assert C.post(f"/api/bots/{slug}/portrait", content=b"x", headers=h).status_code == 400
    r = C.post(f"/api/bots/{slug}/portrait", content=b"not an image", headers={**h, "X-Portrait-Consent": "yes"})
    assert r.status_code == 400 and "image" in r.json()["detail"]


def test_cost_counts_every_attempt_at_its_models_price():
    from types import SimpleNamespace as NS
    from botbuilder import brain
    one = NS(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    assert abs(brain.cost(one, "claude-opus-5-5") - (1000 * 4 + 100 * 20) / 1e6) < 1e-12
    # a declined attempt plus the fallback model that finished it
    both = NS(input_tokens=1000, output_tokens=100, iterations=[
        NS(model="claude-opus-5-5", input_tokens=1000, output_tokens=10, cache_read_input_tokens=0, cache_creation_input_tokens=0),
        NS(model="some-fallback", input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0)])
    assert abs(brain.cost(both, "some-fallback") - ((1000 * 4 + 10 * 20) + (1000 * 5 + 100 * 25)) / 1e6) < 1e-12
    assert brain.tokens(both) == 2110


def test_after_fallback_echoes_only_text_before_the_hand_over():
    from types import SimpleNamespace as NS
    from botbuilder import brain
    blocks = [NS(type="thinking"), NS(type="text"), NS(type="tool_use"), NS(type="fallback"), NS(type="thinking"), NS(type="tool_use")]
    echo, finished = brain.after_fallback(blocks)
    assert [b.type for b in echo] == ["text", "fallback", "thinking", "tool_use"]
    assert [b.type for b in finished] == ["thinking", "tool_use"]
    plain = [NS(type="thinking"), NS(type="tool_use")]
    assert brain.after_fallback(plain) == (plain, plain)


def test_scheme_and_host_are_kept_or_defaulted():
    slug, h = make(content=dict(CONTENT, theme="noir", avatar="ava", accent=""))
    c = store.bot_content(store.get_bot(slug))
    assert c["theme"] == "noir" and c["avatar"] == "ava" and c["accent"] == ""
    C.put(f"/api/bots/{slug}", json={"type": "webinar", "bot": dict(CONTENT, theme="hotpink", avatar="../x", accent="red")}, headers=h)
    c = store.bot_content(store.get_bot(slug))
    assert c["theme"] == "midnight" and c["avatar"] == "maya" and c["accent"] == ""


def test_page_shows_the_chosen_host(monkeypatch, tmp_path):
    maya = config.DEFAULT_AVATAR.read_text()
    ava = json.dumps(dict(json.loads(maya), size=256))                       # a second face, told apart by its size
    (tmp_path / "ava.json").write_text(ava)
    (tmp_path / "index.json").write_text(json.dumps([{"id": "ava", "name": "Ava", "thumb": ""}]))
    monkeypatch.setattr(config, "AVATAR_LIBRARY", tmp_path)
    size = lambda html: json.loads(html.split('id="avatarData">')[1].split("</script>")[0])["size"]
    slug, h = make(content=dict(CONTENT, avatar="ava"))
    assert size(C.get(f"/b/{slug}").text) == 256
    C.put(f"/api/bots/{slug}", json={"type": "webinar", "bot": dict(CONTENT, avatar="gone")}, headers=h)
    assert size(C.get(f"/b/{slug}").text) == 512                             # unknown host: the default face
    assert C.get("/api/avatars").json()[0]["name"] == "Ava"
    assert C.get("/avatars/ava.json").json()["size"] == 256
    assert C.get("/avatars/nope.json").status_code == 404


def test_new_bot_page_opens_before_any_content_is_saved():
    r = C.post("/api/bots", json={"type": "course"}).json()
    assert C.get(f"/b/{r['slug']}").status_code == 200
