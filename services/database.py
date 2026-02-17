"""
Async SQLite database layer using aiosqlite.
All user preferences, topics, channels and seen articles live here.
"""
from __future__ import annotations

import os
import aiosqlite
from loguru import logger

from config import DB_PATH

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    language    TEXT DEFAULT 'ru',
    created_at  TEXT DEFAULT (datetime('now')),
    is_active   INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS user_topics (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    topic    TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE(user_id, topic)
);

CREATE TABLE IF NOT EXISTS user_channels (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    channel  TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE(user_id, channel)
);

CREATE TABLE IF NOT EXISTS user_schedule (
    user_id      INTEGER PRIMARY KEY,
    digest_time  TEXT DEFAULT '09:00',
    summarize    INTEGER DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS seen_articles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    article_url TEXT NOT NULL,
    seen_at     TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE(user_id, article_url)
);

CREATE INDEX IF NOT EXISTS idx_user_topics    ON user_topics(user_id);
CREATE INDEX IF NOT EXISTS idx_user_channels  ON user_channels(user_id);
CREATE INDEX IF NOT EXISTS idx_seen_articles  ON seen_articles(user_id, article_url);
"""


async def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(_SCHEMA)
        await db.commit()
    logger.info("Database initialised at {}", DB_PATH)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

async def upsert_user(user_id: int, username: str | None, first_name: str | None) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users (user_id, username, first_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username   = excluded.username,
                first_name = excluded.first_name,
                is_active  = 1
            """,
            (user_id, username, first_name),
        )
        # Ensure schedule row exists
        await db.execute(
            "INSERT OR IGNORE INTO user_schedule (user_id) VALUES (?)",
            (user_id,),
        )
        await db.commit()


async def deactivate_user(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_active=0 WHERE user_id=?", (user_id,))
        await db.commit()


async def get_all_active_users() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT u.user_id, u.language, s.digest_time, s.summarize "
            "FROM users u JOIN user_schedule s ON u.user_id=s.user_id "
            "WHERE u.is_active=1"
        ) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Topics
# ---------------------------------------------------------------------------

async def set_user_topics(user_id: int, topics: list[str]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM user_topics WHERE user_id=?", (user_id,))
        await db.executemany(
            "INSERT OR IGNORE INTO user_topics (user_id, topic) VALUES (?, ?)",
            [(user_id, t) for t in topics],
        )
        await db.commit()


async def get_user_topics(user_id: int) -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT topic FROM user_topics WHERE user_id=?", (user_id,)
        ) as cur:
            rows = await cur.fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Telegram channels
# ---------------------------------------------------------------------------

async def set_user_channels(user_id: int, channels: list[str]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM user_channels WHERE user_id=?", (user_id,))
        await db.executemany(
            "INSERT OR IGNORE INTO user_channels (user_id, channel) VALUES (?, ?)",
            [(user_id, ch) for ch in channels],
        )
        await db.commit()


async def get_user_channels(user_id: int) -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT channel FROM user_channels WHERE user_id=?", (user_id,)
        ) as cur:
            rows = await cur.fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Seen articles (deduplication)
# ---------------------------------------------------------------------------

async def mark_seen(user_id: int, url: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO seen_articles (user_id, article_url) VALUES (?, ?)",
            (user_id, url),
        )
        await db.commit()


async def filter_unseen(user_id: int, urls: list[str]) -> list[str]:
    """Return only URLs the user hasn't seen yet."""
    if not urls:
        return []
    async with aiosqlite.connect(DB_PATH) as db:
        placeholders = ",".join("?" * len(urls))
        async with db.execute(
            f"SELECT article_url FROM seen_articles "
            f"WHERE user_id=? AND article_url IN ({placeholders})",
            [user_id, *urls],
        ) as cur:
            seen = {r[0] for r in await cur.fetchall()}
    return [u for u in urls if u not in seen]


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------

async def get_user_schedule(user_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT digest_time, summarize FROM user_schedule WHERE user_id=?",
            (user_id,),
        ) as cur:
            row = await cur.fetchone()
    if row:
        return dict(row)
    return {"digest_time": "09:00", "summarize": 1}


async def update_user_schedule(user_id: int, digest_time: str, summarize: bool) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE user_schedule SET digest_time=?, summarize=? WHERE user_id=?",
            (digest_time, int(summarize), user_id),
        )
        await db.commit()
