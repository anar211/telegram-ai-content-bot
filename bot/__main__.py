"""Run the bot: `python -m bot`"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

from .config import Settings
from .handlers import build_router
from .llm import Claude
from .ratelimit import RateLimiter
from .scheduler import AutoPoster
from .services import ContentService
from .storage import Storage


async def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings()
    if not settings.bot_token:
        raise SystemExit("Set BOT_TOKEN in .env (get one from @BotFather).")

    bot = Bot(settings.bot_token)
    service = ContentService(settings, Storage(settings.db_path), Claude(settings.claude_model))
    poster = AutoPoster(service, bot, settings.timezone)
    restored = poster.restore()
    poster.start()
    logging.info("restored %d autopost schedule(s)", restored)

    dp = Dispatcher()
    dp.include_router(build_router(service, poster, RateLimiter(settings.rate_limit_per_min)))
    await bot.set_my_commands([
        BotCommand(command="help", description="What I can do"),
        BotCommand(command="plan", description="7-day content plan"),
        BotCommand(command="post", description="Post draft (admins)"),
        BotCommand(command="schedule", description="Daily autopost (admins)"),
        BotCommand(command="reset", description="Forget the conversation"),
    ])
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
