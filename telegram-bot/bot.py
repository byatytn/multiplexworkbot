"""
Multiplex Cinema — Telegram Recruitment Bot
Entry point: python bot.py
"""

import asyncio
import logging
import sys
import traceback

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent, Update

from config import BOT_TOKEN
from handlers import user_router, admin_router
from firebase import validate_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s — %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Global error handler
# ---------------------------------------------------------------------------

async def global_error_handler(event: ErrorEvent) -> None:
    update: Update | None = event.update
    update_id = update.update_id if update else "unknown"
    logger.error(
        "Unhandled exception in update %s: %s",
        update_id,
        event.exception,
        exc_info=event.exception,
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 60)
    print("  Multiplex Cinema — Telegram Recruitment Bot")
    print("=" * 60)

    # 1. Validate Firebase
    print("[1/4] Validating Firebase credentials…")
    firebase_ok = validate_connection()
    if not firebase_ok:
        print(
            "\n❌ Firebase credentials are INVALID.\n"
            "Fix: Firebase Console → Project Settings → Service Accounts\n"
            "     → Generate new private key → copy full JSON into FIREBASE_CREDENTIALS_JSON secret.\n"
        )
    else:
        print("[1/4] Firebase ✅ connected")

    # 2. Create bot & dispatcher
    print("[2/4] Initialising bot…")
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    print(f"[2/4] Bot ✅  @{me.username}  (id={me.id})")
    logger.info("Authenticated as @%s (id=%s)", me.username, me.id)

    dp = Dispatcher(storage=MemoryStorage())
    dp.errors.register(global_error_handler)
    dp.include_router(user_router)
    dp.include_router(admin_router)
    print("[2/4] Routers ✅ registered")

    # 3. Delete webhook to avoid polling conflicts
    print("[3/4] Removing any existing webhook…")
    await bot.delete_webhook(drop_pending_updates=True)
    print("[3/4] Webhook ✅ cleared")

    # 4. Start polling — no startup notifications (silent start)
    print("[4/4] Starting polling… Bot is now ONLINE.")
    print("=" * 60)
    logger.info("🎬 Multiplex Recruitment Bot — polling started")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


# ---------------------------------------------------------------------------
# Auto-reconnect wrapper
# ---------------------------------------------------------------------------

async def run_with_reconnect() -> None:
    attempt = 0
    while True:
        attempt += 1
        try:
            await main()
        except KeyboardInterrupt:
            logger.info("Stopped by user.")
            break
        except Exception:
            wait = min(60, 5 * attempt)
            logger.error(
                "Bot crashed (attempt %d). Restarting in %ds…\n%s",
                attempt, wait, traceback.format_exc(),
            )
            await asyncio.sleep(wait)


if __name__ == "__main__":
    asyncio.run(run_with_reconnect())
