"""
Multiplex Cinema — Telegram Recruitment Bot
Entry point: python bot.py
"""

import asyncio
import logging
import sys
from typing import Any, Awaitable, Callable

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import TelegramObject, Update, ErrorEvent

from config import BOT_TOKEN
from handlers import user_router, admin_router

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s — %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Global error handler
# ---------------------------------------------------------------------------

async def global_error_handler(event: ErrorEvent) -> None:
    """
    Catches any unhandled exception that bubbles up through a handler.
    Logs the full traceback without crashing the polling loop.
    """
    update: Update | None = event.update
    exc = event.exception

    update_id = update.update_id if update else "unknown"
    logger.error(
        "Unhandled exception in update %s: %s",
        update_id,
        exc,
        exc_info=exc,
    )


# ---------------------------------------------------------------------------
# Bot & Dispatcher setup
# ---------------------------------------------------------------------------

async def main() -> None:
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # MemoryStorage is fine for FSM here.
    # Swap for RedisStorage for persistence across restarts.
    dp = Dispatcher(storage=MemoryStorage())

    # Register global error handler
    dp.errors.register(global_error_handler)

    # Register routers — user first, then admin
    dp.include_router(user_router)
    dp.include_router(admin_router)

    logger.info("🎬 Multiplex Recruitment Bot is starting…")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
