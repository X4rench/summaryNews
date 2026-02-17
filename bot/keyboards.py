"""
Inline keyboard builders for topic/channel selection (checkbox-style).
Selected items are marked with ✅, unselected with ⬜.
"""
from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services.news_fetcher import ALL_TOPICS

# Default popular Telegram news channels
DEFAULT_TG_CHANNELS = [
    "@bbcnews",
    "@Reuters",
    "@tass_agency",
    "@ria_novosti_news",
    "@meduzaproject",
    "@dwnews",
    "@rt_russian",
    "@techcrunch",
]


def topics_keyboard(selected: set[str]) -> InlineKeyboardMarkup:
    """Checkbox-style inline keyboard for topic selection."""
    builder = InlineKeyboardBuilder()
    for topic in ALL_TOPICS:
        mark = "✅" if topic in selected else "⬜"
        builder.button(
            text=f"{mark} {topic.capitalize()}",
            callback_data=f"topic:{topic}",
        )
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(text="✔️ Готово", callback_data="topics:done")
    )
    return builder.as_markup()


def channels_keyboard(selected: set[str]) -> InlineKeyboardMarkup:
    """Checkbox-style inline keyboard for Telegram channel selection."""
    builder = InlineKeyboardBuilder()
    for ch in DEFAULT_TG_CHANNELS:
        mark = "✅" if ch in selected else "⬜"
        builder.button(
            text=f"{mark} {ch}",
            callback_data=f"channel:{ch}",
        )
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(text="✔️ Готово", callback_data="channels:done")
    )
    return builder.as_markup()


def time_keyboard(selected: str | None = None) -> InlineKeyboardMarkup:
    """Quick-pick time slots for daily digest."""
    times = ["07:00", "09:00", "12:00", "18:00", "21:00"]
    builder = InlineKeyboardBuilder()
    for t in times:
        mark = "🕐 " if t == selected else ""
        builder.button(text=f"{mark}{t}", callback_data=f"time:{t}")
    builder.adjust(3)
    builder.row(
        InlineKeyboardButton(text="✔️ Готово", callback_data="time:done")
    )
    return builder.as_markup()


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📰 Получить дайджест сейчас", callback_data="digest:now")
    builder.button(text="⚙️ Настройки", callback_data="menu:settings")
    builder.button(text="ℹ️ Мои темы", callback_data="menu:my_topics")
    builder.adjust(1)
    return builder.as_markup()


def settings_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🏷 Изменить темы", callback_data="settings:topics")
    builder.button(text="📺 Изменить каналы", callback_data="settings:channels")
    builder.button(text="🕐 Изменить время дайджеста", callback_data="settings:time")
    builder.button(text="◀️ Назад", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
