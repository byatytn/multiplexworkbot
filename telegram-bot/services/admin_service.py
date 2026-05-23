import logging

from aiogram import Bot
from firebase import get_all_admins, get_worker
from keyboards import worker_detail_keyboard

logger = logging.getLogger(__name__)

STATUS_LABELS = {
    "open": "🟢 Відкрита",
    "closed": "🔴 Закрита",
}


def _get_admin_telegram_id(admin: dict) -> int | None:
    """Support both telegramId (new) and telegram_id (legacy) field names."""
    return admin.get("telegramId") or admin.get("telegram_id")


async def notify_admins(bot: Bot, worker_id: int) -> None:
    """
    Broadcast a new application notification to every admin in Firestore.
    One failed delivery does not block the rest.
    """
    admins = await get_all_admins()
    if not admins:
        logger.warning("No admins found in Firestore — skipping notifications.")
        return

    worker = await get_worker(worker_id)
    if not worker:
        logger.error("Worker %s not found after save — cannot notify admins.", worker_id)
        return

    comment_text = worker.get("comment") or "—"
    status_label = STATUS_LABELS.get(worker.get("status", "open"), "🟢 Відкрита")

    message_text = (
        f"📋 <b>Нова заявка на роботу #{worker_id}</b>\n\n"
        f"👤 <b>ПІБ:</b> {worker['fullName']}\n"
        f"🎂 <b>Вік:</b> {worker['age']}\n"
        f"📞 <b>Телефон:</b> {worker['phone']}\n"
        f"💬 <b>Коментар:</b> {comment_text}\n"
        f"📌 <b>Статус:</b> {status_label}\n\n"
        f"🕐 <b>Надіслано:</b> {worker['createdAt']}"
    )

    keyboard = worker_detail_keyboard(worker_id, worker.get("status", "open"))

    for admin in admins:
        chat_id = _get_admin_telegram_id(admin)
        if not chat_id:
            logger.warning("Admin document missing telegramId field: %s", admin)
            continue
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=message_text,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        except Exception as e:
            logger.error(
                "Failed to notify admin %s: %s", chat_id, e, exc_info=True
            )
