"""
On-demand digest handler — triggered by "Get digest now" button.
Also used by the scheduler for automatic delivery.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot, Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from loguru import logger

from services import database as db
from services.news_fetcher import fetch_news_for_topics
from services.summarizer import build_digest
from services.tg_reader import tg_reader

router = Router()

MAX_MESSAGE_LEN = 4000  # Telegram limit is 4096


def _split_message(text: str, max_len: int = MAX_MESSAGE_LEN) -> list[str]:
    """Split long digest into multiple Telegram messages."""
    parts: list[str] = []
    while len(text) > max_len:
        split_at = text.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        parts.append(text[:split_at])
        text = text[split_at:].lstrip()
    if text:
        parts.append(text)
    return parts


async def send_digest_to_user(bot: Bot, user_id: int) -> None:
    """Fetch news, build digest and send it to a single user."""
    topics = await db.get_user_topics(user_id)
    schedule = await db.get_user_schedule(user_id)
    summarize = bool(schedule.get("summarize", 1))

    if not topics:
        await bot.send_message(
            user_id,
            "⚠️ У тебя не выбраны темы. Используй /settings чтобы настроить интересы.",
        )
        return

    await bot.send_message(user_id, "⏳ Собираю новости для тебя…")

    # Fetch from web sources
    articles = await fetch_news_for_topics(topics, hours_back=24)

    # Fetch from Telegram channels (if enabled)
    if tg_reader.enabled:
        tg_articles = await tg_reader.fetch_recent(hours_back=24)
        articles.extend(tg_articles)

    # Filter already-seen articles
    urls = [a.url for a in articles if a.url]
    unseen_urls = set(await db.filter_unseen(user_id, urls))
    new_articles = [a for a in articles if a.url in unseen_urls]

    if not new_articles:
        await bot.send_message(user_id, "📭 Новых статей нет — все уже показаны ранее.")
        return

    # Mark as seen
    mark_tasks = [db.mark_seen(user_id, a.url) for a in new_articles if a.url]
    await asyncio.gather(*mark_tasks)

    # Build and send digest
    digest_text = await build_digest(new_articles, summarize=summarize)
    for part in _split_message(digest_text):
        try:
            await bot.send_message(user_id, part, parse_mode="Markdown", disable_web_page_preview=True)
        except Exception as exc:
            logger.error("Failed to send digest part to {}: {}", user_id, exc)
            # Fallback: send without markdown
            await bot.send_message(user_id, part, disable_web_page_preview=True)

    logger.info("Digest sent to user {} ({} articles)", user_id, len(new_articles))


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "digest:now")
async def cb_digest_now(callback: CallbackQuery, bot: Bot) -> None:
    await callback.answer("Собираю дайджест…")
    await send_digest_to_user(bot, callback.from_user.id)


@router.message(Command("digest"))
async def cmd_digest(message: Message, bot: Bot) -> None:
    await send_digest_to_user(bot, message.from_user.id)
