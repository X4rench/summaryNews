"""
Entry point: starts aiogram bot + Telethon reader + APScheduler.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from loguru import logger

from config import BOT_TOKEN
from services.database import init_db
from services.tg_reader import tg_reader
from services.scheduler import create_scheduler

from bot.handlers import onboarding, settings, digest


async def main() -> None:
    # ------------------------------------------------------------------
    # 1. Database
    # ------------------------------------------------------------------
    await init_db()

    # ------------------------------------------------------------------
    # 2. Bot & Dispatcher
    # ------------------------------------------------------------------
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Register routers (order matters — onboarding first)
    dp.include_router(onboarding.router)
    dp.include_router(settings.router)
    dp.include_router(digest.router)

    # ------------------------------------------------------------------
    # 3. Scheduler
    # ------------------------------------------------------------------
    scheduler = create_scheduler(bot)
    scheduler.start()
    logger.info("Scheduler started")

    # ------------------------------------------------------------------
    # 4. Telethon reader (optional)
    # ------------------------------------------------------------------
    await tg_reader.start()

    # ------------------------------------------------------------------
    # 5. Start polling
    # ------------------------------------------------------------------
    logger.info("Bot started")
    try:
        if tg_reader.enabled:
            # Run both aiogram polling and Telethon in parallel
            await asyncio.gather(
                dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()),
                tg_reader._client.run_until_disconnected(),  # type: ignore[union-attr]
            )
        else:
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown(wait=False)
        await tg_reader.stop()
        await bot.session.close()
        logger.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
