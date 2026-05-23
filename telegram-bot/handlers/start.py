from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from keyboards import start_keyboard

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """
    Handle /start command.
    Greet the user and show the 'Apply for a Job' button.
    """
    await message.answer(
        text=(
            "🎬 <b>Ласкаво просимо до Multiplex Cinema!</b>\n\n"
            "Ми завжди шукаємо захоплених людей, які хочуть приєднатися до нашої команди. "
            "Якщо ви любите кіно і хочете бути частиною чогось особливого — "
            "ми раді почути від вас!\n\n"
            "Натисніть кнопку нижче, щоб подати заявку. 👇"
        ),
        parse_mode="HTML",
        reply_markup=start_keyboard(),
    )
