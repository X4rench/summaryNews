import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str = os.environ["BOT_TOKEN"]
GROQ_API_KEY: str = os.environ["GROQ_API_KEY"]
GUARDIAN_API_KEY: str = os.getenv("GUARDIAN_API_KEY", "")
TELEGRAM_API_ID: int = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH: str = os.getenv("TELEGRAM_API_HASH", "")
TELEGRAM_CHANNELS: list[str] = [
    ch.strip()
    for ch in os.getenv("TELEGRAM_CHANNELS", "").split(",")
    if ch.strip()
]

DB_PATH: str = os.getenv("DB_PATH", "data/news_bot.db")
DIGEST_TIME: str = os.getenv("DIGEST_TIME", "09:00")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
