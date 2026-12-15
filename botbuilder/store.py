"""SQLite storage: bots, leads, analytics events, monthly spend."""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
import time

from . import config

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS bots (
  slug TEXT PRIMARY KEY, owner_hash TEXT NOT NULL, type TEXT NOT NULL, content TEXT,
  lines TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY, slug TEXT NOT NULL, email TEXT NOT NULL, note TEXT, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, slug TEXT NOT NULL, type TEXT NOT NULL, ev TEXT NOT NULL, v TEXT, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS events_bot ON events(slug, type, ev);
CREATE TABLE IF NOT EXISTS spend (
  slug TEXT NOT NULL, month TEXT NOT NULL, kind TEXT NOT NULL, usd REAL NOT NULL DEFAULT 0, units REAL NOT NULL DEFAULT 0,
  PRIMARY KEY (slug, month, kind));
"""


def db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        config.DATA.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(config.DATA / "botbuilder.db", check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript(SCHEMA)
    return _conn


def reset_for_tests() -> None:
    global _conn
    _conn = None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---------- bots ----------
def create_bot(type_: str) -> tuple[str, str]:
    slug, token = secrets.token_urlsafe(6).replace("_", "x").replace("-", "y").lower(), secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        db().execute("INSERT INTO bots(slug, owner_hash, type, content, created, updated) VALUES (?,?,?,?,?,?)",
                     (slug, _hash(token), type_, None, now, now))
    return slug, token


def get_bot(slug: str) -> sqlite3.Row | None:
    return db().execute("SELECT * FROM bots WHERE slug=?", (slug,)).fetchone()


def is_owner(bot: sqlite3.Row, token: str | None) -> bool:
    return bool(token) and secrets.compare_digest(bot["owner_hash"], _hash(token))


def save_bot(slug: str, type_: str, content: dict, lines: list[str]) -> None:
    with _lock:
        db().execute("UPDATE bots SET type=?, content=?, lines=?, updated=? WHERE slug=?",
                     (type_, json.dumps(content), json.dumps(lines), time.time(), slug))


def bot_content(bot: sqlite3.Row) -> dict | None:
    return json.loads(bot["content"]) if bot["content"] else None


def bot_lines(bot: sqlite3.Row) -> list[str]:
    return json.loads(bot["lines"] or "[]")


# ---------- leads and events ----------
def add_lead(slug: str, email: str, note: str) -> None:
    with _lock:
        db().execute("INSERT INTO leads(slug, email, note, ts) VALUES (?,?,?,?)", (slug, email, note, time.time()))


def leads(slug: str) -> list[sqlite3.Row]:
    return db().execute("SELECT email, note, ts FROM leads WHERE slug=? ORDER BY ts", (slug,)).fetchall()


def add_event(slug: str, type_: str, ev: str, v) -> None:
    with _lock:
        db().execute("INSERT INTO events(slug, type, ev, v, ts) VALUES (?,?,?,?,?)",
                     (slug, type_, ev, None if v is None else str(v)[:300], time.time()))


def stats(slug: str, type_: str) -> dict:
    """Same shape as the page's own analytics, so the host panel draws it unchanged."""
    rows = db().execute("SELECT ev, v, COUNT(*) n FROM events WHERE slug=? AND type=? AND ev!='question' GROUP BY ev, v",
                        (slug, type_)).fetchall()
    out = {"sessions": 0, "reached": [], "offer": 0, "clicks": 0, "leads": 0, "completed": 0, "questions": [], "scripted": 0, "ai": 0}
    key = {"start": "sessions", "offer": "offer", "click": "clicks", "lead": "leads", "complete": "completed", "scripted": "scripted", "ai": "ai"}
    for r in rows:
        if r["ev"] == "slide" and r["v"] is not None and r["v"].isdigit() and int(r["v"]) < 200:
            i = int(r["v"])
            out["reached"] += [0] * (i + 1 - len(out["reached"]))
            out["reached"][i] += r["n"]
        elif r["ev"] in key:
            out[key[r["ev"]]] += r["n"]
    out["questions"] = [r["v"] for r in db().execute(
        "SELECT v FROM events WHERE slug=? AND type=? AND ev='question' ORDER BY ts DESC LIMIT 40", (slug, type_))][::-1]
    return out


# ---------- spend (for the monthly caps) ----------
def month() -> str:
    return time.strftime("%Y-%m", time.gmtime())


def add_spend(slug: str, kind: str, usd: float, units: float) -> None:
    with _lock:
        db().execute("INSERT INTO spend(slug, month, kind, usd, units) VALUES (?,?,?,?,?) "
                     "ON CONFLICT(slug, month, kind) DO UPDATE SET usd=usd+excluded.usd, units=units+excluded.units",
                     (slug, month(), kind, usd, units))


def spent(slug: str | None = None) -> float:
    if slug is None:
        r = db().execute("SELECT COALESCE(SUM(usd),0) s FROM spend WHERE month=?", (month(),)).fetchone()
    else:
        r = db().execute("SELECT COALESCE(SUM(usd),0) s FROM spend WHERE month=? AND slug=?", (month(), slug)).fetchone()
    return float(r["s"])


def spend_report(slug: str) -> list[dict]:
    return [dict(r) for r in db().execute("SELECT kind, usd, units FROM spend WHERE slug=? AND month=?", (slug, month()))]


def within_budget(slug: str) -> bool:
    return spent(slug) < config.BOT_MONTHLY_USD and spent() < config.GLOBAL_MONTHLY_USD
