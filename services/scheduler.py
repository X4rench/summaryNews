"""
APScheduler-based daily digest scheduler.
Checks every minute — sends digest to users whose digest_time matches current UTC time.
"""
from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger

from services import database as db
from bot.handlers.digest import send_digest_to_user


async def _send_scheduled_digests(bot: Bot) -> None:
    now_hhmm = datetime.now(timezone.utc).strftime("%H:%M")
    users = await db.get_all_active_users()

    for user in users:
        if user.get("digest_time") == now_hhmm:
            try:
                await send_digest_to_user(bot, user["user_id"])
            except Exception as exc:
                logger.error("Scheduled digest failed for user {}: {}", user["user_id"], exc)


def create_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        _send_scheduled_digests,
        trigger="cron",
        minute="*",         # runs every minute, checks per-user time inside
        kwargs={"bot": bot},
        id="daily_digest",
        replace_existing=True,
    )
    return scheduler
