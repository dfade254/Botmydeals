"""DispoHype deal agent: dispensary staff talk, the agent drafts their deal or event, reads it back,
and posts it to the Bubble site when they say yes.

    uvicorn dealagent.app:app --port 8100

  POST /api/session   Bubble (server side, with DEALAGENT_API_KEY) -> a panel link for one store
  GET  /panel         the mic panel Bubble shows in an iframe
  GET  /demo          a try-it demo with a pretend server (posts nothing)
  POST /api/talk      what the staff member said -> drafts, a spoken reply, and posting on "yes"
  POST /api/publish   the Post button: send the drafts on screen to Bubble
  POST /api/listen    a recorded clip -> text (Deepgram), for phones without free speech recognition
"""
from __future__ import annotations

import datetime as dt
import hmac
import json
import pathlib
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

import secrets

from . import agent, bubble, config, finder, listen, posts, products, session, store

app = FastAPI(title="DispoHype deal agent", docs_url=None, redoc_url=None)
PANEL = pathlib.Path(__file__).with_name("panel.html")
DEMO = pathlib.Path(__file__).parent / "demo" / "dispohype-voice-posting-demo.html"
RULES = {"session": [(60, 60)], "shopper_session": [(600, 60)], "find": [(15, 60), (150, 86400)],
         "search": [(60, 60)], "talk": [(20, 60), (300, 86400)], "listen": [(20, 60), (300, 86400)],
         "publish": [(20, 60), (200, 86400)]}
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def limit(name: str, who: str) -> None:
    now = time.time()
    q = _hits[(name, who)]
    longest = max(s for _, s in RULES[name])
    while q and now - q[0] > longest:
        q.popleft()
    for n, secs in RULES[name]:
        if sum(1 for t in q if now - t <= secs) >= n:
            raise HTTPException(429, "Too many requests. Give it a moment.")
    q.append(now)


def reset_limits() -> None:
    _hits.clear()


def _ip(request: Request) -> str:
    if config.TRUST_PROXY and request.headers.get("x-forwarded-for"):
        return request.headers["x-forwarded-for"].split(",")[0].strip()
    return request.client.host if request.client else "?"


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r


async def _json(request: Request, max_bytes: int = 60_000) -> dict:
    body = await request.body()
    if len(body) > max_bytes:
        raise HTTPException(413, "Too large.")
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        raise HTTPException(400, "Expected JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Expected a JSON object.")
    return data


def _session(request: Request) -> dict:
    auth = request.headers.get("authorization", "")
    s = session.read(auth[7:] if auth.startswith("Bearer ") else None)
    if not s:
        raise HTTPException(401, "This panel has expired. Reload the page.")
    return s


def _paid(s: dict) -> None:
    if not store.within_budget(s["s"]):
        raise HTTPException(503, "Deal search is resting for now. Browse the deals below."
                            if s.get("k") == "shopper" else "The posting assistant is paused for this month. Contact DispoHype.")


def _who(s: dict, request: Request) -> str:
    """Who a rate limit counts: the store or brand, or for shoppers (who share one account) their own visit."""
    return f"shopper:{_ip(request)}" if s.get("k") == "shopper" else s["s"]


def _today(s: dict) -> dt.date:
    return dt.datetime.now(posts.tz(s["z"])).date()


def _kind(s: dict):
    """What this session posts: deals and events for a store, featured products for a brand."""
    return products if s.get("k") == "brand" else posts


def _drafts(raw, kind=posts) -> list[dict]:
    out = [p for p in (kind.shape(x) for x in (raw if isinstance(raw, list) else [])[:kind.MAX_POSTS]) if p]
    if kind is products:                    # "Ultra Health" -> each Ultra Health on the state's list
        for p in out:
            p["where_to_buy"] = products.match_where(p["where_to_buy"])
    return out


def _images(raw) -> list[str]:
    """Each draft's feature photo ("" if none). Photos never go to Claude; they're put back afterwards."""
    return [posts.image(x.get("image")) if isinstance(x, dict) else "" for x in (raw if isinstance(raw, list) else [])[:posts.MAX_POSTS]]


def _with_images(drafts: list[dict], images: list[str]) -> list[dict]:
    for p, img in zip(drafts, images):
        if img:
            p["image"] = img
    return drafts


PHOTO_BODY = 12_000_000     # room for a photo on each of the drafts


def _history(raw) -> list[dict]:
    """The last few turns the panel sends back, so the agent knows what it already asked."""
    out = []
    for h in (raw if isinstance(raw, list) else [])[-8:]:
        if isinstance(h, dict):
            out.append({"said": str(h.get("said") or "")[:500], "say": str(h.get("say") or "")[:500]})
    return out


async def _publish(s: dict, drafts: list[dict], transcript: str) -> dict:
    """Check every draft first; send none unless all pass. Each post goes to Bubble once."""
    if not config.have_bubble():
        raise HTTPException(503, "Posting isn't connected to the site yet.")
    if not drafts:
        raise HTTPException(400, "There's nothing to post.")
    today, ok, problems = _today(s), [], []
    for d in drafts:
        p, why = _kind(s).clean(d, today)
        (problems.append(why) if why else ok.append(p))
    if problems:
        return {"ok": False, "problems": problems}
    results = []
    for p in ok:
        k = posts.key(s["s"], p)
        done = store.published(k)
        if done is None:
            try:
                done = await bubble.create_post(_kind(s).for_bubble(p, s["s"], s["z"], transcript, k),
                                                config.BUBBLE_WF_PRODUCT if s.get("k") == "brand" else None)
            except bubble.BubbleError as e:
                print(f"[dealagent] bubble error for store {s['s']}: {e}")
                results.append({"title": p["title"], "posted": False})
                continue
            store.mark_published(k, s["s"], done)
        results.append({"title": p["title"], "posted": True, "id": done, "review": bool(p["compliance_flags"])})
    return {"ok": all(r["posted"] for r in results), "results": results}


# ---------- Bubble -> agent ----------
@app.post("/api/session")
async def new_session(request: Request):
    auth = request.headers.get("authorization", "")
    if not config.API_KEY or not config.SESSION_SECRET:
        raise HTTPException(503, "Set DEALAGENT_API_KEY and DEALAGENT_SESSION_SECRET on the server.")
    if not hmac.compare_digest(auth, f"Bearer {config.API_KEY}"):
        limit("session", _ip(request))                 # wrong keys count against the stricter limit
        raise HTTPException(401, "Wrong API key.")
    b = await _json(request, 4000)
    limit("shopper_session" if b.get("account_type") == "shopper" else "session", _ip(request))
    if b.get("account_type") == "shopper":              # anyone on the site: finds deals, posts nothing
        zone = str(b.get("timezone") or config.DEFAULT_TZ).strip()
        zone = zone if posts.tz(zone).key == zone else config.DEFAULT_TZ
        token, exp = session.mint("shoppers", "DispoHype", zone, secrets.token_hex(6), "shopper")
        base = str(request.base_url).rstrip("/")
        if config.TRUST_PROXY and request.headers.get("x-forwarded-proto") == "https":
            base = base.replace("http://", "https://", 1)
        return {"url": f"{base}/panel#t={token}", "expires_at": exp}
    brand = b.get("account_type") == "brand"            # brands post featured products, stores post deals
    store_id = str(b.get("brand_id" if brand else "store_id") or "").strip()
    if not store_id or len(store_id) > 100:
        raise HTTPException(400, "brand_id is required." if brand else "store_id is required.")
    name = str(b.get("brand_name" if brand else "store_name") or ("your brand" if brand else "your store")).strip()[:80]
    zone = str(b.get("timezone") or config.DEFAULT_TZ).strip()
    zone = zone if posts.tz(zone).key == zone else config.DEFAULT_TZ
    token, exp = session.mint(store_id, name, zone, str(b.get("user_id") or "")[:100], "brand" if brand else "store")
    base = str(request.base_url).rstrip("/")
    if config.TRUST_PROXY and request.headers.get("x-forwarded-proto") == "https":
        base = base.replace("http://", "https://", 1)
    return {"url": f"{base}/panel#t={token}", "expires_at": exp}


# ---------- the panel ----------
@app.get("/panel", response_class=HTMLResponse)
def panel():
    return HTMLResponse(PANEL.read_text(), headers={
        "Content-Security-Policy": f"frame-ancestors {config.EMBED_ORIGINS}",
        "Permissions-Policy": "microphone=(self)",
        "Cache-Control": "no-cache"})


@app.get("/demo", response_class=HTMLResponse)
def demo():
    """The standalone demo (pretend server, posts nothing), at a real address so the mic works."""
    return HTMLResponse(DEMO.read_text(), headers={"Cache-Control": "no-cache", "Permissions-Policy": "microphone=(self)"})


@app.get("/api/me")
def me(request: Request):
    s = _session(request)
    return {"store": s["n"], "mode": s.get("k") if s.get("k") in ("brand", "shopper") else "store", "server_listening": config.have_stt(), "connected": config.have_bubble()}


# ---------- shoppers ----------
def _here(raw) -> tuple[float, float] | None:
    try:
        lat, lng = float(raw["lat"]), float(raw["lng"])
    except (TypeError, KeyError, ValueError):
        return None
    return (lat, lng) if -90 <= lat <= 90 and -180 <= lng <= 180 else None


async def _coupons(s: dict, f: dict, here) -> list[dict]:
    if f == finder.EMPTY:            # nothing asked for yet: show nothing, not every deal
        return []
    try:
        deals = await bubble.live_deals()
    except bubble.BubbleError as e:
        print(f"[dealagent] bubble read error: {e}")
        raise HTTPException(502, "Couldn't load deals right now. Try again in a moment.")
    keep = ("id", "kind", "title", "discount", "description", "fine_print", "brand", "categories", "store_name", "city",
            "starts_at", "ends_at", "repeat_days", "image", "url", "miles")
    return [{k: d[k] for k in keep if k in d} for d in finder.search(deals, f, _today(s), here)]


def _shopper(request: Request) -> dict:
    s = _session(request)
    if s.get("k") != "shopper":
        raise HTTPException(403, "This panel is for posting.")
    return s


@app.post("/api/find")
async def find(request: Request):
    """A shopper's question -> filters (Claude) -> matching deals."""
    s = _shopper(request)
    limit("find", _who(s, request))
    _paid(s)
    b = await _json(request, 20_000)
    said = str(b.get("said") or "").strip()[:500]
    if not said:
        raise HTTPException(400, "Ask for a deal first.")
    try:
        r = await agent.find(s, said, finder.clean_filters(b.get("filters")), _history(b.get("history")))
    except Exception as e:
        print(f"[dealagent] claude error for shopper: {type(e).__name__}: {e}")
        raise HTTPException(502, "The assistant didn't answer. Try again in a moment.")
    f, here = finder.clean_filters(r.get("filters")), _here(b.get("here"))
    return {"say": str(r.get("say") or "")[:300], "asking": r.get("asking") if r.get("asking") in finder.ASKING else "",
            "filters": f, "need_location": f["near_me"] and not here and not f["city"], "deals": await _coupons(s, f, here)}


@app.post("/api/search")
async def search(request: Request):
    """Filters changed on screen (a chip tapped, location found): search again, no Claude."""
    s = _shopper(request)
    limit("search", _who(s, request))
    b = await _json(request, 20_000)
    f = finder.clean_filters(b.get("filters"))
    return {"filters": f, "deals": await _coupons(s, f, _here(b.get("here")))}


@app.get("/api/dispensaries")
def dispensaries(request: Request):
    """The licensed New Mexico dispensaries a brand can pick for "where to buy"."""
    _session(request)
    return {"dispensaries": [{"label": products.label(r), "name": r["name"], "city": r.get("city", ""),
                              "address": r.get("address", "")} for r in products.dispensaries()]}


@app.post("/api/talk")
async def talk(request: Request):
    s = _session(request)
    if s.get("k") == "shopper":
        raise HTTPException(403, "Shoppers can't post.")
    limit("talk", s["s"])
    _paid(s)
    b = await _json(request, PHOTO_BODY)
    said = str(b.get("said") or "").strip()[:1500]
    if not said:
        raise HTTPException(400, "Say or type the deal first.")
    drafts = _drafts(b.get("posts"), _kind(s))
    try:
        r = await agent.reply(s, said, drafts, str(b.get("last_say") or "")[:500], _history(b.get("history")))
    except Exception as e:                      # the panel stays usable; the error is logged here
        print(f"[dealagent] claude error for store {s['s']}: {type(e).__name__}: {e}")
        raise HTTPException(502, "The assistant didn't answer. Try again in a moment.")
    action = r.get("action") if r.get("action") in ("draft", "publish", "cancel") else "draft"
    new = _with_images(_drafts(r.get("posts"), _kind(s)), _images(b.get("posts"))) if action != "cancel" else []
    asking = r.get("asking") if action == "draft" and r.get("asking") in _kind(s).ASKING else ""
    out = {"action": action, "asking": asking, "say": str(r.get("say") or "")[:600], "posts": new}
    if action == "publish":
        out["published"] = await _publish(s, new, str(b.get("transcript") or said))
    return out


@app.post("/api/publish")
async def publish(request: Request):
    s = _session(request)
    if s.get("k") == "shopper":
        raise HTTPException(403, "Shoppers can't post.")
    limit("publish", s["s"])
    b = await _json(request, PHOTO_BODY)
    return await _publish(s, _with_images(_drafts(b.get("posts"), _kind(s)), _images(b.get("posts"))), str(b.get("transcript") or ""))


@app.post("/api/listen")
async def heard(request: Request):
    s = _session(request)
    limit("listen", _who(s, request))
    _paid(s)
    if not config.have_stt():
        raise HTTPException(503, "Server listening is off. Type instead.")
    audio = await request.body()
    if not audio or len(audio) > 3_000_000:
        raise HTTPException(413, "Keep it under a minute.")
    mime = request.headers.get("content-type", "audio/webm").split(";")[0]
    if not mime.startswith("audio/"):
        raise HTTPException(415, "Expected audio.")
    try:
        return {"text": await listen.transcribe(s["s"], audio, mime)}
    except Exception as e:
        print(f"[dealagent] deepgram error for store {s['s']}: {type(e).__name__}: {e}")
        raise HTTPException(502, "Couldn't hear that. Try again or type it.")


@app.get("/healthz")
def health():
    return JSONResponse({"ok": True, "bubble": config.have_bubble(), "listening": config.have_stt(),
                         "month_usd": round(store.month_spend(), 2)})
