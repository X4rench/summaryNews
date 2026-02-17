"""
Settings flow: lets users change topics, channels and digest time after onboarding.
"""
from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from loguru import logger

from bot.keyboards import (
    topics_keyboard, channels_keyboard, time_keyboard,
    settings_menu_keyboard, main_menu_keyboard,
)
from bot.states import SettingsStates
from services import database as db

router = Router()


# ---------------------------------------------------------------------------
# /settings command & settings menu button
# ---------------------------------------------------------------------------

@router.message(Command("settings"))
async def cmd_settings(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("⚙️ *Настройки*\nЧто хочешь изменить?", parse_mode="Markdown",
                         reply_markup=settings_menu_keyboard())


@router.callback_query(F.data == "menu:settings")
async def cb_open_settings(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("⚙️ *Настройки*\nЧто хочешь изменить?", parse_mode="Markdown",
                                     reply_markup=settings_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "menu:main")
async def cb_open_main(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("📰 Главное меню", reply_markup=main_menu_keyboard())
    await callback.answer()


# ---------------------------------------------------------------------------
# Change topics
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "settings:topics")
async def cb_settings_topics(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id
    current = set(await db.get_user_topics(user_id))
    await state.set_state(SettingsStates.choosing_topics)
    await state.update_data(selected_topics=current)
    await callback.message.edit_text(
        "🏷 *Выбери темы* (текущие уже отмечены):",
        parse_mode="Markdown",
        reply_markup=topics_keyboard(current),
    )
    await callback.answer()


@router.callback_query(SettingsStates.choosing_topics, F.data.startswith("topic:"))
async def cb_settings_toggle_topic(callback: CallbackQuery, state: FSMContext) -> None:
    topic = callback.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[str] = data.get("selected_topics", set())
    selected.symmetric_difference_update({topic})
    await state.update_data(selected_topics=selected)
    await callback.message.edit_reply_markup(reply_markup=topics_keyboard(selected))
    await callback.answer()


@router.callback_query(SettingsStates.choosing_topics, F.data == "topics:done")
async def cb_settings_topics_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    selected: set[str] = data.get("selected_topics", set())
    if not selected:
        await callback.answer("⚠️ Выбери хотя бы одну тему!", show_alert=True)
        return
    await db.set_user_topics(callback.from_user.id, list(selected))
    await state.clear()
    await callback.message.edit_text(
        f"✅ Темы обновлены: {', '.join(sorted(selected))}",
        reply_markup=settings_menu_keyboard(),
    )
    await callback.answer("Темы сохранены!")


# ---------------------------------------------------------------------------
# Change channels
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "settings:channels")
async def cb_settings_channels(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id
    current = set(await db.get_user_channels(user_id))
    await state.set_state(SettingsStates.choosing_channels)
    await state.update_data(selected_channels=current)
    await callback.message.edit_text(
        "📺 *Выбери Telegram-каналы для мониторинга:*",
        parse_mode="Markdown",
        reply_markup=channels_keyboard(current),
    )
    await callback.answer()


@router.callback_query(SettingsStates.choosing_channels, F.data.startswith("channel:"))
async def cb_settings_toggle_channel(callback: CallbackQuery, state: FSMContext) -> None:
    ch = callback.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[str] = data.get("selected_channels", set())
    selected.symmetric_difference_update({ch})
    await state.update_data(selected_channels=selected)
    await callback.message.edit_reply_markup(reply_markup=channels_keyboard(selected))
    await callback.answer()


@router.callback_query(SettingsStates.choosing_channels, F.data == "channels:done")
async def cb_settings_channels_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    selected: set[str] = data.get("selected_channels", set())
    await db.set_user_channels(callback.from_user.id, list(selected))
    await state.clear()
    ch_str = ", ".join(sorted(selected)) if selected else "не выбраны"
    await callback.message.edit_text(
        f"✅ Каналы обновлены: {ch_str}",
        reply_markup=settings_menu_keyboard(),
    )
    await callback.answer("Каналы сохранены!")


# ---------------------------------------------------------------------------
# Change digest time
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "settings:time")
async def cb_settings_time(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id
    schedule = await db.get_user_schedule(user_id)
    current_time = schedule.get("digest_time", "09:00")
    await state.set_state(SettingsStates.choosing_time)
    await state.update_data(chosen_time=current_time)
    await callback.message.edit_text(
        "🕐 *Выбери время для ежедневного дайджеста (UTC):*",
        parse_mode="Markdown",
        reply_markup=time_keyboard(selected=current_time),
    )
    await callback.answer()


@router.callback_query(SettingsStates.choosing_time, F.data.startswith("time:"))
async def cb_settings_select_time(callback: CallbackQuery, state: FSMContext) -> None:
    part = callback.data.split(":", 1)[1]
    if part == "done":
        data = await state.get_data()
        chosen_time = data.get("chosen_time", "09:00")
        schedule = await db.get_user_schedule(callback.from_user.id)
        await db.update_user_schedule(callback.from_user.id, chosen_time, bool(schedule.get("summarize", 1)))
        await state.clear()
        await callback.message.edit_text(
            f"✅ Время дайджеста обновлено: {chosen_time} UTC",
            reply_markup=settings_menu_keyboard(),
        )
        await callback.answer("Время сохранено!")
        return

    await state.update_data(chosen_time=part)
    await callback.message.edit_reply_markup(reply_markup=time_keyboard(selected=part))
    await callback.answer(f"Выбрано: {part} UTC")


# ---------------------------------------------------------------------------
# /menu command
# ---------------------------------------------------------------------------

@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("📰 Главное меню", reply_markup=main_menu_keyboard())


@router.callback_query(F.data == "menu:my_topics")
async def cb_my_topics(callback: CallbackQuery) -> None:
    topics = await db.get_user_topics(callback.from_user.id)
    channels = await db.get_user_channels(callback.from_user.id)
    schedule = await db.get_user_schedule(callback.from_user.id)
    topics_str = ", ".join(topics) if topics else "не выбраны"
    ch_str = ", ".join(channels) if channels else "не выбраны"
    await callback.message.edit_text(
        f"📌 *Твои настройки*\n\n"
        f"🏷 Темы: {topics_str}\n"
        f"📺 Каналы: {ch_str}\n"
        f"🕐 Время дайджеста: {schedule.get('digest_time', '09:00')} UTC",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()
