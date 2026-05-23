import logging
import time

from aiogram import Bot, Router, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from firebase import is_admin
from keyboards import (
    start_keyboard,
    admin_start_keyboard,
    cancel_keyboard,
    skip_comment_keyboard,
    retry_or_cancel_keyboard,
)
from services import submit_application, notify_admins
from states import ApplicationForm

logger = logging.getLogger(__name__)
router = Router()

# Abandon timeout: 30 minutes of inactivity clears the state automatically
SESSION_TIMEOUT: int = 30 * 60  # seconds


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _send_start_menu(target: Message, user_id: int) -> None:
    """Send the welcome message with the correct keyboard for this user."""
    user_is_admin = await is_admin(user_id)
    keyboard = admin_start_keyboard() if user_is_admin else start_keyboard()
    await target.answer(
        "🎬 <b>Ласкаво просимо до Multiplex Cinema!</b>\n\n"
        "Ми завжди шукаємо захоплених людей, які хочуть приєднатися до нашої команди. "
        "Якщо ви любите кіно і хочете бути частиною чогось особливого — "
        "ми раді почути від вас!\n\n"
        "Натисніть кнопку нижче, щоб подати заявку. 👇",
        parse_mode="HTML",
        reply_markup=keyboard,
    )


def _is_timed_out(state_data: dict) -> bool:
    """Return True if the session started more than SESSION_TIMEOUT seconds ago."""
    started_at = state_data.get("started_at")
    if started_at is None:
        return False
    return (time.time() - started_at) > SESSION_TIMEOUT


# ---------------------------------------------------------------------------
# /start  —  always resets any active FSM state
# ---------------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """
    /start resets whatever state the user is in and shows the main menu.
    This prevents the bot from ever getting stuck in a half-filled form.
    """
    current_state = await state.get_state()
    if current_state is not None:
        await state.clear()
        logger.info(
            "FSM state cleared on /start for user %s (was: %s)",
            message.from_user.id,  # type: ignore[union-attr]
            current_state,
        )

    await _send_start_menu(message, message.from_user.id)  # type: ignore[union-attr]


# ---------------------------------------------------------------------------
# Cancel application at any step
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "cancel_application")
async def cancel_application(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await callback.message.answer(  # type: ignore[union-attr]
        "❌ <b>Заявку скасовано.</b>\n\n"
        "Ви можете повернутися та подати заявку у будь-який час.",
        parse_mode="HTML",
        reply_markup=start_keyboard(),
    )


# ---------------------------------------------------------------------------
# Retry — restart from the beginning after an error
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "retry_application")
async def retry_application(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await state.update_data(started_at=time.time())
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Давайте заповнимо вашу анкету!</b>\n\n"
        "Будь ласка, введіть ваше <b>повне ім'я</b> (ПІБ):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Start application form
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "apply_job")
async def start_application(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()  # ensure no leftover state from a previous session
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await state.update_data(started_at=time.time())
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Давайте заповнимо вашу анкету!</b>\n\n"
        "Будь ласка, введіть ваше <b>повне ім'я</b> (ПІБ):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 1 — Full Name
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.full_name)
async def process_full_name(message: Message, state: FSMContext) -> None:
    data = await state.get_data()

    if _is_timed_out(data):
        await state.clear()
        await message.answer(
            "⏱ <b>Час сесії вичерпано.</b>\n\n"
            "Будь ласка, почніть заново за допомогою кнопки нижче.",
            parse_mode="HTML",
            reply_markup=start_keyboard(),
        )
        return

    name = (message.text or "").strip()
    if not name:
        await message.answer(
            "⚠️ Будь ласка, введіть ваше повне ім'я.",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(full_name=name)
    await state.set_state(ApplicationForm.age)
    await message.answer(
        f"👍 Приємно познайомитися, <b>{name}</b>!\n\n"
        "🎂 Скільки вам років? Будь ласка, введіть ваш <b>вік</b>:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 2 — Age
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.age)
async def process_age(message: Message, state: FSMContext) -> None:
    data = await state.get_data()

    if _is_timed_out(data):
        await state.clear()
        await message.answer(
            "⏱ <b>Час сесії вичерпано.</b>\n\n"
            "Будь ласка, почніть заново за допомогою кнопки нижче.",
            parse_mode="HTML",
            reply_markup=start_keyboard(),
        )
        return

    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer(
            "⚠️ Вік повинен бути числом. Будь ласка, введіть коректний вік:",
            reply_markup=cancel_keyboard(),
        )
        return

    age = int(raw)
    if age < 16 or age > 80:
        await message.answer(
            "⚠️ Будь ласка, введіть реальний вік (від 16 до 80 років):",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(age=age)
    await state.set_state(ApplicationForm.phone)
    await message.answer(
        "📞 Будь ласка, введіть ваш <b>номер телефону</b>\n"
        "Наприклад: <code>+380XXXXXXXXX</code>",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 3 — Phone
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    data = await state.get_data()

    if _is_timed_out(data):
        await state.clear()
        await message.answer(
            "⏱ <b>Час сесії вичерпано.</b>\n\n"
            "Будь ласка, почніть заново за допомогою кнопки нижче.",
            parse_mode="HTML",
            reply_markup=start_keyboard(),
        )
        return

    phone = (message.text or "").strip()
    if not phone:
        await message.answer(
            "⚠️ Номер телефону не може бути порожнім. Будь ласка, введіть ваш номер:",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(phone=phone)
    await state.set_state(ApplicationForm.comment)
    await message.answer(
        "💬 Хочете щось додати? Введіть короткий <b>коментар</b>\n"
        "або натисніть «Пропустити», якщо нічого додавати:",
        parse_mode="HTML",
        reply_markup=skip_comment_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 4a — Skip comment
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "skip_comment", ApplicationForm.comment)
async def skip_comment(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await callback.answer()
    await state.update_data(comment="")
    await _finalize_application(callback.message, state, bot, callback.from_user.id)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Step 4b — Comment provided
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.comment)
async def process_comment(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()

    if _is_timed_out(data):
        await state.clear()
        await message.answer(
            "⏱ <b>Час сесії вичерпано.</b>\n\n"
            "Будь ласка, почніть заново за допомогою кнопки нижче.",
            parse_mode="HTML",
            reply_markup=start_keyboard(),
        )
        return

    await state.update_data(comment=(message.text or "").strip())
    await _finalize_application(message, state, bot, message.from_user.id)  # type: ignore[union-attr]


# ---------------------------------------------------------------------------
# Finalize — save to Firestore and notify admins
# ---------------------------------------------------------------------------

async def _finalize_application(
    message: Message,
    state: FSMContext,
    bot: Bot,
    telegram_user_id: int,
) -> None:
    """
    Persist the application and notify admins.
    On ANY error the FSM is cleared so the user is never left stuck,
    and a retry/cancel keyboard is offered.
    """
    data = await state.get_data()

    try:
        worker_id = await submit_application(
            full_name=data["full_name"],
            age=data["age"],
            phone=data["phone"],
            comment=data.get("comment", ""),
            telegram_user_id=telegram_user_id,
        )

        # Clear state BEFORE sending the confirmation so any exception there
        # does not leave the user in a broken state.
        await state.clear()

        await message.answer(
            f"✅ <b>Дякуємо! Вашу заявку №{worker_id} надіслано 🎬</b>\n\n"
            "Наша команда розгляне її та зв'яжеться з вами найближчим часом. "
            "Бажаємо успіху! 🍿",
            parse_mode="HTML",
        )

        # Admin notifications are fire-and-forget
        try:
            await notify_admins(bot, worker_id)
        except Exception as notify_err:
            logger.error("Failed to notify admins for worker %s: %s", worker_id, notify_err)

    except Exception as err:
        # Always clear state on error so the user can start fresh
        await state.clear()
        logger.error(
            "Application submission failed for user %s: %s",
            telegram_user_id,
            err,
            exc_info=True,
        )
        await message.answer(
            "⚠️ <b>Під час надсилання заявки сталася помилка.</b>\n"
            "Будь ласка, спробуйте ще раз.",
            parse_mode="HTML",
            reply_markup=retry_or_cancel_keyboard(),
        )


# ---------------------------------------------------------------------------
# Catch-all: unknown messages while FSM is active
# (e.g. stickers, voice, location sent during the form)
# ---------------------------------------------------------------------------

@router.message(StateFilter(ApplicationForm))
async def handle_unexpected_input(message: Message, state: FSMContext) -> None:
    await message.answer(
        "⚠️ Будь ласка, надішліть текстову відповідь або скористайтеся кнопками нижче.",
        reply_markup=cancel_keyboard(),
    )
