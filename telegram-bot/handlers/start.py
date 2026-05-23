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
            "🎬 <b>Welcome to Multiplex Cinema!</b>\n\n"
            "We're always looking for passionate people to join our team. "
            "If you love cinema and want to be part of something exciting, "
            "we'd love to hear from you!\n\n"
            "Press the button below to submit your application. 👇"
        ),
        parse_mode="HTML",
        reply_markup=start_keyboard(),
    )
