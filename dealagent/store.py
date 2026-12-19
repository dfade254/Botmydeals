"""Local records: what each store's agent has cost this month, and which posts were already sent to
Bubble (so a double tap or a retry never makes a second copy). SQLite; one file in DEALAGENT_DATA."""
from __future__ import annotations

import sqlite3
import threading
import time

from . import config

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        config.DATA.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(config.DATA / "dealagent.db", check_same_thread=False)
        _conn.executescript("""
            CREATE TABLE IF NOT EXISTS spend (month TEXT, store TEXT, kind TEXT, usd REAL, units REAL, at REAL);
            CREATE INDEX IF NOT EXISTS spend_m ON spend (month, store);
            CREATE TABLE IF NOT EXISTS published (key TEXT PRIMARY KEY, store TEXT, bubble_id TEXT, at REAL);
        """)
    return _conn


def _month() -> str:
    return time.strftime("%Y-%m", time.gmtime())


def add_spend(store: str, kind: str, usd: float, units: float = 0) -> None:
    with _lock:
        db().execute("INSERT INTO spend VALUES (?,?,?,?,?,?)", (_month(), store, kind, usd, units, time.time()))
        db().commit()


def month_spend(store: str | None = None) -> float:
    q, args = "SELECT COALESCE(SUM(usd),0) FROM spend WHERE month=?", [_month()]
    if store is not None:
        q += " AND store=?"
        args.append(store)
    with _lock:
        return db().execute(q, args).fetchone()[0]


def within_budget(store: str) -> bool:
    cap = config.SHOPPER_MONTHLY_USD if store == "shoppers" else config.STORE_MONTHLY_USD
    return month_spend(store) < cap and month_spend() < config.GLOBAL_MONTHLY_USD


def published(key: str) -> str | None:
    with _lock:
        row = db().execute("SELECT bubble_id FROM published WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def mark_published(key: str, store: str, bubble_id: str) -> None:
    with _lock:
        db().execute("INSERT OR REPLACE INTO published VALUES (?,?,?,?)", (key, store, bubble_id, time.time()))
        db().commit()
