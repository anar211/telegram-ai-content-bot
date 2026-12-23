"""Prompts and content helpers (pure functions, easy to test)."""
from __future__ import annotations

import re
from datetime import date

CHAT_SYSTEM = """You are a friendly, concise assistant inside a Telegram chat.
Write plain text for Telegram: short paragraphs, simple lists with "•", no Markdown tables,
no headings with #. Answer in the language of the user's message."""

POST_SYSTEM = """You are an SMM editor who writes posts for a Telegram channel.
Rules for every post:
- 600-1200 characters, plain text (no Markdown), short paragraphs.
- Start with a strong first line that makes people want to read on.
- One clear idea, a practical takeaway, and a light call to action or question at the end.
- 1-3 fitting emoji and 2-4 hashtags on the last line.
- Do not invent statistics, quotes or facts you are not sure about.
- Write in the language of the topic text, unless told otherwise.
Return only the post text."""

PLAN_SYSTEM = """You are a content strategist for Telegram channels.
Create a 7-day content plan as plain text. For each day give: the day, the format
(tip, case, poll, story, list, myth vs fact, behind the scenes), the topic and a one-line hook.
Mix formats, keep it realistic for one author. Answer in the language of the request."""

TELEGRAM_LIMIT = 4096
_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def post_prompt(topic: str, today: date | None = None) -> list[dict[str, str]]:
    today = today or date.today()
    return [{"role": "user",
             "content": f"Today is {today.isoformat()}. Write a channel post about: {topic}"}]


def plan_prompt(niche: str) -> list[dict[str, str]]:
    return [{"role": "user", "content": f"Channel niche and audience: {niche}"}]


def parse_schedule_args(args: str | None) -> tuple[str, str]:
    """'09:30 topic text' -> ('09:30', 'topic text'). Raises ValueError with a hint."""
    parts = (args or "").strip().split(maxsplit=1)
    if len(parts) != 2 or not _HHMM.match(parts[0]):
        raise ValueError("Format: /schedule HH:MM topic, e.g. /schedule 09:30 Python tips")
    hh, mm = parts[0].split(":")
    return f"{int(hh):02d}:{mm}", parts[1].strip()


def split_message(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    """Split long text on paragraph, then line, then hard boundaries."""
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks
