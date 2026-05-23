import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from firebase import get_all_workers, get_worker, update_worker_status, is_admin
from keyboards import workers_list_keyboard, worker_detail_keyboard, ADMIN_BTN_APPLICATIONS

logger = logging.getLogger(__name__)
router = Router()

STATUS_LABELS = {
    "open": "🟢 Відкрита",
    "closed": "🔴 Закрита",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _worker_detail_text(worker: dict) -> str:
    worker_id = worker["workerId"]
    comment_text = worker.get("comment") or "—"
    status = worker.get("status", "open")
    status_label = STATUS_LABELS.get(status, "🟢 Відкрита")
    return (
        f"📋 <b>Заявка на роботу #{worker_id}</b>\n\n"
        f"👤 <b>ПІБ:</b> {worker['fullName']}\n"
        f"🎂 <b>Вік:</b> {worker['age']}\n"
        f"📞 <b>Телефон:</b> {worker['phone']}\n"
        f"💬 <b>Коментар:</b> {comment_text}\n"
        f"📌 <b>Статус:</b> {status_label}\n\n"
        f"🕐 <b>Надіслано:</b> {worker['createdAt']}"
    )


async def _check_admin(telegram_id: int, obj) -> bool:
    """
    Verify admin access via Firebase (telegramId + userRole == "admin").
    Logs full detail of the check result.
    Returns True if granted, False otherwise (also sends denial message).
    """
    result = await is_admin(telegram_id)
    if result:
        return True

    logger.warning("[AdminCheck] Access denied to user_id=%s", telegram_id)
    text = "⛔️ У вас немає доступу до цієї функції."
    if isinstance(obj, Message):
        await obj.answer(text)
    else:
        await obj.answer(text, show_alert=True)
    return False


async def _send_workers_list(target, page: int = 0) -> None:
    """Fetch workers and send the paginated list to target (Message or CallbackQuery)."""
    workers = await get_all_workers()

    if not workers:
        text = "📭 Заявок ще не надходило."
        if isinstance(target, Message):
            await target.answer(text)
        else:
            await target.message.answer(text)  # type: ignore[union-attr]
        return

    text = (
        f"📂 <b>Усі заявки</b> — {len(workers)} загалом\n"
        "Оберіть кандидата, щоб переглянути деталі:"
    )
    keyboard = workers_list_keyboard(workers, page)

    if isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        # CallbackQuery — try to edit the existing message, fall back to new one
        try:
            await target.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)  # type: ignore[union-attr]
        except Exception:
            await target.message.answer(text, parse_mode="HTML", reply_markup=keyboard)  # type: ignore[union-attr]
        await target.answer()


# ---------------------------------------------------------------------------
# Persistent reply keyboard button — "📂 Усі заявки"
# ---------------------------------------------------------------------------

@router.message(F.text == ADMIN_BTN_APPLICATIONS)
async def btn_all_applications(message: Message) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("📂 Усі заявки pressed by user_id=%s", user_id)
    if not await _check_admin(user_id, message):
        return
    await _send_workers_list(message, page=0)


# ---------------------------------------------------------------------------
# /applications command — same as the button
# ---------------------------------------------------------------------------

@router.message(Command("applications"))
async def cmd_applications(message: Message) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("/applications from user_id=%s", user_id)
    if not await _check_admin(user_id, message):
        return
    await _send_workers_list(message, page=0)


# ---------------------------------------------------------------------------
# Callback — paginated list (apps_page:<n>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("apps_page:"))
async def show_applications_page(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    logger.info("apps_page callback from user_id=%s data=%s", user_id, callback.data)
    if not await _check_admin(user_id, callback):
        return
    page = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    await _send_workers_list(callback, page=page)


# ---------------------------------------------------------------------------
# Callback — view single worker (view_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("view_worker:"))
async def view_worker(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    logger.info("view_worker callback from user_id=%s data=%s", user_id, callback.data)
    if not await _check_admin(user_id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    worker = await get_worker(worker_id)

    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    text = _worker_detail_text(worker)
    keyboard = worker_detail_keyboard(worker_id, worker.get("status", "open"))

    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)  # type: ignore[union-attr]
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)  # type: ignore[union-attr]

    await callback.answer()


# ---------------------------------------------------------------------------
# Callback — close application (close_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("close_worker:"))
async def close_worker(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    logger.info("close_worker from user_id=%s data=%s", user_id, callback.data)
    if not await _check_admin(user_id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]

    try:
        await update_worker_status(worker_id, "closed")
    except Exception as e:
        logger.error("Failed to close worker %d: %s", worker_id, e)
        await callback.answer("❌ Помилка при оновленні статусу.", show_alert=True)
        return

    worker = await get_worker(worker_id)
    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            _worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, "closed"),
        )
    except Exception:
        pass

    await callback.answer("✅ Заявку закрито", show_alert=False)
    logger.info("close_worker: Workers/%d closed by admin user_id=%s", worker_id, user_id)


# ---------------------------------------------------------------------------
# Callback — reopen application (reopen_worker:<id>)
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("reopen_worker:"))
async def reopen_worker(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    logger.info("reopen_worker from user_id=%s data=%s", user_id, callback.data)
    if not await _check_admin(user_id, callback):
        return

    worker_id = int(callback.data.split(":")[1])  # type: ignore[union-attr]

    try:
        await update_worker_status(worker_id, "open")
    except Exception as e:
        logger.error("Failed to reopen worker %d: %s", worker_id, e)
        await callback.answer("❌ Помилка при оновленні статусу.", show_alert=True)
        return

    worker = await get_worker(worker_id)
    if not worker:
        await callback.answer("⚠️ Заявку не знайдено.", show_alert=True)
        return

    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            _worker_detail_text(worker),
            parse_mode="HTML",
            reply_markup=worker_detail_keyboard(worker_id, "open"),
        )
    except Exception:
        pass

    await callback.answer("🔄 Заявку відкрито", show_alert=False)
    logger.info("reopen_worker: Workers/%d reopened by admin user_id=%s", worker_id, user_id)
