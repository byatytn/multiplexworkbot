from aiogram import Bot, Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from states import ApplicationForm
from keyboards import skip_comment_keyboard
from services import submit_application, notify_admins

router = Router()


# ---------------------------------------------------------------------------
# Entry point — triggered by the inline button on /start
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "apply_job")
async def start_application(callback: CallbackQuery, state: FSMContext) -> None:
    """User pressed 'Apply for a Job'. Begin the form."""
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Let's fill in your application!</b>\n\n"
        "First, please enter your <b>full name</b>:",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 1 — Full Name
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.full_name)
async def process_full_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer("⚠️ Please enter your full name.")
        return

    await state.update_data(full_name=name)
    await state.set_state(ApplicationForm.age)
    await message.answer(
        f"👍 Nice to meet you, <b>{name}</b>!\n\n"
        "🎂 How old are you? Please enter your <b>age</b>:",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 2 — Age
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.age)
async def process_age(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ Age must be a number. Please enter a valid age:")
        return

    age = int(raw)
    if age < 16 or age > 80:
        await message.answer("⚠️ Please enter a realistic age (16–80):")
        return

    await state.update_data(age=age)
    await state.set_state(ApplicationForm.phone)
    await message.answer(
        "📞 Please enter your <b>phone number</b> (e.g. +380XXXXXXXXX):",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 3 — Phone number
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    phone = (message.text or "").strip()
    if not phone:
        await message.answer("⚠️ Phone number cannot be empty. Please enter your phone:")
        return

    await state.update_data(phone=phone)
    await state.set_state(ApplicationForm.comment)
    await message.answer(
        "💬 Do you have anything to add? Enter a short <b>comment</b> or press Skip:",
        parse_mode="HTML",
        reply_markup=skip_comment_keyboard(),
    )


# ---------------------------------------------------------------------------
# Step 4a — Comment skipped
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
    comment = (message.text or "").strip()
    await state.update_data(comment=comment)
    await _finalize_application(message, state, bot, message.from_user.id)  # type: ignore[union-attr]


# ---------------------------------------------------------------------------
# Finalization — save to Firebase and notify admins
# ---------------------------------------------------------------------------

async def _finalize_application(
    message: Message,
    state: FSMContext,
    bot: Bot,
    telegram_user_id: int,
) -> None:
    """Save the completed application and notify all admins."""
    data = await state.get_data()
    await state.clear()

    try:
        application_id = await submit_application(
            full_name=data["full_name"],
            age=data["age"],
            phone=data["phone"],
            comment=data.get("comment", ""),
            telegram_user_id=telegram_user_id,
        )

        await message.answer(
            "✅ <b>Thank you! Your application has been sent 🎬</b>\n\n"
            "Our team will review it and get back to you soon. "
            "Good luck! 🍿",
            parse_mode="HTML",
        )

        # Fire-and-forget admin notifications
        await notify_admins(bot, application_id)

    except Exception as e:
        print(f"[ApplicationError] Failed to save application: {e}")
        await message.answer(
            "❌ Something went wrong while submitting your application. "
            "Please try again later or contact us directly.",
        )
