# 📰 News Digest Telegram Bot

Персональный дайджест новостей: бот читает новости из интернета и Telegram-каналов и каждый день присылает только то, что тебе интересно.

## Возможности

- **Онбординг с чекбоксами** — выбираешь темы и Telegram-каналы при первом запуске
- **15 тем**: технологии, наука, спорт, политика, бизнес, здоровье, игры, кино, музыка, путешествия, крипто, ИИ, экология, экономика, космос
- **Источники**: The Guardian API + Google News RSS + Telegram-каналы (через Telethon)
- **AI-саммари**: каждая статья кратко пересказывается на русском (Groq / llama-3.1-8b-instant, бесплатно)
- **Расписание**: выбираешь время ежедневной отправки (UTC)
- **Дедупликация**: уже показанные статьи не повторяются
- **Все API бесплатные**: Guardian (5000 req/day), Google News RSS (безлимит), Groq (14400 req/day)

## Структура проекта

```
summaryNews/
├── main.py                     # точка входа
├── config.py                   # настройки из .env
├── requirements.txt
├── .env.example                # шаблон переменных окружения
├── data/                       # SQLite БД и Telethon сессия
├── bot/
│   ├── handlers/
│   │   ├── onboarding.py       # /start и FSM онбординга
│   │   ├── settings.py         # /settings, изменение тем/каналов/времени
│   │   └── digest.py           # /digest, кнопка "получить сейчас"
│   ├── middlewares/
│   ├── keyboards.py            # inline-клавиатуры с чекбоксами
│   └── states.py               # FSM состояния
└── services/
    ├── database.py             # SQLite (aiosqlite) — пользователи, темы, расписание
    ├── news_fetcher.py         # Guardian API + Google News RSS
    ├── tg_reader.py            # Telethon — чтение Telegram-каналов
    ├── summarizer.py           # Groq AI саммаризация
    └── scheduler.py            # APScheduler — ежедневная рассылка
```

## Быстрый старт

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Создай `.env`

```bash
cp .env.example .env
```

Заполни `.env`:

| Переменная | Где взять | Обязательно |
|---|---|---|
| `BOT_TOKEN` | [@BotFather](https://t.me/BotFather) в Telegram | ✅ |
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) (бесплатно) | ✅ |
| `GUARDIAN_API_KEY` | [open-platform.theguardian.com](https://open-platform.theguardian.com/access) (бесплатно) | Рекомендуется |
| `TELEGRAM_API_ID` + `TELEGRAM_API_HASH` | [my.telegram.org](https://my.telegram.org) | Только для чтения TG-каналов |
| `TELEGRAM_CHANNELS` | список каналов через запятую | Только для чтения TG-каналов |

### 3. Запуск

```bash
python main.py
```

## Команды бота

| Команда | Описание |
|---|---|
| `/start` | Онбординг (выбор тем, каналов, времени) |
| `/menu` | Главное меню |
| `/digest` | Получить дайджест прямо сейчас |
| `/settings` | Изменить настройки |

## Бесплатные API

- **[The Guardian](https://open-platform.theguardian.com/)** — 5000 запросов/день, полный текст статей
- **Google News RSS** — безлимит, без API-ключа
- **[Groq](https://console.groq.com)** — 14400 запросов/день, llama-3.1-8b-instant (128K контекст)

## Заметки

- Telethon использует аккаунт Telegram (не бот) для чтения каналов. Используй отдельный аккаунт.
- Расписание работает по UTC. При первом запуске с Telethon потребуется ввести номер телефона.
- SQLite-база хранится в `data/news_bot.db`.
