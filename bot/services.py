"""Business logic shared by handlers and the scheduler (no Telegram objects here)."""
from __future__ import annotations

import logging
from typing import Any

from .config import Settings
from .content import CHAT_SYSTEM, PLAN_SYSTEM, POST_SYSTEM, plan_prompt, post_prompt
from .llm import Claude
from .storage import Storage

log = logging.getLogger(__name__)


class ContentService:
    def __init__(self, settings: Settings, storage: Storage, llm: Claude):
        self.settings, self.storage, self.llm = settings, storage, llm

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.settings.admin_ids

    async def chat(self, user_id: int, text: str) -> str:
        history = self.storage.history(user_id, self.settings.history_turns)
        messages = [*history, {"role": "user", "content": text}]
        reply = await self.llm.complete(CHAT_SYSTEM, messages, effort=self.settings.chat_effort)
        self.storage.add_message(user_id, "user", text)
        self.storage.add_message(user_id, "assistant", reply)
        return reply

    async def draft_post(self, author_id: int, topic: str) -> tuple[int, str]:
        text = await self.llm.complete(POST_SYSTEM, post_prompt(topic),
                                       effort=self.settings.post_effort)
        return self.storage.save_draft(author_id, topic, text), text

    async def content_plan(self, niche: str) -> str:
        return await self.llm.complete(PLAN_SYSTEM, plan_prompt(niche),
                                       effort=self.settings.post_effort, max_tokens=6000)

    async def autopost(self, bot: Any, schedule_id: int, topic: str, author_id: int) -> None:
        """Scheduled job: generate a post, publish it, tell the author."""
        try:
            draft_id, text = await self.draft_post(author_id, topic)
            await bot.send_message(self.settings.channel_id, text)
            self.storage.set_draft_status(draft_id, "published")
            await bot.send_message(author_id, f"✅ Scheduled post #{schedule_id} published.")
        except Exception as exc:  # noqa: BLE001 - a failed job must not kill the scheduler
            log.exception("autopost %s failed", schedule_id)
            await bot.send_message(author_id, f"⚠️ Scheduled post #{schedule_id} failed: {exc}")
