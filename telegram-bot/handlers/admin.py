from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from firebase import get_all_applications, get_application
from keyboards import applications_list_keyboard, application_detail_keyboard

router = Router()


# ---------------------------------------------------------------------------
# /applications — list all submitted applications (admin only)
# ---------------------------------------------------------------------------

@router.message(Command("applications"))
async def cmd_applications(message: Message) -> None:
    """Show all submitted applications as inline buttons."""
    applications = await get_all_applications()

    if not applications:
        await message.answer("📭 Заявок ще не надходило.")
        return

    await message.answer(
        f"📋 <b>Усі заявки</b> ({len(applications)} загалом)\n\n"
        "Оберіть кандидата, щоб переглянути деталі:",
        parse_mode="HTML",
        reply_markup=applications_list_keyboard(applications),
    )


# ---------------------------------------------------------------------------
# Callback — view a specific application by ID
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("view_app:"))
async def view_application(callback: CallbackQuery) -> None:
    """Fetch and display the full details of a specific application."""
    await callback.answer()

    application_id = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    application = await get_application(application_id)

    if not application:
        await callback.message.answer(  # type: ignore[union-attr]
            "⚠️ Заявку не знайдено. Можливо, її було видалено."
        )
        return

    comment_text = application.get("comment") or "—"
    text = (
        "📋 <b>Деталі заявки</b>\n\n"
        f"👤 <b>ПІБ:</b> {application['full_name']}\n"
        f"🎂 <b>Вік:</b> {application['age']}\n"
        f"📞 <b>Телефон:</b> {application['phone']}\n"
        f"💬 <b>Коментар:</b> {comment_text}\n\n"
        f"🆔 <b>ID заявки:</b> <code>{application_id}</code>\n"
        f"🕐 <b>Надіслано:</b> {application['created_at']}\n"
        f"🔗 <b>Telegram ID користувача:</b> <code>{application['telegram_user_id']}</code>"
    )

    await callback.message.answer(  # type: ignore[union-attr]
        text=text,
        parse_mode="HTML",
        reply_markup=application_detail_keyboard(application_id),
    )


# ---------------------------------------------------------------------------
# Callback — go back to full applications list
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "list_applications")
async def list_applications_callback(callback: CallbackQuery) -> None:
    """Re-fetch and re-display the applications list."""
    await callback.answer()

    applications = await get_all_applications()

    if not applications:
        await callback.message.answer(  # type: ignore[union-attr]
            "📭 Заявок ще не надходило."
        )
        return

    await callback.message.answer(  # type: ignore[union-attr]
        f"📋 <b>Усі заявки</b> ({len(applications)} загалом)\n\n"
        "Оберіть кандидата, щоб переглянути деталі:",
        parse_mode="HTML",
        reply_markup=applications_list_keyboard(applications),
    )
