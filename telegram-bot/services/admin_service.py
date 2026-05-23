from aiogram import Bot
from firebase import get_all_admins, get_application
from keyboards import application_detail_keyboard


async def notify_admins(bot: Bot, application_id: str) -> None:
    """
    Send a notification to every admin in Firestore about a new application.
    The message includes the full candidate details.
    """
    admins = await get_all_admins()
    if not admins:
        return

    application = await get_application(application_id)
    if not application:
        return

    comment_text = application.get("comment") or "—"
    message_text = (
        "📋 <b>Нова заявка на роботу</b>\n\n"
        f"👤 <b>ПІБ:</b> {application['full_name']}\n"
        f"🎂 <b>Вік:</b> {application['age']}\n"
        f"📞 <b>Телефон:</b> {application['phone']}\n"
        f"💬 <b>Коментар:</b> {comment_text}\n\n"
        f"🆔 <b>ID заявки:</b> <code>{application_id}</code>\n"
        f"🕐 <b>Надіслано:</b> {application['created_at']}"
    )

    keyboard = application_detail_keyboard(application_id)

    for admin in admins:
        try:
            await bot.send_message(
                chat_id=admin["telegram_id"],
                text=message_text,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        except Exception as e:
            print(f"[AdminNotify] Не вдалося надіслати повідомлення адміну {admin.get('telegram_id')}: {e}")
