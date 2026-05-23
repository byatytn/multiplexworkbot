from aiogram import Bot
from firebase import get_all_admins, get_worker
from keyboards import worker_detail_keyboard

STATUS_LABELS = {
    "open": "🟢 Відкрита",
    "closed": "🔴 Закрита",
}


async def notify_admins(bot: Bot, worker_id: int) -> None:
    """
    Broadcast a new application notification to every admin in Firestore.
    One failed delivery does not block the rest.
    """
    admins = await get_all_admins()
    if not admins:
        return

    worker = await get_worker(worker_id)
    if not worker:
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
        try:
            await bot.send_message(
                chat_id=admin["telegramId"],
                text=message_text,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        except Exception as e:
            print(f"[AdminNotify] Не вдалося сповістити адміна {admin.get('telegramId')}: {e}")
