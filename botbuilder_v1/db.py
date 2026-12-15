"""SQLite storage: bots, conversations, transcript lines, leads, usage.

One file, no server. Swap for Postgres when you outgrow one machine; every
query lives here so that is a one-file change.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass, field

DB_PATH = os.environ.get("BOTBUILDER_DB", os.path.join(os.path.dirname(__file__), "..", "data", "botbuilder.db"))

BOT_TYPES = ("sales", "course", "webinar")
# Monthly minutes included per plan (mirrors the current pricing page).
PLANS = {
    "sales":   {"starter": 50,  "growth": 125,  "pro": 300},
    "course":  {"starter": 50,  "growth": 125,  "pro": 300},
    "webinar": {"starter": 500, "growth": 1200, "pro": 3000},
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS bots (
  id INTEGER PRIMARY KEY,
  slug TEXT UNIQUE NOT NULL,
  type TEXT NOT NULL,
  name TEXT NOT NULL,
  business TEXT NOT NULL,
  content TEXT NOT NULL,            -- JSON: about, faq[], slides[], lessons[], offer
  avatar_id TEXT,
  checkout_url TEXT,
  voice TEXT NOT NULL DEFAULT 'en-us',
  plan TEXT NOT NULL DEFAULT 'starter',
  owner_token_hash TEXT NOT NULL,
  created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY,
  bot_id INTEGER NOT NULL REFERENCES bots(id),
  started REAL NOT NULL,
  ended REAL,
  seconds REAL NOT NULL DEFAULT 0   -- bot speaking + listening time billed
);
CREATE TABLE IF NOT EXISTS lines (
  id INTEGER PRIMARY KEY,
  conversation_id INTEGER NOT NULL REFERENCES conversations(id),
  role TEXT NOT NULL,               -- user | bot | tool
  text TEXT NOT NULL,
  ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY,
  bot_id INTEGER NOT NULL REFERENCES bots(id),
  conversation_id INTEGER,
  email TEXT NOT NULL,
  note TEXT,
  ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS progress (
  bot_id INTEGER NOT NULL,
  conversation_id INTEGER NOT NULL,
  lesson INTEGER NOT NULL,
  ts REAL NOT NULL,
  PRIMARY KEY (conversation_id, lesson)
);
"""

_local = threading.local()


def conn() -> sqlite3.Connection:
    c = getattr(_local, "c", None)
    if c is None or getattr(_local, "path", None) != DB_PATH:
        os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
        c = sqlite3.connect(DB_PATH, isolation_level=None, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(_SCHEMA)
        _local.c, _local.path = c, DB_PATH
    return c


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "bot"
    base, n = s, 2
    while conn().execute("SELECT 1 FROM bots WHERE slug=?", (s,)).fetchone():
        s, n = f"{base}-{n}", n + 1
    return s


@dataclass
class Bot:
    id: int
    slug: str
    type: str
    name: str
    business: str
    content: dict
    avatar_id: str | None
    checkout_url: str | None
    voice: str
    plan: str
    created: float = 0.0
    owner_token_hash: str = field(default="", repr=False)

    @property
    def minutes_allowance(self) -> int:
        return PLANS[self.type].get(self.plan, 50)

    def public(self) -> dict:
        c = self.content
        return {"slug": self.slug, "type": self.type, "name": self.name, "business": self.business,
                "avatar_id": self.avatar_id, "has_checkout": bool(self.checkout_url),
                "slides": [{"title": s.get("title", "")} for s in c.get("slides", [])],
                "lessons": [{"title": s.get("title", "")} for s in c.get("lessons", [])]}


def _bot(row) -> Bot | None:
    if row is None:
        return None
    d = dict(row)
    d["content"] = json.loads(d["content"])
    return Bot(**d)


def create_bot(*, type: str, name: str, business: str, content: dict, avatar_id: str | None,
               checkout_url: str | None, voice: str = "en-us", plan: str = "starter") -> tuple[Bot, str]:
    """Returns the bot and its owner edit token (shown once; only its hash is stored)."""
    if type not in BOT_TYPES:
        raise ValueError(f"type must be one of {BOT_TYPES}")
    token = secrets.token_urlsafe(24)
    slug = slugify(name)
    conn().execute(
        "INSERT INTO bots (slug,type,name,business,content,avatar_id,checkout_url,voice,plan,owner_token_hash,created)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (slug, type, name, business, json.dumps(content), avatar_id, checkout_url, voice, plan, _hash(token), time.time()))
    return get_bot(slug), token


def get_bot(slug: str) -> Bot | None:
    return _bot(conn().execute("SELECT * FROM bots WHERE slug=?", (slug,)).fetchone())


def get_bot_by_id(bot_id: int) -> Bot | None:
    return _bot(conn().execute("SELECT * FROM bots WHERE id=?", (bot_id,)).fetchone())


def check_owner(bot: Bot, token: str) -> bool:
    return bool(token) and secrets.compare_digest(bot.owner_token_hash, _hash(token))


def update_bot(bot: Bot, **fields) -> Bot:
    allowed = {"name", "business", "content", "avatar_id", "checkout_url", "voice", "plan"}
    sets, vals = [], []
    for k, v in fields.items():
        if k not in allowed:
            raise ValueError(k)
        sets.append(f"{k}=?")
        vals.append(json.dumps(v) if k == "content" else v)
    if sets:
        conn().execute(f"UPDATE bots SET {','.join(sets)} WHERE id=?", (*vals, bot.id))
    return get_bot_by_id(bot.id)


def list_bots() -> list[Bot]:
    return [_bot(r) for r in conn().execute("SELECT * FROM bots ORDER BY created DESC")]


def start_conversation(bot: Bot) -> int:
    return conn().execute("INSERT INTO conversations (bot_id, started) VALUES (?,?)",
                          (bot.id, time.time())).lastrowid


def end_conversation(conv_id: int, seconds: float) -> None:
    conn().execute("UPDATE conversations SET ended=?, seconds=? WHERE id=?", (time.time(), seconds, conv_id))


def add_line(conv_id: int, role: str, text: str) -> None:
    conn().execute("INSERT INTO lines (conversation_id, role, text, ts) VALUES (?,?,?,?)",
                   (conv_id, role, text, time.time()))


def add_lead(bot: Bot, conv_id: int | None, email: str, note: str = "") -> None:
    conn().execute("INSERT INTO leads (bot_id, conversation_id, email, note, ts) VALUES (?,?,?,?,?)",
                   (bot.id, conv_id, email, note, time.time()))


def mark_lesson(bot: Bot, conv_id: int, lesson: int) -> None:
    conn().execute("INSERT OR IGNORE INTO progress VALUES (?,?,?,?)", (bot.id, conv_id, lesson, time.time()))


def minutes_used(bot: Bot, since: float | None = None) -> float:
    """Minutes used this calendar month (or since `since`)."""
    if since is None:
        t = time.gmtime()
        since = time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, 0)) - time.timezone
    r = conn().execute("SELECT COALESCE(SUM(seconds),0) FROM conversations WHERE bot_id=? AND started>=?",
                       (bot.id, since)).fetchone()
    return r[0] / 60.0


def conversations(bot: Bot, limit: int = 50) -> list[dict]:
    rows = conn().execute("SELECT * FROM conversations WHERE bot_id=? ORDER BY started DESC LIMIT ?",
                          (bot.id, limit)).fetchall()
    out = []
    for r in rows:
        lines = conn().execute("SELECT role, text, ts FROM lines WHERE conversation_id=? ORDER BY id",
                               (r["id"],)).fetchall()
        out.append({**dict(r), "lines": [dict(x) for x in lines]})
    return out


def leads(bot: Bot) -> list[dict]:
    return [dict(r) for r in conn().execute("SELECT * FROM leads WHERE bot_id=? ORDER BY ts DESC", (bot.id,))]
