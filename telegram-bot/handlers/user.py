import logging
import time

from aiogram import Bot, Router, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from firebase import is_admin
from keyboards import (
    start_keyboard,
    admin_reply_keyboard,
    remove_reply_keyboard,
    cancel_keyboard,
    skip_comment_keyboard,
    retry_or_cancel_keyboard,
    ADMIN_BTN_APPLICATIONS,
)
from services import submit_application, notify_admins
from states import ApplicationForm

logger = logging.getLogger(__name__)
router = Router()

SESSION_TIMEOUT: int = 30 * 60  # 30 minutes


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_timed_out(state_data: dict) -> bool:
    started_at = state_data.get("started_at")
    return started_at is not None and (time.time() - started_at) > SESSION_TIMEOUT


async def _send_start_menu(message: Message, user_id: int) -> None:
    """
    Show welcome message.
    Admins get the permanent reply keyboard.
    Regular users get the reply keyboard removed (clean UI).
    Falls back gracefully if Firebase is unavailable.
    """
    try:
        user_is_admin = await is_admin(user_id)
    except Exception as e:
        logger.error("Admin check failed for user %s: %s", user_id, e)
        user_is_admin = False

    if user_is_admin:
        reply_kb = admin_reply_keyboard()
        logger.info("Sending admin start menu to user_id=%s", user_id)
    else:
        reply_kb = remove_reply_keyboard()
        logger.info("Sending user start menu to user_id=%s", user_id)

    await message.answer(
        "🎬 <b>Ласкаво просимо до Multiplex Cinema!</b>\n\n"
        "Ми завжди шукаємо захоплених людей, які хочуть приєднатися до нашої команди. "
        "Якщо ви любите кіно і хочете бути частиною чогось особливого — "
        "ми раді почути від вас!\n\n"
        "Натисніть кнопку нижче, щоб подати заявку. 👇",
        parse_mode="HTML",
        reply_markup=reply_kb,
    )
    # Always show the apply inline button after the welcome text
    await message.answer(
        "👇 Оберіть дію:",
        reply_markup=start_keyboard(),
    )


# ---------------------------------------------------------------------------
# /start — always resets FSM
# ---------------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("➡️  /start from user_id=%s", user_id)

    current_state = await state.get_state()
    if current_state is not None:
        logger.info("Clearing FSM state %s for user %s", current_state, user_id)
        await state.clear()

    await _send_start_menu(message, user_id)


# ---------------------------------------------------------------------------
# Cancel at any step
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "cancel_application")
async def cancel_application(callback: CallbackQuery, state: FSMContext) -> None:
    logger.info("❌ cancel_application from user_id=%s", callback.from_user.id)
    await state.clear()
    await callback.answer()
    await callback.message.answer(  # type: ignore[union-attr]
        "❌ <b>Заявку скасовано.</b>\n\nВи можете повернутися та подати заявку у будь-який час.",
        parse_mode="HTML",
        reply_markup=start_keyboard(),
    )


# ---------------------------------------------------------------------------
# Retry after error
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "retry_application")
async def retry_application(callback: CallbackQuery, state: FSMContext) -> None:
    logger.info("🔄 retry_application from user_id=%s", callback.from_user.id)
    await state.clear()
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await state.update_data(started_at=time.time())
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Давайте заповнимо вашу анкету!</b>\n\nБудь ласка, введіть ваше <b>повне ім'я</b> (ПІБ):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Start application form
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "apply_job")
async def start_application(callback: CallbackQuery, state: FSMContext) -> None:
    logger.info("📝 apply_job from user_id=%s", callback.from_user.id)
    await state.clear()
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await state.update_data(started_at=time.time())
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Давайте заповнимо вашу анкету!</b>\n\nБудь ласка, введіть ваше <b>повне ім'я</b> (ПІБ):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 1 — Full Name
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.full_name)
async def process_full_name(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("👤 full_name from user_id=%s: %r", user_id, message.text)

    if _is_timed_out(await state.get_data()):
        await state.clear()
        await message.answer("⏱ <b>Час сесії вичерпано.</b>\n\nБудь ласка, почніть заново.", parse_mode="HTML", reply_markup=start_keyboard())
        return

    name = (message.text or "").strip()
    if not name:
        await message.answer("⚠️ Будь ласка, введіть ваше повне ім'я.", reply_markup=cancel_keyboard())
        return

    await state.update_data(full_name=name)
    await state.set_state(ApplicationForm.age)
    await message.answer(
        f"👍 Приємно познайомитися, <b>{name}</b>!\n\n🎂 Скільки вам років? Введіть ваш <b>вік</b>:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 2 — Age
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.age)
async def process_age(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("🎂 age from user_id=%s: %r", user_id, message.text)

    if _is_timed_out(await state.get_data()):
        await state.clear()
        await message.answer("⏱ <b>Час сесії вичерпано.</b>\n\nБудь ласка, почніть заново.", parse_mode="HTML", reply_markup=start_keyboard())
        return

    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ Вік повинен бути числом. Будь ласка, введіть коректний вік:", reply_markup=cancel_keyboard())
        return

    age = int(raw)
    if age < 16 or age > 80:
        await message.answer("⚠️ Будь ласка, введіть реальний вік (від 16 до 80 років):", reply_markup=cancel_keyboard())
        return

    await state.update_data(age=age)
    await state.set_state(ApplicationForm.phone)
    await message.answer(
        "📞 Будь ласка, введіть ваш <b>номер телефону</b>\nНаприклад: <code>+380XXXXXXXXX</code>",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 3 — Phone
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    logger.info("📞 phone from user_id=%s: %r", user_id, message.text)

    if _is_timed_out(await state.get_data()):
        await state.clear()
        await message.answer("⏱ <b>Час сесії вичерпано.</b>\n\nБудь ласка, почніть заново.", parse_mode="HTML", reply_markup=start_keyboard())
        return

    phone = (message.text or "").strip()
    if not phone:
        await message.answer("⚠️ Номер телефону не може бути порожнім. Будь ласка, введіть ваш номер:", reply_markup=cancel_keyboard())
        return

    await state.update_data(phone=phone)
    await state.set_state(ApplicationForm.comment)
    await message.answer(
        "💬 Хочете щось додати? Введіть короткий <b>коментар</b> або натисніть «Пропустити»:",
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
    logger.info("💬 comment from user_id=%s", message.from_user.id)  # type: ignore[union-attr]

    if _is_timed_out(await state.get_data()):
        await state.clear()
        await message.answer("⏱ <b>Час сесії вичерпано.</b>\n\nБудь ласка, почніть заново.", parse_mode="HTML", reply_markup=start_keyboard())
        return

    await state.update_data(comment=(message.text or "").strip())
    await _finalize_application(message, state, bot, message.from_user.id)  # type: ignore[union-attr]


# ---------------------------------------------------------------------------
# Finalize
# ---------------------------------------------------------------------------

async def _finalize_application(
    message: Message,
    state: FSMContext,
    bot: Bot,
    telegram_user_id: int,
) -> None:
    data = await state.get_data()
    try:
        worker_id = await submit_application(
            full_name=data["full_name"],
            age=data["age"],
            phone=data["phone"],
            comment=data.get("comment", ""),
            telegram_user_id=telegram_user_id,
        )
        await state.clear()
        await message.answer(
            f"✅ <b>Дякуємо! Вашу заявку №{worker_id} надіслано 🎬</b>\n\n"
            "Наша команда розгляне її та зв'яжеться з вами найближчим часом. Бажаємо успіху! 🍿",
            parse_mode="HTML",
        )
        logger.info("✅ Application #%s submitted by user_id=%s", worker_id, telegram_user_id)
        try:
            await notify_admins(bot, worker_id)
        except Exception as e:
            logger.error("Admin notification failed for worker #%s: %s", worker_id, e)
    except Exception as err:
        await state.clear()
        logger.error("Submission failed for user_id=%s: %s", telegram_user_id, err, exc_info=True)
        await message.answer(
            "⚠️ <b>Під час надсилання заявки сталася помилка.</b>\nБудь ласка, спробуйте ще раз.",
            parse_mode="HTML",
            reply_markup=retry_or_cancel_keyboard(),
        )


# ---------------------------------------------------------------------------
# Catch-all: unexpected input during FSM (stickers, photos, etc.)
# ---------------------------------------------------------------------------

@router.message(StateFilter(ApplicationForm))
async def handle_unexpected_input(message: Message) -> None:
    # Ignore the persistent admin button if pressed during the form
    if message.text == ADMIN_BTN_APPLICATIONS:
        await message.answer(
            "⚠️ Ви зараз заповнюєте анкету. Спочатку завершіть або скасуйте її.",
            reply_markup=cancel_keyboard(),
        )
        return
    logger.info("⚠️ Unexpected FSM input from user_id=%s type=%s", message.from_user.id, message.content_type)  # type: ignore[union-attr]
    await message.answer(
        "⚠️ Будь ласка, надішліть текстову відповідь або скористайтеся кнопками нижче.",
        reply_markup=cancel_keyboard(),
    )
