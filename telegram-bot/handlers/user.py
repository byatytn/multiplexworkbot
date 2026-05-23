from aiogram import Bot, Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from firebase import is_admin
from keyboards import start_keyboard, admin_start_keyboard, skip_comment_keyboard
from services import submit_application, notify_admins
from states import ApplicationForm

router = Router()


# ---------------------------------------------------------------------------
# /start
# ---------------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Show welcome message. Admins see an extra 'All Applications' button."""
    user_is_admin = await is_admin(message.from_user.id)  # type: ignore[union-attr]

    keyboard = admin_start_keyboard() if user_is_admin else start_keyboard()

    await message.answer(
        text=(
            "🎬 <b>Ласкаво просимо до Multiplex Cinema!</b>\n\n"
            "Ми завжди шукаємо захоплених людей, які хочуть приєднатися до нашої команди. "
            "Якщо ви любите кіно і хочете бути частиною чогось особливого — "
            "ми раді почути від вас!\n\n"
            "Натисніть кнопку нижче, щоб подати заявку. 👇"
        ),
        parse_mode="HTML",
        reply_markup=keyboard,
    )


# ---------------------------------------------------------------------------
# Start application form
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "apply_job")
async def start_application(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(ApplicationForm.full_name)
    await callback.message.answer(  # type: ignore[union-attr]
        "📝 <b>Давайте заповнимо вашу анкету!</b>\n\n"
        "Будь ласка, введіть ваше <b>повне ім'я</b> (ПІБ):",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 1 — Full Name
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.full_name)
async def process_full_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer("⚠️ Будь ласка, введіть ваше повне ім'я.")
        return

    await state.update_data(full_name=name)
    await state.set_state(ApplicationForm.age)
    await message.answer(
        f"👍 Приємно познайомитися, <b>{name}</b>!\n\n"
        "🎂 Скільки вам років? Будь ласка, введіть ваш <b>вік</b>:",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 2 — Age
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.age)
async def process_age(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ Вік повинен бути числом. Будь ласка, введіть коректний вік:")
        return

    age = int(raw)
    if age < 16 or age > 80:
        await message.answer("⚠️ Будь ласка, введіть реальний вік (від 16 до 80 років):")
        return

    await state.update_data(age=age)
    await state.set_state(ApplicationForm.phone)
    await message.answer(
        "📞 Будь ласка, введіть ваш <b>номер телефону</b>\n"
        "Наприклад: <code>+380XXXXXXXXX</code>",
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Step 3 — Phone
# ---------------------------------------------------------------------------

@router.message(ApplicationForm.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    phone = (message.text or "").strip()
    if not phone:
        await message.answer("⚠️ Номер телефону не може бути порожнім. Будь ласка, введіть ваш номер:")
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
    data = await state.get_data()
    await state.clear()

    try:
        worker_id = await submit_application(
            full_name=data["full_name"],
            age=data["age"],
            phone=data["phone"],
            comment=data.get("comment", ""),
            telegram_user_id=telegram_user_id,
        )

        await message.answer(
            f"✅ <b>Дякуємо! Вашу заявку №{worker_id} надіслано 🎬</b>\n\n"
            "Наша команда розгляне її та зв'яжеться з вами найближчим часом. "
            "Бажаємо успіху! 🍿",
            parse_mode="HTML",
        )

        await notify_admins(bot, worker_id)

    except Exception as e:
        print(f"[ApplicationError] {e}")
        await message.answer(
            "❌ Під час надсилання заявки сталася помилка. "
            "Будь ласка, спробуйте ще раз або зв'яжіться з нами безпосередньо.",
        )
