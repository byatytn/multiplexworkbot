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
        await message.answer("📭 No applications have been submitted yet.")
        return

    await message.answer(
        f"📋 <b>All Applications</b> ({len(applications)} total)\n\n"
        "Select a candidate to view their details:",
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
            "⚠️ Application not found. It may have been deleted."
        )
        return

    comment_text = application.get("comment") or "—"
    text = (
        "📋 <b>Job Application Details</b>\n\n"
        f"👤 <b>Full Name:</b> {application['full_name']}\n"
        f"🎂 <b>Age:</b> {application['age']}\n"
        f"📞 <b>Phone:</b> {application['phone']}\n"
        f"💬 <b>Comment:</b> {comment_text}\n\n"
        f"🆔 <b>Application ID:</b> <code>{application_id}</code>\n"
        f"🕐 <b>Submitted:</b> {application['created_at']}\n"
        f"🔗 <b>Telegram User ID:</b> <code>{application['telegram_user_id']}</code>"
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
            "📭 No applications have been submitted yet."
        )
        return

    await callback.message.answer(  # type: ignore[union-attr]
        f"📋 <b>All Applications</b> ({len(applications)} total)\n\n"
        "Select a candidate to view their details:",
        parse_mode="HTML",
        reply_markup=applications_list_keyboard(applications),
    )
