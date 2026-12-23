from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendChatAction, SendMessage, TelegramMethod
from aiogram.types import Chat, Message

from bot.config import Settings
from bot.llm import Claude
from bot.services import ContentService
from bot.storage import Storage

ADMIN = 1001
USER = 2002


class FakeAnthropic:
    """Async fake: replies with a canned text and records every request."""

    def __init__(self, reply: str = "Hello from Claude", stop_reason: str = "end_turn"):
        self.reply, self.stop_reason, self.requests = reply, stop_reason, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.requests.append(kwargs)
        n = len(self.requests)
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="text", text=f"{self.reply} #{n}")])


class RecordingSession(BaseSession):
    """Captures outgoing Telegram API calls instead of sending them."""

    def __init__(self):
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def make_request(self, bot, method: TelegramMethod[Any], timeout=None):
        self.calls.append(method)
        if isinstance(method, SendMessage):
            return Message(message_id=len(self.calls), date=datetime.now(),
                           chat=Chat(id=0, type="private"),
                           text=method.text)
        if isinstance(method, SendChatAction):
            return True
        return True

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError

    async def close(self):
        pass

    def sent_texts(self, chat_id=None) -> list[str]:
        return [c.text for c in self.calls if isinstance(c, SendMessage)
                and (chat_id is None or c.chat_id == chat_id)]


@pytest.fixture
def settings():
    return Settings(bot_token="42:TEST", admin_ids=[ADMIN], channel_id="@test_channel",
                    db_path=":memory:", rate_limit_per_min=3)


@pytest.fixture
def fake_llm():
    return FakeAnthropic()


@pytest.fixture
def service(settings, fake_llm):
    return ContentService(settings, Storage(":memory:"), Claude("claude-opus-5-6", client=fake_llm))


@pytest.fixture
def session():
    return RecordingSession()


@pytest.fixture
def bot(session):
    return Bot("42:TEST", session=session)
