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
from firebase import validate_connection, get_all_admins

# ---------------------------------------------------------------------------
# Logging — print to stdout so Replit shows it in the console
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s — %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Global error handler — logs everything, never crashes the loop
# ---------------------------------------------------------------------------

async def global_error_handler(event: ErrorEvent) -> None:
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
# Startup notification to all admins
# ---------------------------------------------------------------------------

async def _notify_admins_online(bot: Bot) -> None:
    """Send 'Bot is online' to every admin when the bot starts successfully."""
    try:
        admins = await get_all_admins()
        if not admins:
            logger.warning("No admins found in Firestore — startup notification skipped.")
            return
        for admin in admins:
            chat_id = admin.get("telegramId") or admin.get("telegram_id")
            name = admin.get("name", "Admin")
            if not chat_id:
                continue
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "🟢 <b>Бот запущено успішно!</b>\n\n"
                        f"Привіт, {name}! Бот <b>Multiplex Recruitment</b> онлайн і готовий приймати заявки."
                    ),
                    parse_mode="HTML",
                )
                logger.info("Startup notification sent to admin %s (%s)", name, chat_id)
            except Exception as e:
                logger.error("Could not send startup notification to %s: %s", chat_id, e)
    except Exception as e:
        logger.error("Failed to load admins for startup notification: %s", e)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 60)
    print("  Multiplex Cinema — Telegram Recruitment Bot")
    print("=" * 60)

    # --- 1. Validate Firebase credentials immediately ---
    print("[1/4] Validating Firebase credentials…")
    firebase_ok = validate_connection()
    if not firebase_ok:
        print(
            "\n❌ Firebase credentials are INVALID.\n"
            "Fix steps:\n"
            "  1. Go to Firebase Console → Project Settings → Service Accounts\n"
            "  2. Click 'Generate new private key' and download the JSON file\n"
            "  3. Open the JSON file, copy ALL its contents\n"
            "  4. In Replit Secrets, update FIREBASE_CREDENTIALS_JSON with the full JSON text\n"
            "     (it must start with { and contain \"type\": \"service_account\" )\n"
        )
        # Do not exit — bot can still work for basic commands even without Firebase
    else:
        print("[1/4] Firebase ✅ connected")

    # --- 2. Create bot & dispatcher ---
    print("[2/4] Initialising bot…")
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    me = await bot.get_me()
    print(f"[2/4] Bot ✅  @{me.username}  (id={me.id})")
    logger.info("Authenticated as @%s (id=%s)", me.username, me.id)

    dp = Dispatcher(storage=MemoryStorage())
    dp.errors.register(global_error_handler)
    dp.include_router(user_router)
    dp.include_router(admin_router)
    print("[2/4] Routers ✅ registered")

    # --- 3. Delete any existing webhook to avoid polling conflicts ---
    print("[3/4] Removing any existing webhook…")
    await bot.delete_webhook(drop_pending_updates=True)
    print("[3/4] Webhook ✅ cleared")

    # --- 4. Start polling ---
    print("[4/4] Starting polling… Bot is now ONLINE.")
    print("=" * 60)
    logger.info("🎬 Multiplex Recruitment Bot — polling started")

    # Send startup notification to admins (fire-and-forget)
    if firebase_ok:
        asyncio.create_task(_notify_admins_online(bot))

    try:
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


# ---------------------------------------------------------------------------
# Auto-reconnect wrapper
# ---------------------------------------------------------------------------

async def run_with_reconnect() -> None:
    """
    Wraps main() in a retry loop so the bot automatically reconnects
    after any unexpected crash (network blip, Telegram 500, etc.).
    """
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
                attempt,
                wait,
                traceback.format_exc(),
            )
            await asyncio.sleep(wait)


if __name__ == "__main__":
    asyncio.run(run_with_reconnect())
