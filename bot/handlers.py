"""Telegram handlers (aiogram 3 router)."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.filters.callback_data import CallbackData
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .content import parse_schedule_args, split_message
from .llm import LLMError
from .ratelimit import RateLimiter
from .scheduler import AutoPoster
from .services import ContentService

log = logging.getLogger(__name__)

HELP = """🤖 I'm an AI assistant powered by Claude.

Just write to me and I'll answer, remembering our recent conversation.

Commands:
/reset — forget our conversation
/plan <niche> — 7-day content plan for a channel

For channel admins:
/post <topic> — write a post draft (publish after your approval)
/schedule HH:MM <topic> — publish a fresh post on this topic every day
/schedules — list daily autoposts
/unschedule <id> — stop an autopost"""


class DraftAction(CallbackData, prefix="draft"):
    action: str      # publish | regen | cancel
    draft_id: int


def draft_keyboard(draft_id: int):
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Publish", callback_data=DraftAction(action="publish", draft_id=draft_id))
    kb.button(text="🔄 Rewrite", callback_data=DraftAction(action="regen", draft_id=draft_id))
    kb.button(text="✖️ Cancel", callback_data=DraftAction(action="cancel", draft_id=draft_id))
    kb.adjust(3)
    return kb.as_markup()


def build_router(service: ContentService, poster: AutoPoster, limiter: RateLimiter) -> Router:
    router = Router()

    async def reply_long(message: Message, text: str) -> None:
        for part in split_message(text):
            await message.answer(part)

    async def admin_only(message: Message) -> bool:
        if not service.is_admin(message.from_user.id):
            await message.answer("This command is for channel admins.")
            return False
        return True

    @router.message(CommandStart())
    @router.message(Command("help"))
    async def start(message: Message):
        await message.answer(HELP)

    @router.message(Command("reset"))
    async def reset(message: Message):
        service.storage.clear_history(message.from_user.id)
        await message.answer("Done, I've forgotten our conversation. 🧹")

    @router.message(Command("plan"))
    async def plan(message: Message, command: CommandObject, bot: Bot):
        if not command.args:
            await message.answer("Tell me the niche, e.g. /plan Python for beginners")
            return
        await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        try:
            await reply_long(message, await service.content_plan(command.args))
        except LLMError as exc:
            await message.answer(f"⚠️ {exc}")

    @router.message(Command("post"))
    async def post(message: Message, command: CommandObject, bot: Bot):
        if not await admin_only(message):
            return
        if not command.args:
            await message.answer("Give me a topic, e.g. /post 5 habits of productive developers")
            return
        await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        try:
            draft_id, text = await service.draft_post(message.from_user.id, command.args)
        except LLMError as exc:
            await message.answer(f"⚠️ {exc}")
            return
        await message.answer(text, reply_markup=draft_keyboard(draft_id))

    @router.callback_query(DraftAction.filter())
    async def on_draft(query: CallbackQuery, callback_data: DraftAction, bot: Bot):
        if not service.is_admin(query.from_user.id):
            await query.answer("Admins only.", show_alert=True)
            return
        draft = service.storage.get_draft(callback_data.draft_id)
        if draft is None or draft.status != "draft":
            await query.answer("This draft is no longer active.")
            return
        if callback_data.action == "publish":
            await bot.send_message(service.settings.channel_id, draft.text)
            service.storage.set_draft_status(draft.id, "published")
            await query.message.edit_reply_markup(reply_markup=None)
            await query.answer("Published ✅")
        elif callback_data.action == "cancel":
            service.storage.set_draft_status(draft.id, "cancelled")
            await query.message.edit_reply_markup(reply_markup=None)
            await query.answer("Cancelled")
        else:
            await query.answer("Rewriting…")
            service.storage.set_draft_status(draft.id, "replaced")
            try:
                new_id, text = await service.draft_post(query.from_user.id, draft.topic)
            except LLMError as exc:
                await query.message.answer(f"⚠️ {exc}")
                return
            await query.message.edit_reply_markup(reply_markup=None)
            await query.message.answer(text, reply_markup=draft_keyboard(new_id))

    @router.message(Command("schedule"))
    async def schedule(message: Message, command: CommandObject):
        if not await admin_only(message):
            return
        try:
            hhmm, topic = parse_schedule_args(command.args)
        except ValueError as exc:
            await message.answer(str(exc))
            return
        sid = service.storage.add_schedule(message.from_user.id, hhmm, topic)
        poster.add(sid, hhmm, topic, message.from_user.id)
        await message.answer(f"🗓 Autopost #{sid}: every day at {hhmm} "
                             f"({service.settings.timezone}) about “{topic}”.")

    @router.message(Command("schedules"))
    async def schedules(message: Message):
        if not await admin_only(message):
            return
        items = service.storage.schedules()
        if not items:
            await message.answer("No autoposts yet. Add one with /schedule HH:MM topic")
            return
        await message.answer("\n".join(f"#{s.id} · {s.hhmm} · {s.topic}" for s in items))

    @router.message(Command("unschedule"))
    async def unschedule(message: Message, command: CommandObject):
        if not await admin_only(message):
            return
        if not (command.args or "").strip().isdigit():
            await message.answer("Format: /unschedule <id> (see /schedules)")
            return
        sid = int(command.args.strip())
        if service.storage.remove_schedule(sid):
            poster.remove(sid)
            await message.answer(f"Autopost #{sid} stopped.")
        else:
            await message.answer(f"No active autopost #{sid}.")

    @router.message(F.text & ~F.text.startswith("/"))
    async def chat(message: Message, bot: Bot):
        if not limiter.allow(message.from_user.id):
            await message.answer("You're sending messages too fast — give me a minute. ⏳")
            return
        await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        try:
            await reply_long(message, await service.chat(message.from_user.id, message.text))
        except LLMError as exc:
            await message.answer(f"⚠️ {exc}")
        except Exception:
            log.exception("chat failed")
            await message.answer("Something went wrong, please try again later.")

    return router
