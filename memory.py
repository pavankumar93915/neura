"""NEURA memory: preferences and past tasks in a local SQLite file."""
import sqlite3
import time
from contextlib import closing

DB = "neura_memory.db"


def _conn():
    conn = sqlite3.connect(DB)
    conn.execute("CREATE TABLE IF NOT EXISTS prefs (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS tasks (t REAL, request TEXT, outcome TEXT)")
    return conn


def set_pref(key: str, value: str) -> None:
    with closing(_conn()) as c, c:
        c.execute("INSERT OR REPLACE INTO prefs VALUES (?, ?)", (key, value))


def get_prefs() -> dict:
    with closing(_conn()) as c:
        return dict(c.execute("SELECT key, value FROM prefs").fetchall())


def log_task(request: str, outcome: str) -> None:
    with closing(_conn()) as c, c:
        c.execute("INSERT INTO tasks VALUES (?, ?, ?)", (time.time(), request[:300], outcome[:300]))


def recent_tasks(n: int = 5) -> list:
    with closing(_conn()) as c:
        return c.execute(
            "SELECT request, outcome FROM tasks ORDER BY t DESC LIMIT ?", (n,)
        ).fetchall()