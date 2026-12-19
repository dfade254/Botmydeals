"""DispoHype deal agent. Runs offline: DEALAGENT_FAKE gives canned drafts and transcripts and
skips Bubble, so nothing is billed or posted."""
import datetime as dt
import os
import tempfile

os.environ["DEALAGENT_FAKE"] = "1"
os.environ["DEALAGENT_DATA"] = tempfile.mkdtemp()
os.environ["DEALAGENT_API_KEY"] = "test-key"
os.environ["DEALAGENT_SESSION_SECRET"] = "test-secret"

import pytest
from fastapi.testclient import TestClient

from dealagent import app as appmod, posts, products, session, store

C = TestClient(appmod.app)
KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture(autouse=True)
def fresh():
    appmod.reset_limits()
    yield


def panel(store_id="store123"):
    r = C.post("/api/session", json={"store_id": store_id, "store_name": "Green Room", "timezone": "America/Denver"}, headers=KEY)
    assert r.status_code == 200
    token = r.json()["url"].split("#t=")[1]
    return {"Authorization": f"Bearer {token}"}


def today():
    return dt.datetime.now(posts.tz("America/Denver")).date()


def test_session_needs_the_api_key():
    assert C.post("/api/session", json={"store_id": "s"}).status_code == 401
    assert C.post("/api/session", json={"store_id": "s"}, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert C.post("/api/session", json={}, headers=KEY).status_code == 400


def test_bad_timezone_falls_back():
    r = C.post("/api/session", json={"store_id": "s", "timezone": "Mars/Base"}, headers=KEY)
    tok = r.json()["url"].split("#t=")[1]
    assert session.read(tok)["z"] == "America/Los_Angeles"


def test_forged_or_missing_token_is_refused():
    h = panel()
    tok = h["Authorization"][7:]
    body, sig = tok.split(".")
    assert C.get("/api/me", headers={"Authorization": f"Bearer {body}.{sig[:-2]}xx"}).status_code == 401
    assert C.get("/api/me").status_code == 401
    assert C.get("/api/me", headers=h).json()["store"] == "Green Room"


def test_panel_is_framed_only_by_the_site():
    r = C.get("/panel")
    assert "frame-ancestors" in r.headers["content-security-policy"]
    assert "dispohype.com" in r.headers["content-security-policy"]
    assert "Post a" in r.text


def test_talk_drafts_then_yes_publishes_once():
    h = panel()
    r = C.post("/api/talk", json={"said": "20 percent off on all Stiiizy pods"}, headers=h).json()
    assert r["action"] == "draft" and r["posts"][0]["title"].startswith("20% off")
    r2 = C.post("/api/talk", json={"said": "yes post it", "posts": r["posts"], "last_say": r["say"]}, headers=h).json()
    assert r2["action"] == "publish" and r2["published"]["ok"]
    first_id = r2["published"]["results"][0]["id"]
    # the same post again (a double tap) is not a second post
    r3 = C.post("/api/publish", json={"posts": r["posts"]}, headers=h).json()
    assert r3["results"][0]["id"] == first_id


def test_publish_checks_every_post():
    h = panel()
    past = (today() - dt.timedelta(days=3)).isoformat()
    bad = {"kind": "deal", "title": "Old deal", "start_date": past, "end_date": past}
    r = C.post("/api/publish", json={"posts": [bad]}, headers=h).json()
    assert not r["ok"] and "already ended" in r["problems"][0]
    r = C.post("/api/publish", json={"posts": [{"kind": "deal", "title": "No dates"}]}, headers=h).json()
    assert "needs dates" in r["problems"][0]


def test_flags_go_to_review():
    h = panel()
    r = C.post("/api/talk", json={"said": "gummies that cure anxiety, 10% off on Wana"}, headers=h).json()
    assert r["posts"][0]["compliance_flags"]
    p = r["posts"][0]
    out = posts.for_bubble(posts.clean(p, today())[0], "store123", "America/Denver", "x", "k")
    assert out["needs_review"] is True and out["review_notes"]


def test_bubble_body_has_timestamps_in_store_time():
    t = today().isoformat()
    p, why = posts.clean({"kind": "event", "title": "Cookies pop-up", "start_date": t, "end_date": t,
                          "start_time": "14:00", "end_time": "18:00", "repeat_days": ["Sat", "Mon"]}, today())
    assert why is None
    b = posts.for_bubble(p, "s1", "America/Denver", "said", "k1")
    assert b["starts_at"].startswith(f"{t}T14:00:00") and b["starts_at"][-6:] in ("-07:00", "-06:00")
    assert b["ends_at"].startswith(f"{t}T18:00:00")
    assert b["repeat_days"] == "Mon,Sat" and b["store"] == "s1" and b["needs_review"] is False


def test_times_must_make_sense():
    t = today().isoformat()
    _, why = posts.clean({"kind": "event", "title": "x", "start_date": t, "end_date": t,
                          "start_time": "18:00", "end_time": "14:00"}, today())
    assert why and "ends before" in why


def test_listen_and_limits():
    h = panel()
    assert C.post("/api/listen", content=b"x" * 5000, headers={**h, "Content-Type": "audio/webm"}).json()["text"]
    assert C.post("/api/listen", content=b"x" * 10, headers={**h, "Content-Type": "text/plain"}).status_code == 415


def test_spending_cap_pauses_the_agent():
    h = panel("capped")
    store.add_spend("capped", "claude", 999)
    assert C.post("/api/talk", json={"said": "10% off"}, headers=h).status_code == 503


def test_demo_page_is_served_for_trying_the_mic():
    r = C.get("/demo")
    assert r.status_code == 200 and "Happy Dispensary (demo)" in r.text


def test_talk_asks_the_next_question_and_takes_history(monkeypatch):
    h = panel()
    seen = {}
    real = appmod.agent.reply

    async def spy(sess, said, drafts, last_say, history=None):
        seen["history"] = history
        return await real(sess, said, drafts, last_say, history)

    monkeypatch.setattr(appmod.agent, "reply", spy)
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)   # the cap test above spends a lot
    hist = [{"said": f"turn {i}", "say": "x" * 900} for i in range(12)]
    r = C.post("/api/talk", json={"said": "20 percent off on all Stiiizy pods", "history": hist}, headers=h).json()
    assert "action" in r, r
    assert r["action"] == "draft" and r["asking"] == "end_date" and r["posts"]
    assert len(seen["history"]) == 8 and all(len(t["say"]) <= 500 for t in seen["history"])


def test_categories_are_picked_from_the_list_and_sent_as_text():
    p = {"kind": "deal", "title": "$5 pre-rolls", "start_date": today().isoformat(), "end_date": today().isoformat(),
         "categories": ["In-store deal", "Pre-rolls", "Edibles", 7]}
    out, why = posts.clean(p, today())
    assert why is None and out["categories"] == ["Pre-rolls", "In-store deal"]
    body = posts.for_bubble(out, "s1", "America/Denver", "", "k")
    assert body["categories"] == "Pre-rolls,In-store deal" and "category" not in body


def test_feature_photo_goes_to_bubble_but_never_to_claude(monkeypatch):
    import base64
    h = panel("photo")
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)
    jpeg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 5000).decode()
    seen, sent = {}, []

    async def spy(sess, said, drafts, last_say, history=None):
        seen["drafts"] = drafts
        return {"action": "publish", "asking": "", "say": "Done.", "posts": drafts}

    async def fake_create(body, workflow=None):
        sent.append(body)
        return "id1"

    monkeypatch.setattr(appmod.agent, "reply", spy)
    monkeypatch.setattr(appmod.bubble, "create_post", fake_create)
    d = {"kind": "deal", "title": "$5 pre-rolls", "start_date": today().isoformat(), "end_date": today().isoformat(), "image": jpeg}
    r = C.post("/api/talk", json={"said": "yes post it", "posts": [d]}, headers=h).json()
    assert r["published"]["ok"] and "image" not in seen["drafts"][0]
    img = sent[0]["image"]
    assert img["filename"].endswith(".jpg") and img["private"] is False and base64.b64decode(img["contents"]).startswith(b"\xff\xd8")
    # not a real photo: dropped, the post still goes
    assert posts.image("data:image/png;base64," + base64.b64encode(b"hello").decode()) == ""
    assert posts.image("https://example.com/x.jpg") == ""


def brand_panel(brand_id="brand9"):
    r = C.post("/api/session", json={"account_type": "brand", "brand_id": brand_id, "brand_name": "Blue Sky Farms",
                                     "timezone": "America/Denver"}, headers=KEY)
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["url"].split("#t=")[1]}


def test_brand_session_features_products_through_their_own_workflow(monkeypatch):
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)
    assert C.post("/api/session", json={"account_type": "brand", "store_id": "x"}, headers=KEY).status_code == 400
    h = brand_panel()
    assert C.get("/api/me", headers=h).json()["mode"] == "brand"
    assert C.get("/api/me", headers=panel()).json()["mode"] == "store"
    sent = []

    async def fake_create(body, workflow=None):
        sent.append((workflow, body))
        return "p1"

    monkeypatch.setattr(appmod.bubble, "create_post", fake_create)
    r = C.post("/api/talk", json={"said": "Blue Dream 1g pod"}, headers=h).json()
    assert r["action"] == "draft" and r["asking"] == "where_to_buy" and r["posts"][0]["product_type"] == "Vapes"
    assert "end_date" not in r["posts"][0]                      # featured products don't expire
    d = dict(r["posts"][0], price="$35", product_type="Candy", where_to_buy=["All our retailers"])
    pub = C.post("/api/publish", json={"posts": [d]}, headers=h).json()
    assert pub["ok"] and pub["results"][0]["title"] == "Blue Dream 1g pod"
    wf, body = sent[0]
    assert wf == appmod.config.BUBBLE_WF_PRODUCT and body["brand"] == "brand9" and body["price"] == "$35"
    assert body["product_type"] == "" and body["where_to_buy"] == ["All our retailers"] and "store" not in body
    assert not any(k.startswith("featured_") for k in body)
    # a store's draft shape doesn't pass as a product
    assert products.clean({"title": "20% off"}, today())[1] == "it needs a product name"


def test_where_to_buy_matches_the_state_list():
    rows = [{"name": "Sample Shop", "city": "Albuquerque"}, {"name": "Sample Shop", "city": "Santa Fe"},
            {"name": "Test Store Two", "city": "Las Cruces"}]
    m = products.match_where
    assert m(["sample shop"], rows) == ["Sample Shop — Albuquerque", "Sample Shop — Santa Fe"]     # a chain: every location
    assert m(["Sample Shop in Santa Fe", "test store two"], rows) == ["Sample Shop — Santa Fe", "Test Store Two — Las Cruces"]
    assert m(["Test Store Two — Las Cruces", "Corner Shop"], rows) == ["Test Store Two — Las Cruces", "Corner Shop"]  # unknown kept as said
    assert m(["test store two", "everywhere"], rows) == ["All our retailers"]


def shopper_panel():
    r = C.post("/api/session", json={"account_type": "shopper", "timezone": "America/Denver"}, headers=KEY)
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["url"].split("#t=")[1]}


def test_shopper_asks_and_gets_matching_coupons(monkeypatch):
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)
    h = shopper_panel()
    assert C.get("/api/me", headers=h).json()["mode"] == "shopper"
    r = C.post("/api/find", json={"said": "flower deals in Albuquerque"}, headers=h).json()
    assert r["filters"]["city"] == "Albuquerque" and r["filters"]["categories"] == ["Flower"]
    assert r["deals"] and all(d["city"] == "Albuquerque" and "Flower" in d["categories"] for d in r["deals"])
    assert all("lat" not in d for d in r["deals"])           # coupons carry what the card shows, not store coordinates
    # Shoppers can only search.
    assert C.post("/api/talk", json={"said": "20% off"}, headers=h).status_code == 403
    assert C.post("/api/publish", json={"posts": []}, headers=h).status_code == 403


def test_near_me_asks_for_location_then_sorts_by_distance(monkeypatch):
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)
    h = shopper_panel()
    r = C.post("/api/find", json={"said": "pre-rolls near me"}, headers=h).json()
    assert r["filters"]["near_me"] and r["need_location"]
    abq = {"lat": 35.0844, "lng": -106.6504}
    s = C.post("/api/search", json={"filters": r["filters"], "here": abq}, headers=h).json()
    miles = [d["miles"] for d in s["deals"]]
    assert miles and miles == sorted(miles)
    # A tapped-off filter searches again without Claude, and junk filters are cleaned.
    s = C.post("/api/search", json={"filters": {"categories": ["Flower", "Nope"], "kind": "party"}}, headers=h).json()
    assert s["filters"]["categories"] == ["Flower"] and s["filters"]["kind"] == ""


def test_search_skips_expired_and_matches_the_weekend():
    from dealagent import finder
    today = dt.date(2026, 12, 16)                         # a Wednesday
    deals = [{"title": "Old", "ends_at": "2026-12-15", "categories": []},
             {"title": "Sat only", "starts_at": "2026-12-19", "ends_at": "2026-12-19", "categories": []},
             {"title": "Every Wed", "ends_at": "2027-01-30", "repeat_days": "Wed", "categories": []}]
    f = dict(finder.EMPTY)
    assert [d["title"] for d in finder.search(deals, f, today)] == ["Sat only", "Every Wed"]
    f["when"] = "this_weekend"
    assert [d["title"] for d in finder.search(deals, f, today)] == ["Sat only"]
    f["when"] = "today"
    assert [d["title"] for d in finder.search(deals, f, today)] == ["Every Wed"]


def test_no_deals_until_the_shopper_asks_for_something(monkeypatch):
    monkeypatch.setattr(appmod.config, "GLOBAL_MONTHLY_USD", 10**6)
    h = shopper_panel()
    assert C.post("/api/search", json={"filters": {}}, headers=h).json()["deals"] == []
    assert C.post("/api/find", json={"said": "hello"}, headers=h).json()["deals"] == []
