"""
Onboarding flow: /start → topic quiz → channel selection → digest time.
Uses FSM to track progress across multiple messages.
"""
from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from loguru import logger

from bot.keyboards import topics_keyboard, channels_keyboard, time_keyboard, main_menu_keyboard
from bot.states import OnboardingStates
from services import database as db

router = Router()

# ---------------------------------------------------------------------------
# /start
# ---------------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    user = message.from_user
    await db.upsert_user(user.id, user.username, user.first_name)
    await state.clear()

    existing_topics = await db.get_user_topics(user.id)
    if existing_topics:
        await message.answer(
            f"👋 С возвращением, {user.first_name or 'друг'}!\n"
            "Твой профиль уже настроен. Используй /menu для управления.",
            reply_markup=main_menu_keyboard(),
        )
        return

    await message.answer(
        f"👋 Привет, {user.first_name or 'друг'}! Я — бот-дайджест новостей.\n\n"
        "Я каждый день буду присылать тебе только те новости, которые тебя интересуют.\n\n"
        "📋 *Шаг 1 из 3: Выбери интересующие тебя темы*\n"
        "Нажимай на темы чтобы их выбрать (✅) или убрать (⬜):",
        parse_mode="Markdown",
        reply_markup=topics_keyboard(set()),
    )
    await state.set_state(OnboardingStates.choosing_topics)
    await state.update_data(selected_topics=set(), selected_channels=set())


# ---------------------------------------------------------------------------
# Topic selection callbacks
# ---------------------------------------------------------------------------

@router.callback_query(OnboardingStates.choosing_topics, F.data.startswith("topic:"))
async def cb_toggle_topic(callback: CallbackQuery, state: FSMContext) -> None:
    topic = callback.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[str] = data.get("selected_topics", set())

    if topic in selected:
        selected.discard(topic)
    else:
        selected.add(topic)

    await state.update_data(selected_topics=selected)
    await callback.message.edit_reply_markup(reply_markup=topics_keyboard(selected))
    await callback.answer()


@router.callback_query(OnboardingStates.choosing_topics, F.data == "topics:done")
async def cb_topics_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    selected: set[str] = data.get("selected_topics", set())

    if not selected:
        await callback.answer("⚠️ Выбери хотя бы одну тему!", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_text(
        f"✅ Темы выбраны: {', '.join(sorted(selected))}\n\n"
        "📺 *Шаг 2 из 3: Выбери Telegram-каналы для мониторинга*\n"
        "(необязательно — пропусти если не нужно)",
        parse_mode="Markdown",
        reply_markup=channels_keyboard(set()),
    )
    await state.set_state(OnboardingStates.choosing_channels)


# ---------------------------------------------------------------------------
# Channel selection callbacks
# ---------------------------------------------------------------------------

@router.callback_query(OnboardingStates.choosing_channels, F.data.startswith("channel:"))
async def cb_toggle_channel(callback: CallbackQuery, state: FSMContext) -> None:
    channel = callback.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[str] = data.get("selected_channels", set())

    if channel in selected:
        selected.discard(channel)
    else:
        selected.add(channel)

    await state.update_data(selected_channels=selected)
    await callback.message.edit_reply_markup(reply_markup=channels_keyboard(selected))
    await callback.answer()


@router.callback_query(OnboardingStates.choosing_channels, F.data == "channels:done")
async def cb_channels_done(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    selected_ch: set[str] = data.get("selected_channels", set())

    ch_text = f"Каналы: {', '.join(sorted(selected_ch))}" if selected_ch else "Каналы: не выбраны"
    await callback.message.edit_text(
        f"✅ {ch_text}\n\n"
        "🕐 *Шаг 3 из 3: В какое время присылать дайджест?*\n"
        "Выбери удобное время (UTC):",
        parse_mode="Markdown",
        reply_markup=time_keyboard(),
    )
    await state.set_state(OnboardingStates.choosing_time)


# ---------------------------------------------------------------------------
# Time selection callbacks
# ---------------------------------------------------------------------------

@router.callback_query(OnboardingStates.choosing_time, F.data.startswith("time:"))
async def cb_select_time(callback: CallbackQuery, state: FSMContext) -> None:
    part = callback.data.split(":", 1)[1]
    if part == "done":
        await _finish_onboarding(callback, state)
        return

    await state.update_data(chosen_time=part)
    await callback.message.edit_reply_markup(reply_markup=time_keyboard(selected=part))
    await callback.answer(f"Выбрано время: {part} UTC")


async def _finish_onboarding(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    user_id = callback.from_user.id

    selected_topics: set[str] = data.get("selected_topics", set())
    selected_channels: set[str] = data.get("selected_channels", set())
    chosen_time: str = data.get("chosen_time", "09:00")

    await db.set_user_topics(user_id, list(selected_topics))
    await db.set_user_channels(user_id, list(selected_channels))
    await db.update_user_schedule(user_id, chosen_time, summarize=True)

    await state.clear()

    topics_str = ", ".join(sorted(selected_topics)) if selected_topics else "—"
    ch_str = ", ".join(sorted(selected_channels)) if selected_channels else "не выбраны"

    await callback.message.edit_text(
        "🎉 *Профиль настроен!*\n\n"
        f"📌 Темы: {topics_str}\n"
        f"📺 Каналы: {ch_str}\n"
        f"🕐 Время дайджеста: {chosen_time} UTC\n\n"
        "Первый дайджест придёт в указанное время.\n"
        "Или получи его прямо сейчас! 👇",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer("✅ Настройка завершена!")
    logger.info("User {} completed onboarding: topics={}, time={}", user_id, selected_topics, chosen_time)
