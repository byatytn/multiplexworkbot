from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import PAGE_SIZE


# ---------------------------------------------------------------------------
# User keyboards
# ---------------------------------------------------------------------------

def start_keyboard() -> InlineKeyboardMarkup:
    """Welcome screen shown to regular users."""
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


def admin_start_keyboard() -> InlineKeyboardMarkup:
    """Welcome screen shown to admins — includes admin panel button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎬 Подати заявку на роботу",
                    callback_data="apply_job",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📂 Усі заявки",
                    callback_data="apps_page:0",
                )
            ],
        ]
    )


def skip_comment_keyboard() -> InlineKeyboardMarkup:
    """Comment step: Skip + Cancel."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏭ Пропустити",
                    callback_data="skip_comment",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Скасувати",
                    callback_data="cancel_application",
                )
            ],
        ]
    )


def cancel_keyboard() -> InlineKeyboardMarkup:
    """Shown on every form step so the user can bail out at any time."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Скасувати",
                    callback_data="cancel_application",
                )
            ]
        ]
    )


def retry_or_cancel_keyboard() -> InlineKeyboardMarkup:
    """Shown after a submission error — let the user retry or give up."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 Спробувати знову",
                    callback_data="retry_application",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Скасувати",
                    callback_data="cancel_application",
                )
            ],
        ]
    )


# ---------------------------------------------------------------------------
# Admin keyboards
# ---------------------------------------------------------------------------

def workers_list_keyboard(workers: list[dict], page: int) -> InlineKeyboardMarkup:
    """
    Paginated list of worker applications.
    Button text: "1 • Ivan Petrenko"
    """
    total = len(workers)
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, total)
    page_workers = workers[start:end]

    buttons = [
        [
            InlineKeyboardButton(
                text=f"{w['workerId']} • {w['fullName']}",
                callback_data=f"view_worker:{w['workerId']}",
            )
        ]
        for w in page_workers
    ]

    nav = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"apps_page:{page - 1}")
        )
    if end < total:
        nav.append(
            InlineKeyboardButton(text="➡️ Вперед", callback_data=f"apps_page:{page + 1}")
        )
    if nav:
        buttons.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def worker_detail_keyboard(worker_id: int, status: str) -> InlineKeyboardMarkup:
    """Keyboard below a full worker application view."""
    action_button = (
        InlineKeyboardButton(
            text="✅ Закрити заявку",
            callback_data=f"close_worker:{worker_id}",
        )
        if status == "open"
        else InlineKeyboardButton(
            text="🔓 Відкрити заявку",
            callback_data=f"reopen_worker:{worker_id}",
        )
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [action_button],
            [
                InlineKeyboardButton(
                    text="🔙 Назад",
                    callback_data="apps_page:0",
                )
            ],
        ]
    )
