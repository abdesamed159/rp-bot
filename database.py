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
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                executor_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                details TEXT,
                evidence TEXT,
                kind TEXT NOT NULL DEFAULT 'normal',
                dm_channel_id INTEGER,
                dm_message_id INTEGER,
                created_at INTEGER NOT NULL,
                removed INTEGER NOT NULL DEFAULT 0
            );
            """
        )


def ensure_warnings_table() -> None:
    """Create the warnings table (and add newer columns to older DB files)."""
    with get_conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                executor_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                details TEXT,
                evidence TEXT,
                kind TEXT NOT NULL DEFAULT 'normal',
                dm_channel_id INTEGER,
                dm_message_id INTEGER,
                created_at INTEGER NOT NULL,
                removed INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        columns = {row[1] for row in c.execute("PRAGMA table_info(warnings)").fetchall()}
        if "kind" not in columns:
            c.execute("ALTER TABLE warnings ADD COLUMN kind TEXT NOT NULL DEFAULT 'normal'")


# ---------- التحذيرات ----------
def add_warning(
    guild_id: int,
    user_id: int,
    executor_id: int,
    reason: str,
    details: str | None = None,
    evidence: str | None = None,
    kind: str = "normal",
) -> int:
    ensure_warnings_table()
    with get_conn() as c:
        cur = c.execute(
            """
            INSERT INTO warnings
                (guild_id, user_id, executor_id, reason, details, evidence,
                 kind, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guild_id,
                user_id,
                executor_id,
                reason,
                details,
                evidence,
                kind,
                now(),
            ),
        )
        return int(cur.lastrowid)


def set_warning_dm(warn_id: int, channel_id: int | None, message_id: int | None) -> None:
    """Save the DM message so it can be deleted later."""
    ensure_warnings_table()
    with get_conn() as c:
        c.execute(
            "UPDATE warnings SET dm_channel_id = ?, dm_message_id = ? WHERE id = ?",
            (channel_id, message_id, warn_id),
        )


def active_warnings(guild_id: int, user_id: int, kind: str | None = None) -> list[sqlite3.Row]:
    ensure_warnings_table()
    with get_conn() as c:
        if kind is None:
            return c.execute(
                """
                SELECT * FROM warnings
                WHERE guild_id = ? AND user_id = ? AND removed = 0
                ORDER BY id DESC
                """,
                (guild_id, user_id),
            ).fetchall()
        return c.execute(
            """
            SELECT * FROM warnings
            WHERE guild_id = ? AND user_id = ? AND removed = 0 AND kind = ?
            ORDER BY id DESC
            """,
            (guild_id, user_id, kind),
        ).fetchall()


def all_active_warnings() -> list[sqlite3.Row]:
    ensure_warnings_table()
    with get_conn() as c:
        return c.execute("SELECT * FROM warnings WHERE removed = 0").fetchall()


def get_warning(warn_id: int) -> sqlite3.Row | None:
    ensure_warnings_table()
    with get_conn() as c:
        return c.execute("SELECT * FROM warnings WHERE id = ?", (warn_id,)).fetchone()


def remove_warning(warn_id: int) -> None:
    ensure_warnings_table()
    with get_conn() as c:
        c.execute("UPDATE warnings SET removed = 1 WHERE id = ?", (warn_id,))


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
