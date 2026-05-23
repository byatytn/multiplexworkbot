from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def start_keyboard() -> InlineKeyboardMarkup:
    """Welcome screen — single 'Apply for a Job' button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎬 Подати заявку на роботу",
                    callback_data="apply_job",
                )
            ]
        ]
    )


def skip_comment_keyboard() -> InlineKeyboardMarkup:
    """Shown during the comment step so users can skip it."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏭ Пропустити",
                    callback_data="skip_comment",
                )
            ]
        ]
    )


def applications_list_keyboard(applications: list[dict]) -> InlineKeyboardMarkup:
    """
    Build a list of buttons — one per candidate.
    Callback data encodes the application_id so we can fetch it later.
    """
    buttons = [
        [
            InlineKeyboardButton(
                text=f"👤 {app['full_name']}",
                callback_data=f"view_app:{app['application_id']}",
            )
        ]
        for app in applications
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def application_detail_keyboard(application_id: str) -> InlineKeyboardMarkup:
    """
    Keyboard shown below a full application view.
    Allows an admin to jump back to the full list.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Усі заявки",
                    callback_data="list_applications",
                )
            ]
        ]
    )
