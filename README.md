# 🤖 Telegram AI Content Bot

> A Telegram bot powered by Claude: an AI assistant with conversation memory, plus a content tool for channel admins that writes posts, publishes them after approval and autoposts on a daily schedule.
>
> *Telegram-бот на Claude: AI-ассистент с памятью диалога, генерация постов для канала с кнопками «Опубликовать / Переписать», контент-план на неделю и ежедневный автопостинг по расписанию.*

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white)
![Claude API](https://img.shields.io/badge/Claude_API-async-D97757)
![APScheduler](https://img.shields.io/badge/APScheduler-cron-6C757D)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest--asyncio-0A9EDC)

## Features

| For everyone | For channel admins |
|---|---|
| Chat with Claude; the bot remembers the last 10 exchanges per user | `/post <topic>` writes a post draft with **Publish / Rewrite / Cancel** buttons |
| `/plan <niche>` builds a 7-day content plan | `/schedule 09:30 <topic>` publishes a fresh post every day at that time |
| `/reset` clears the conversation | `/schedules`, `/unschedule <id>` manage autoposts |
| Long answers are split at paragraph boundaries to fit Telegram's 4096-character limit | Schedules survive restarts (stored in SQLite, restored on start) |

Also: per-user rate limiting, admin-only publishing, the author is notified when a scheduled post is published or fails, and a failed job never stops the scheduler.

## How it works

```mermaid
sequenceDiagram
    actor Admin
    participant Bot as Bot (aiogram)
    participant S as ContentService
    participant C as Claude API
    participant Ch as Telegram channel
    Admin->>Bot: /post AI agents in small business
    Bot->>S: draft_post(topic)
    S->>C: system prompt (SMM editor rules) + topic
    C-->>S: post text
    S-->>Bot: draft #12 saved
    Bot-->>Admin: draft + [Publish] [Rewrite] [Cancel]
    Admin->>Bot: taps Publish
    Bot->>Ch: send post
    Note over Bot,Ch: /schedule runs the same flow daily via APScheduler, without the approval step
```

| Path | Role |
|---|---|
| `bot/handlers.py` | aiogram 3 router: commands, chat, inline-button callbacks (`CallbackData`) |
| `bot/services.py` | Business logic with no Telegram objects: chat with memory, drafts, autopost job |
| `bot/content.py` | Prompts and pure helpers (schedule parsing, message splitting) |
| `bot/llm.py` | Async Claude client wrapper with refusal handling |
| `bot/scheduler.py` | Daily cron jobs (APScheduler), restored from the database |
| `bot/storage.py` | SQLite: chat history, drafts, schedules |
| `bot/ratelimit.py` | Sliding-window rate limiter |

## Quick start

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the token.
2. Add the bot to your channel as an administrator with permission to post.
3. Configure and run:

```bash
git clone https://github.com/anar211/telegram-ai-content-bot.git
cd telegram-ai-content-bot
cp .env.example .env        # fill in BOT_TOKEN, ADMIN_IDS, CHANNEL_ID
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python -m bot
```

Docker:

```bash
docker compose up -d --build   # reads .env; SQLite data lives in a named volume
```

### Configuration

| Variable | Example | Meaning |
|---|---|---|
| `BOT_TOKEN` | `123456:ABC...` | Token from @BotFather |
| `ADMIN_IDS` | `111,222` | Telegram user IDs allowed to post and schedule |
| `CHANNEL_ID` | `@my_channel` | Where posts are published |
| `TIMEZONE` | `Asia/Baku` | Time zone for schedules |
| `CLAUDE_MODEL` | `claude-opus-5-6` | Model ID |

The default model requires an organization with 30-day data retention; under zero data retention set `CLAUDE_MODEL=claude-opus-5-5`. Requests opt into server-side refusal fallbacks (`fallbacks="default"`).

## Tests

The tests drive the **real aiogram `Dispatcher`** with fake Telegram updates and a recording session, and use an async fake Claude client, so no tokens or network are needed:

```bash
pytest -q      # 15 tests
ruff check .
```

Covered: AI reply flow, rate limiting, admin-only commands, draft → Publish button → channel post, schedule/unschedule registering cron jobs, autopost success and failure notifications, history trimming, message splitting.

## Ideas for next steps

- Webhook mode for serverless hosting
- Images for posts (e.g. a generated cover) and media groups
- Per-channel tone-of-voice profiles learned from existing posts

## License

MIT
