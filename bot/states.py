from aiogram.fsm.state import State, StatesGroup


class OnboardingStates(StatesGroup):
    choosing_topics = State()
    choosing_channels = State()
    choosing_time = State()


class SettingsStates(StatesGroup):
    choosing_topics = State()
    choosing_channels = State()
    choosing_time = State()
