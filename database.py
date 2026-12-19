import sqlite3
import time

import config

DB_PATH = "rpbot.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS characters (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                story TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS economy (
                user_id INTEGER PRIMARY KEY,
                cash INTEGER NOT NULL DEFAULT 0,
                bank INTEGER NOT NULL DEFAULT 0,
                last_work INTEGER NOT NULL DEFAULT 0,
                last_daily INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                start_ts INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                message_id INTEGER,
                creator_id INTEGER NOT NULL,
                reminded INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS event_attendees (
                event_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                PRIMARY KEY (event_id, user_id)
            );
            """
        )


# ---------- الاقتصاد ----------
def get_account(user_id: int) -> sqlite3.Row:
    with get_conn() as c:
        c.execute(
            "INSERT OR IGNORE INTO economy (user_id, cash) VALUES (?, ?)",
            (user_id, config.START_CASH),
        )
        return c.execute(
            "SELECT * FROM economy WHERE user_id = ?", (user_id,)
        ).fetchone()


def update_account(user_id: int, **fields) -> None:
    get_account(user_id)
    cols = ", ".join(f"{k} = ?" for k in fields)
    with get_conn() as c:
        c.execute(
            f"UPDATE economy SET {cols} WHERE user_id = ?",
            (*fields.values(), user_id),
        )


def now() -> int:
    return int(time.time())
