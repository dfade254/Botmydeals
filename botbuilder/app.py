"""Bot Builder server: the low-cost design.

    uvicorn botbuilder.app:app --port 8000

The visitor page is web_demo's page with the bot built in. It plays the script and the
recordings by itself; the server is only asked for what costs money, and caps it:
  POST /api/bots/{slug}/ask   a question the script can't answer  → Claude Opus 5.5 (streamed)
  POST /api/bots/{slug}/tts   voice for one of Claude's answers    → Cartesia, cached
  POST /api/bots/{slug}/stt   a push-to-talk clip, only where the browser can't transcribe → Deepgram
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import pathlib
import re
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse

from . import brain, config, content, limits, portrait, store, voice

app = FastAPI(title="Bot Builder", docs_url=None, redoc_url=None)
_SLUG = re.compile(r"^[a-z0-9]{4,16}$")
_EVENTS = {"start", "slide", "offer", "click", "lead", "complete", "question", "scripted", "ai"}
_recent: dict[str, deque] = defaultdict(lambda: deque(maxlen=300))   # Claude's answers, for /tts
RECENT_SECS = 900


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r


# ---------- helpers ----------
def _bot(slug: str):
    b = store.get_bot(slug) if _SLUG.match(slug) else None
    if not b:
        raise HTTPException(404, "No such bot.")
    return b


def _owner(request: Request, b) -> None:
    limits.check(request, "owner")
    auth = request.headers.get("authorization", "")
    if not store.is_owner(b, auth[7:] if auth.startswith("Bearer ") else None):
        raise HTTPException(403, "Only the bot's owner can do that.")


async def _json(request: Request, max_bytes: int = 200_000):
    body = await request.body()
    if len(body) > max_bytes:
        raise HTTPException(413, "Too large.")
    try:
        return json.loads(body or b"{}")
    except ValueError:
        raise HTTPException(400, "Expected JSON.")


def _content(b) -> dict:
    c = store.bot_content(b)
    if not c:
        raise HTTPException(409, "This bot has no content yet. Its owner opens it once to save it.")
    return c


def _paid(slug: str) -> None:
    if not store.within_budget(slug):
        raise HTTPException(503, "Monthly limit reached.")


def _esc(s: str) -> str:
    return s.replace("<", "\\u003c")


# ---------- pages ----------
@app.get("/", response_class=HTMLResponse)
def home():
    return HOME.replace("{{KEY}}", "" if not config.CREATE_KEY else '<label>Creation key <input id="key" type="password" autocomplete="off"></label>')


def _avatar_file(slug: str, choice) -> pathlib.Path:
    """The face a bot's page shows: its owner's own photo, a host from the library, or the default."""
    own = portrait.path(slug)
    if choice == "own" and own.exists():
        return own
    if isinstance(choice, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", choice):
        lib = config.AVATAR_LIBRARY / f"{choice}.json"
        if lib.exists():
            return lib
    return own if own.exists() and not choice else config.DEFAULT_AVATAR


@app.get("/api/avatars")
def avatars():
    """The host library for the picker: id, name and a small thumbnail each."""
    idx = config.AVATAR_LIBRARY / "index.json"
    return json.loads(idx.read_text()) if idx.exists() else []


@app.get("/avatars/{host}.json")
def avatar_json(host: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", host) or not (config.AVATAR_LIBRARY / f"{host}.json").exists():
        raise HTTPException(404)
    return FileResponse(config.AVATAR_LIBRARY / f"{host}.json", media_type="application/json",
                        headers={"Cache-Control": "public, max-age=3600"})


@app.get("/b/{slug}", response_class=HTMLResponse)
def page(slug: str):
    b = _bot(slug)
    content = store.bot_content(b)
    avatar = _avatar_file(slug, (content or {}).get("avatar")).read_text()
    srv = {"slug": slug, "type": b["type"], "bot": content,
           "features": {"ai": config.have_claude(), "tts": config.have_tts(), "stt": config.have_stt(), "record": config.have_tts()}}
    html = (config.PAGE_TEMPLATE.read_text()
            .replace("/*AVATAR*/", _esc(avatar))
            .replace("/*NARRATION*/", _esc(json.dumps(voice.manifest(slug))))
            .replace("/*SERVER*/", _esc(json.dumps(srv))))
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/narration/{slug}/{name}")
def narration(slug: str, name: str):
    if not _SLUG.match(slug) or not re.match(r"^[0-9a-f]{20}\.(mp3|wav)$", name):
        raise HTTPException(404)
    f = voice.narration_dir(slug) / name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "public, max-age=31536000, immutable"})   # name = hash of text


@app.get("/healthz")
def healthz():
    return {"ok": True, "ai": config.have_claude(), "tts": config.have_tts(), "stt": config.have_stt(),
            "spent_this_month_usd": round(store.spent(), 4), "cap_usd": config.GLOBAL_MONTHLY_USD}


# ---------- owner ----------
@app.post("/api/bots")
async def create(request: Request):
    limits.check(request, "create")
    body = await _json(request, 2000)
    if config.CREATE_KEY and str(body.get("key", "")) != config.CREATE_KEY:
        raise HTTPException(403, "Wrong creation key.")
    t = body.get("type") if body.get("type") in content.TYPES else "webinar"
    slug, token = store.create_bot(t)
    return {"slug": slug, "owner_token": token, "visitor_url": f"/b/{slug}", "owner_url": f"/b/{slug}#owner={token}"}


@app.put("/api/bots/{slug}")
async def save(slug: str, request: Request):
    b = _bot(slug)
    _owner(request, b)
    body = await _json(request)
    t = body.get("type")
    if t not in content.TYPES:
        raise HTTPException(400, "type must be webinar, course or sales")
    try:
        c = content.clean(body.get("bot") or {})
    except ValueError as e:
        raise HTTPException(400, str(e))
    store.save_bot(slug, t, c, content.clean_lines(body.get("lines")))
    return {"ok": True}


@app.post("/api/bots/{slug}/record")
async def record(slug: str, request: Request):
    b = _bot(slug)
    _owner(request, b)
    if not config.have_tts():
        raise HTTPException(503, "Recording needs CARTESIA_API_KEY and CARTESIA_VOICE_ID on the server.")
    lines = content.clean_lines((await _json(request)).get("lines"))
    _paid(slug)
    try:
        m = await voice.record_lines(slug, lines)
    except Exception as e:
        raise HTTPException(502, f"The voice service failed: {type(e).__name__}. Try again; finished lines are kept.")
    return m


@app.post("/api/bots/{slug}/portrait")
async def upload_portrait(slug: str, request: Request):
    b = _bot(slug)
    _owner(request, b)
    if request.headers.get("x-portrait-consent") != "yes":
        raise HTTPException(400, "Confirm you have the right to use this person's likeness.")
    data = await request.body()
    if not data or len(data) > 8_000_000:
        raise HTTPException(413, "Use a JPG or PNG under 8 MB.")
    try:
        await asyncio.to_thread(portrait.build, data, slug)
    except ValueError as e:
        raise HTTPException(400, str(e))
    c = store.bot_content(b)                           # the new photo becomes the host
    if c is not None:
        store.save_bot(slug, b["type"], {**c, "avatar": "own"}, store.bot_lines(b))
    return {"ok": True}


@app.get("/api/bots/{slug}/stats")
def bot_stats(slug: str, request: Request, type: str = "webinar"):
    b = _bot(slug)
    _owner(request, b)
    return store.stats(slug, type if type in content.TYPES else b["type"])


@app.get("/api/bots/{slug}/spend")
def bot_spend(slug: str, request: Request):
    b = _bot(slug)
    _owner(request, b)
    return {"month": store.month(), "items": store.spend_report(slug), "total_usd": round(store.spent(slug), 4), "cap_usd": config.BOT_MONTHLY_USD}


@app.get("/api/bots/{slug}/leads.csv")
def leads_csv(slug: str, request: Request):
    b = _bot(slug)
    _owner(request, b)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["email", "note", "time (UTC)"])
    for r in store.leads(slug):
        # A cell starting with = + - @ would run as a formula in a spreadsheet.
        safe = lambda s: "'" + s if s[:1] in ("=", "+", "-", "@") else s
        w.writerow([safe(r["email"]), safe(r["note"] or ""), time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["ts"]))])
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="leads-{slug}.csv"'})


# ---------- visitors ----------
@app.post("/api/bots/{slug}/event")
async def event(slug: str, request: Request):
    _bot(slug)
    limits.check(request, "event")
    e = await _json(request, 2000)
    if e.get("ev") in _EVENTS and e.get("type") in content.TYPES:
        store.add_event(slug, e["type"], e["ev"], e.get("v"))
    return Response(status_code=204)


@app.post("/api/bots/{slug}/lead")
async def lead(slug: str, request: Request):
    _bot(slug)
    limits.check(request, "lead")
    e = await _json(request, 2000)
    email = str(e.get("email", "")).strip()[:200]
    if not re.match(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$", email):
        raise HTTPException(400, "Invalid email.")
    store.add_lead(slug, email, str(e.get("note", ""))[:300])
    return {"ok": True}


@app.post("/api/bots/{slug}/ask")
async def ask(slug: str, request: Request):
    b = _bot(slug)
    limits.check(request, "ask")
    if not config.have_claude():
        raise HTTPException(503, "AI answers are off on this server.")
    _paid(slug)
    c = _content(b)
    try:
        msgs = brain.clean_messages((await _json(request, 20_000)).get("messages"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    said = {"t": time.time(), "text": ""}
    _recent[slug].append(said)                      # so /tts will voice these words (and only these)

    async def stream():
        try:
            async for ev in brain.answer(slug, c, b["type"], msgs):
                if ev["type"] == "text":
                    said["text"] += ev["text"]
                    said["t"] = time.time()
                yield f"data: {json.dumps(ev)}\n\n"
        except Exception as e:                      # rate limits, overload, network
            code = "rate_limited" if "RateLimit" in type(e).__name__ or "Overloaded" in type(e).__name__ else "failed"
            yield f"data: {json.dumps({'type': 'error', 'code': code})}\n\n"
        yield 'data: {"type":"done"}\n\n'
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _may_voice(slug: str, b, text: str) -> bool:
    """Live voice only for this bot's scripted lines and Claude's recent answers here:
    the endpoint can't be used to voice arbitrary text."""
    t = voice.norm(text)
    lines = set(store.bot_lines(b))
    if t in lines or all(x in lines for x in re.split(r"(?<=[.!?])\s+", t) if x):
        return True
    now = time.time()
    return any(now - x["t"] < RECENT_SECS and t in voice.norm(x["text"]) for x in _recent[slug])


@app.post("/api/bots/{slug}/tts")
async def tts(slug: str, request: Request):
    b = _bot(slug)
    limits.check(request, "tts")
    if not config.have_tts():
        raise HTTPException(503, "Live voice is off on this server.")
    text = str((await _json(request, 4000)).get("text", ""))[:600]
    if not text.strip() or not _may_voice(slug, b, text):
        raise HTTPException(403, "Not a line this bot says.")
    _paid(slug)
    try:
        audio, ext = await voice.live(slug, text)
    except Exception:
        raise HTTPException(502, "The voice service failed.")
    return Response(audio, media_type="audio/mpeg" if ext == "mp3" else "audio/wav", headers={"Cache-Control": "no-store"})


@app.post("/api/bots/{slug}/stt")
async def stt(slug: str, request: Request):
    _bot(slug)
    limits.check(request, "stt")
    if not config.have_stt():
        raise HTTPException(503, "Server speech recognition is off.")
    _paid(slug)
    audio = await request.body()
    if not audio or len(audio) > 1_500_000:
        raise HTTPException(413, "Clip too long.")
    mime = request.headers.get("content-type", "audio/webm").split(";")[0]
    if not mime.startswith("audio/"):
        raise HTTPException(400, "Expected audio.")
    try:
        return {"text": (await voice.transcribe(slug, audio, mime))[:500]}
    except Exception:
        raise HTTPException(502, "Speech recognition failed.")


HOME = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bot Builder</title><style>body{font:16px/1.5 system-ui,sans-serif;background:#0b0f14;color:#e8edf3;display:grid;place-items:center;min-height:100vh;margin:0}
main{max-width:460px;padding:32px}h1{font-size:28px;margin:0 0 8px}p{color:#98a4b4}label{display:block;margin:14px 0}select,input{display:block;width:100%;margin-top:6px;padding:10px;border-radius:10px;border:1px solid #263142;background:#121821;color:inherit;font:inherit}
button{margin-top:16px;padding:12px 18px;border:0;border-radius:10px;background:#7c8cff;color:#0b0f1f;font-weight:600;font:inherit;cursor:pointer}#out{margin-top:18px;word-break:break-all}a{color:#a9b4ff}</style></head>
<body><main><h1>Make an AI host</h1><p>Pick a format. You'll get your own page to edit, with the sample content to start from.</p>
<label>Format <select id="type"><option value="webinar">Webinar</option><option value="course">Course</option><option value="sales">Sales page</option></select></label>{{KEY}}
<button id="go">Create</button><div id="out" role="status"></div></main>
<script>
document.getElementById("go").onclick = async () => {
  const key = document.getElementById("key"), out = document.getElementById("out");
  const r = await fetch("/api/bots", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ type: document.getElementById("type").value, key: key ? key.value : "" }) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { out.textContent = j.detail || "Could not create."; return; }
  out.textContent = "Created. Bookmark your owner link (it's the only way to edit): " + location.origin + j.owner_url;
  setTimeout(() => { location.href = j.owner_url; }, 2500);
};
</script></body></html>"""
