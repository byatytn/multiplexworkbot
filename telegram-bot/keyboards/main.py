from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
)
from config import PAGE_SIZE

# Text label for the persistent admin button (used in both keyboard and handler filter)
ADMIN_BTN_APPLICATIONS = "📂 Усі заявки"


# ---------------------------------------------------------------------------
# User inline keyboards
# ---------------------------------------------------------------------------

def start_keyboard() -> InlineKeyboardMarkup:
    """Welcome screen — regular users."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎬 Подати заявку на роботу", callback_data="apply_job")]
        ]
    )


def skip_comment_keyboard() -> InlineKeyboardMarkup:
    """Comment step: Skip + Cancel."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⏭ Пропустити", callback_data="skip_comment")],
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_application")],
        ]
    )


def cancel_keyboard() -> InlineKeyboardMarkup:
    """Cancel button on every form step."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_application")]
        ]
    )


def retry_or_cancel_keyboard() -> InlineKeyboardMarkup:
    """Shown after a submission error."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Спробувати знову", callback_data="retry_application")],
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_application")],
        ]
    )


# ---------------------------------------------------------------------------
# Admin — persistent reply keyboard (always visible at the bottom)
# ---------------------------------------------------------------------------

def admin_reply_keyboard() -> ReplyKeyboardMarkup:
    """
    Permanent bottom keyboard shown to every admin.
    Stays visible until explicitly removed.
    """
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=ADMIN_BTN_APPLICATIONS)]],
        resize_keyboard=True,
        persistent=True,
    )


def remove_reply_keyboard() -> ReplyKeyboardRemove:
    """Remove the reply keyboard (used for non-admins)."""
    return ReplyKeyboardRemove()


# ---------------------------------------------------------------------------
# Admin inline keyboards
# ---------------------------------------------------------------------------

def workers_list_keyboard(workers: list[dict], page: int) -> InlineKeyboardMarkup:
    """
    Paginated list — button text: "1 • Ivan Petrenko"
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
        nav.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"apps_page:{page - 1}"))
    if end < total:
        nav.append(InlineKeyboardButton(text="➡️ Вперед", callback_data=f"apps_page:{page + 1}"))
    if nav:
        buttons.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def worker_detail_keyboard(worker_id: int, status: str) -> InlineKeyboardMarkup:
    """
    Always shows BOTH action buttons regardless of current status,
    so admins can close or reopen in one tap.
    """
    status_label = "🟢 Відкрита" if status == "open" else "🔴 Закрита"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Закрити заявку",
                    callback_data=f"close_worker:{worker_id}",
                ),
                InlineKeyboardButton(
                    text="🔄 Відкрити заявку",
                    callback_data=f"reopen_worker:{worker_id}",
                ),
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="apps_page:0"),
            ],
        ]
    )
