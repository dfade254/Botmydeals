"""Bot Builder: create a talking-avatar sales, course or webinar bot from one
photo and some text, share a link, see conversations and leads.

    uvicorn botbuilder.app:app --port 8000

Pages   /             landing           /create        new bot wizard
        /talk/<slug>  visitor page      /edit/<slug>#t=<token>  owner page
        /admin        all bots (needs ADMIN_PASSWORD)
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from avatar_engine.face import NoFaceFound, build_avatar
from avatar_engine.server import _load as load_avatar, _path as avatar_path, _save as save_avatar, _warnings, _avatars

from . import db
from .live import LiveConversation
from .render import RenderPool

PAGES = os.path.join(os.path.dirname(__file__), "pages")
MAX_UPLOAD = 10 * 1024 * 1024
MAX_LIVE_PER_IP = 3
CREATE_PER_HOUR_PER_IP = 10

render_pool = RenderPool()


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(render_pool.start)    # warm the render workers
    yield
    render_pool.shutdown()


app = FastAPI(title="Bot Builder", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
_live_by_ip: dict[str, int] = defaultdict(int)

_creates: dict[str, list[float]] = defaultdict(list)


def _page(name: str) -> HTMLResponse:
    with open(os.path.join(PAGES, name), encoding="utf-8") as f:
        return HTMLResponse(f.read())


def _ip(request_or_ws) -> str:
    return request_or_ws.client.host if request_or_ws.client else "?"


def _bot_or_404(slug: str) -> db.Bot:
    bot = db.get_bot(slug)
    if bot is None:
        raise HTTPException(404, "no such bot")
    return bot


def _owner(slug: str, token: str | None) -> db.Bot:
    bot = _bot_or_404(slug)
    if not db.check_owner(bot, token or ""):
        raise HTTPException(403, "bad owner token")
    return bot


def _clean_content(about: str, offer: str, faq, slides, lessons) -> dict:
    def items(v, keys):
        if isinstance(v, str):
            v = json.loads(v or "[]")
        if not isinstance(v, list):
            raise ValueError("expected a list")
        out = []
        for x in v[:60]:
            if isinstance(x, dict):
                out.append({k: str(x.get(k, ""))[:4000] for k in keys})
        return [x for x in out if any(x.values())]
    return {"about": about[:6000], "offer": offer[:2000], "faq": items(faq, ("q", "a")),
            "slides": items(slides, ("title", "body")), "lessons": items(lessons, ("title", "body"))}


def _check_url(url: str) -> str | None:
    url = (url or "").strip()
    if not url:
        return None
    if not url.startswith("https://") or len(url) > 500:
        raise HTTPException(400, "checkout link must be an https:// URL")
    return url


async def _make_avatar(image: UploadFile) -> tuple[str, list[str]]:
    data = await image.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "image too large (max 10 MB)")
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "could not read that image")
    try:
        av = await asyncio.to_thread(build_avatar, img)
    except NoFaceFound:
        raise HTTPException(422, "no face found in that photo")
    avatar_id = uuid.uuid4().hex
    _avatars[avatar_id] = av
    await asyncio.to_thread(save_avatar, avatar_id, av)
    return avatar_id, _warnings(av)


# ---- pages ---------------------------------------------------------------
@app.get("/")
async def landing():
    return _page("index.html")


@app.get("/create")
async def create_page():
    return _page("create.html")


@app.get("/talk/{slug}")
async def talk_page(slug: str):
    _bot_or_404(slug)
    return _page("talk.html")


@app.get("/edit/{slug}")
async def edit_page(slug: str):
    _bot_or_404(slug)
    return _page("edit.html")


@app.get("/admin")
async def admin_page():
    return _page("admin.html")


@app.get("/avatars/{avatar_id}.jpg")
async def avatar_image(avatar_id: str):
    try:
        load_avatar(avatar_id)
    except KeyError:
        raise HTTPException(404, "unknown avatar")
    return FileResponse(avatar_path(avatar_id, "jpg"), media_type="image/jpeg")


@app.get("/healthz")
async def healthz():
    return Response("ok")


# ---- API -----------------------------------------------------------------
@app.post("/api/bots")
async def create_bot(request: Request,
                     type: str = Form(...), name: str = Form(...), business: str = Form(...),
                     about: str = Form(""), offer: str = Form(""), faq: str = Form("[]"),
                     slides: str = Form("[]"), lessons: str = Form("[]"),
                     checkout_url: str = Form(""), voice: str = Form("en-us"), plan: str = Form("starter"),
                     consent: bool = Form(False), image: UploadFile | None = File(None)):
    ip, now = _ip(request), time.time()
    _creates[ip] = [t for t in _creates[ip] if now - t < 3600]
    if len(_creates[ip]) >= CREATE_PER_HOUR_PER_IP:
        raise HTTPException(429, "too many bots created from this address; try again later")
    if type not in db.BOT_TYPES:
        raise HTTPException(400, f"type must be one of {db.BOT_TYPES}")
    name, business = name.strip()[:60], business.strip()[:120]
    if not name or not business:
        raise HTTPException(400, "name and business are required")
    try:
        content = _clean_content(about, offer, faq, slides, lessons)
    except (ValueError, TypeError):
        raise HTTPException(400, "faq, slides and lessons must be JSON lists")
    if type == "webinar" and not content["slides"]:
        raise HTTPException(400, "a webinar needs at least one slide")
    if type == "course" and not content["lessons"]:
        raise HTTPException(400, "a course needs at least one lesson")
    avatar_id, warnings = None, []
    if image is not None and image.filename:
        if not consent:
            raise HTTPException(400, "confirm you have the right to animate the face in this photo")
        avatar_id, warnings = await _make_avatar(image)
    if avatar_id is None:
        raise HTTPException(400, "a portrait photo is required")
    bot, token = db.create_bot(type=type, name=name, business=business, content=content, avatar_id=avatar_id,
                               checkout_url=_check_url(checkout_url), voice=voice[:20],
                               plan=plan if plan in db.PLANS[type] else "starter")
    _creates[ip].append(now)
    return {"slug": bot.slug, "talk_url": f"/talk/{bot.slug}", "edit_url": f"/edit/{bot.slug}#t={token}",
            "token": token, "warnings": warnings}


@app.get("/api/bots/{slug}")
async def public_bot(slug: str):
    return _bot_or_404(slug).public()


@app.get("/api/bots/{slug}/owner")
async def owner_view(slug: str, x_owner_token: str | None = Header(None)):
    bot = _owner(slug, x_owner_token)
    return {"bot": {**bot.public(), "content": bot.content, "checkout_url": bot.checkout_url,
                    "voice": bot.voice, "plan": bot.plan},
            "usage": {"minutes_used": round(db.minutes_used(bot), 2), "minutes_allowance": bot.minutes_allowance},
            "conversations": db.conversations(bot), "leads": db.leads(bot)}


@app.put("/api/bots/{slug}")
async def edit_bot(slug: str, body: dict, x_owner_token: str | None = Header(None)):
    bot = _owner(slug, x_owner_token)
    fields = {}
    for k in ("name", "business", "voice"):
        if k in body:
            fields[k] = str(body[k]).strip()[:120] or getattr(bot, k)
    if "checkout_url" in body:
        fields["checkout_url"] = _check_url(body["checkout_url"])
    if "content" in body:
        c = body["content"]
        try:
            fields["content"] = _clean_content(str(c.get("about", "")), str(c.get("offer", "")),
                                               c.get("faq", []), c.get("slides", []), c.get("lessons", []))
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(400, "bad content")
    bot = db.update_bot(bot, **fields)
    return {"ok": True, "bot": bot.public()}


@app.post("/api/bots/{slug}/portrait")
async def replace_portrait(slug: str, image: UploadFile = File(...), consent: bool = Form(False),
                           x_owner_token: str | None = Header(None)):
    bot = _owner(slug, x_owner_token)
    if not consent:
        raise HTTPException(400, "confirm you have the right to animate the face in this photo")
    avatar_id, warnings = await _make_avatar(image)
    db.update_bot(bot, avatar_id=avatar_id)
    return {"avatar_id": avatar_id, "warnings": warnings}


def _admin(pw: str | None) -> None:
    want = os.environ.get("ADMIN_PASSWORD", "")
    if not want:
        raise HTTPException(503, "admin is disabled: set ADMIN_PASSWORD")
    if not secrets.compare_digest(want, pw or ""):
        raise HTTPException(403, "wrong password")


@app.get("/api/admin/bots")
async def admin_bots(x_admin_password: str | None = Header(None)):
    _admin(x_admin_password)
    out = []
    for b in db.list_bots():
        convs = db.conversations(b, limit=1000)
        out.append({**b.public(), "plan": b.plan, "created": b.created,
                    "minutes_used": round(db.minutes_used(b), 2), "minutes_allowance": b.minutes_allowance,
                    "conversations": len(convs), "leads": len(db.leads(b))})
    return {"bots": out}


# ---- live ----------------------------------------------------------------
@app.websocket("/live/{slug}")
async def live(ws: WebSocket, slug: str):
    bot = db.get_bot(slug)
    if bot is None or not bot.avatar_id:
        await ws.close(code=4404)
        return
    ip = _ip(ws)
    if _live_by_ip[ip] >= MAX_LIVE_PER_IP:
        await ws.close(code=4429)
        return
    await ws.accept()
    if db.minutes_used(bot) >= bot.minutes_allowance:
        await ws.send_text(json.dumps({"type": "limit", "text": "This bot is out of minutes for this month."}))
        await ws.close()
        return
    _live_by_ip[ip] += 1
    try:
        avatar = load_avatar(bot.avatar_id)
        await LiveConversation(ws, bot, avatar, renderer=render_pool.renderer(avatar)).run()
    finally:
        _live_by_ip[ip] -= 1
