"""Drive the real aiogram Dispatcher with fake Telegram updates."""
from datetime import datetime

from aiogram import Dispatcher
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from bot.handlers import DraftAction, build_router
from bot.ratelimit import RateLimiter
from bot.scheduler import AutoPoster

from .conftest import ADMIN, USER


def make_dp(service, bot, limit=3):
    poster = AutoPoster(service, bot, "UTC")
    dp = Dispatcher()
    dp.include_router(build_router(service, poster, RateLimiter(limit)))
    return dp, poster


def msg_update(text, user_id, uid=[0]):  # noqa: B006 - simple counter
    uid[0] += 1
    user = User(id=user_id, is_bot=False, first_name="T")
    return Update(update_id=uid[0], message=Message(
        message_id=uid[0], date=datetime.now(), chat=Chat(id=user_id, type="private"),
        from_user=user, text=text))


async def feed(dp, bot, update):
    await dp.feed_update(bot, update)


async def test_chat_message_gets_ai_reply(service, bot, session):
    dp, _ = make_dp(service, bot)
    await feed(dp, bot, msg_update("What is RAG?", USER))
    assert session.sent_texts(USER)[-1].startswith("Hello from Claude")


async def test_rate_limit(service, bot, session):
    dp, _ = make_dp(service, bot, limit=1)
    await feed(dp, bot, msg_update("one", USER))
    await feed(dp, bot, msg_update("two", USER))
    assert "too fast" in session.sent_texts(USER)[-1]


async def test_post_is_admin_only(service, bot, session):
    dp, _ = make_dp(service, bot)
    await feed(dp, bot, msg_update("/post AI news", USER))
    assert "admins" in session.sent_texts(USER)[-1]


async def test_post_draft_and_publish_flow(service, bot, session):
    dp, _ = make_dp(service, bot)
    await feed(dp, bot, msg_update("/post AI agents in business", ADMIN))
    draft_msg = [c for c in session.calls if getattr(c, "reply_markup", None)][-1]
    assert draft_msg.text.startswith("Hello from Claude")

    user = User(id=ADMIN, is_bot=False, first_name="A")
    shown = Message(message_id=99, date=datetime.now(), chat=Chat(id=ADMIN, type="private"),
                    from_user=user, text=draft_msg.text)
    cb = CallbackQuery(id="cb1", from_user=user, chat_instance="x", message=shown,
                       data=DraftAction(action="publish", draft_id=1).pack())
    await feed(dp, bot, Update(update_id=10_000, callback_query=cb))
    assert session.sent_texts("@test_channel") == [draft_msg.text]
    assert service.storage.get_draft(1).status == "published"


async def test_schedule_command_registers_job(service, bot, session):
    dp, poster = make_dp(service, bot)
    await feed(dp, bot, msg_update("/schedule 09:30 Daily Python tip", ADMIN))
    assert "every day at 09:30" in session.sent_texts(ADMIN)[-1]
    assert poster.scheduler.get_job("autopost-1") is not None
    await feed(dp, bot, msg_update("/unschedule 1", ADMIN))
    assert poster.scheduler.get_job("autopost-1") is None
