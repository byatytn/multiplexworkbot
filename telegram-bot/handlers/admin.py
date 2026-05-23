from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from firebase import get_all_workers, get_worker, update_worker_status, is_admin
from keyboards import workers_list_keyboard, worker_detail_keyboard

router = Router()

STATUS_LABELS = {
    "open": "🟢 Відкрита",
    "closed": "🔴 Закрита",
}


def _worker_detail_text(worker: dict) -> str:
    """Build the full application detail message."""
    worker_id = worker["workerId"]
    comment_text = worker.get("comment") or "—"
    status_label = STATUS_LABELS.get(worker.get("status", "open"), "🟢 Відкрита")

    return (
        f"📋 <b>Заявка на роботу #{worker_id}</b>\n\n"
        f"👤 <b>ПІБ:</b> {worker['fullName']}\n"
        f"🎂 <b>Вік:</b> {worker['age']}\n"
        f"📞 <b>Телефон:</b> {worker['phone']}\n"
        f"💬 <b>Коментар:</b> {comment_text}\n"
        f"📌 <b>Статус:</b> {status_label}\n\n"
        f"🕐 <b>Надіслано:</b> {worker['createdAt']}"
    )


# ---------------------------------------------------------------------------
# Guard — check admin access before showing the panel
# ---------------------------------------------------------------------------

async def _check_admin(telegram_id: int, message_or_callback) -> bool:
    """Return True if user is an admin, otherwise send an access-denied reply."""
    if await is_admin(telegram_id):
        return True

    text = "⛔️ У вас немає доступу до цієї функції."
    if isinstance(message_or_callback, Message):
        await message_or_callback.answer(text)
    else:
        await message_or_callback.answer(text, show_alert=True)
    return False


# ---------------------------------------------------------------------------
# /applications command — shortcut to the applications list
# ---------------------------------------------------------------------------

@router.message(Command("applications"))
async def cmd_applications(message: Message) -> None:
    if not await _check_admin(message.from_user.id, message):  # type: ignore[union-attr]
        return

    workers = await get_all_workers()

    if not workers:
        await message.answer("📭 Заявок ще не надходило.")
        return

    await message.answer(
        f"📂 <b>Усі заявки</b> — {len(workers)} загалом\n"
        "Оберіть кандидата, щоб переглянути деталі:",
        parse_mode="HTML",
        reply_markup=workers_list_keyboard(workers, page=0),
    )


# ---------------------------------------------------------------------------
# Callback — paginated applications list  (apps_page:<n>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("apps_page:"))
async def show_applications_page(callback: CallbackQuery) -> None:
    if not await _check_admin(callback.from_user.id, callback):
        return

    page = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    workers = await get_all_workers()

    if not workers:
        await callback.message.answer("📭 Заявок ще не надходило.")  # type: ignore[union-attr]
        await callback.answer()
        return

    text = (
        f"📂 <b>Усі заявки</b> — {len(workers)} загалом\n"
        "Оберіть кандидата, щоб переглянути деталі:"
    )

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text=text,
            parse_mode="HTML",
            reply_markup=workers_list_keyboard(workers, page),
        )
    except Exception:
        await callback.message.answer(  # type: ignore[union-attr]
            text=text,
            parse_mode="HTML",
            reply_markup=workers_list_keyboard(workers, page),
        )

    await callback.answer()


# ---------------------------------------------------------------------------
# Callback — view a specific worker  (view_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("view_worker:"))
async def view_worker(callback: CallbackQuery) -> None:
    if not await _check_admin(callback.from_user.id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    worker = await get_worker(worker_id)

    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text=_worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, worker.get("status", "open")),
        )
    except Exception:
        await callback.message.answer(  # type: ignore[union-attr]
            text=_worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, worker.get("status", "open")),
        )

    await callback.answer()


# ---------------------------------------------------------------------------
# Callback — close application  (close_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("close_worker:"))
async def close_worker(callback: CallbackQuery) -> None:
    if not await _check_admin(callback.from_user.id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    await update_worker_status(worker_id, "closed")

    worker = await get_worker(worker_id)
    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text=_worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, "closed"),
        )
    except Exception:
        pass

    await callback.answer("✅ Заявку закрито", show_alert=False)


# ---------------------------------------------------------------------------
# Callback — reopen application  (reopen_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("reopen_worker:"))
async def reopen_worker(callback: CallbackQuery) -> None:
    if not await _check_admin(callback.from_user.id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    await update_worker_status(worker_id, "open")

    worker = await get_worker(worker_id)
    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text=_worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, "open"),
        )
    except Exception:
        pass

    await callback.answer("🔓 Заявку відкрито", show_alert=False)
