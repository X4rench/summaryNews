"""
AI summarization via Groq API (free tier, llama-3.1-8b-instant).
Falls back to a plain title-only digest if API key is missing.
"""
from __future__ import annotations

from groq import AsyncGroq
from loguru import logger

from config import GROQ_API_KEY, GROQ_MODEL
from services.news_fetcher import Article

_client: AsyncGroq | None = None


def _get_client() -> AsyncGroq | None:
    global _client
    if not GROQ_API_KEY:
        return None
    if _client is None:
        _client = AsyncGroq(api_key=GROQ_API_KEY)
    return _client


async def summarize_article(article: Article) -> str:
    """Return a 2-3 sentence Russian summary of the article."""
    client = _get_client()
    if not client:
        return article.body[:300] or article.title

    text = f"Заголовок: {article.title}\n\n{article.body[:3000]}"
    try:
        resp = await client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты помощник, который делает краткое саммари новостных статей на русском языке. "
                        "Напиши 2-3 предложения: самое важное из статьи, без воды. "
                        "Отвечай только на русском языке."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Сделай саммари этой статьи:\n\n{text}",
                },
            ],
            max_tokens=300,
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        logger.warning("Groq summarization failed: {}", exc)
        return article.body[:300] or article.title


async def build_digest(articles: list[Article], summarize: bool = True) -> str:
    """
    Build a full Telegram-ready digest message from a list of articles.
    Groups by topic, optionally summarises each article.
    """
    if not articles:
        return "📭 Сегодня нет новых статей по вашим темам."

    # Group by topic
    by_topic: dict[str, list[Article]] = {}
    for art in articles:
        by_topic.setdefault(art.topic, []).append(art)

    TOPIC_EMOJI: dict[str, str] = {
        "технологии": "💻", "наука": "🔬", "спорт": "⚽", "политика": "🏛",
        "бизнес": "💼", "здоровье": "🏥", "игры": "🎮", "кино": "🎬",
        "музыка": "🎵", "путешествия": "✈️", "криптовалюта": "₿",
        "ии": "🤖", "экология": "🌿", "экономика": "📈", "космос": "🚀",
        "telegram": "📱",
    }

    lines: list[str] = ["📰 *Ваш ежедневный дайджест новостей*\n"]

    for topic, arts in by_topic.items():
        emoji = TOPIC_EMOJI.get(topic, "📌")
        topic_display = topic.capitalize()
        lines.append(f"\n{emoji} *{topic_display}*")

        for art in arts[:3]:  # max 3 articles per topic
            if summarize and (art.body or art.title):
                summary = await summarize_article(art)
            else:
                summary = art.title

            # Escape Markdown special chars in title for Telegram
            safe_title = art.title.replace("[", "\\[").replace("]", "\\]")
            lines.append(f"\n• [{safe_title}]({art.url})")
            if summarize:
                lines.append(f"  _{summary}_")

    lines.append("\n\n⚙️ Настройте темы командой /settings")
    return "\n".join(lines)
