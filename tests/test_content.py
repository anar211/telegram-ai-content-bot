import pytest

from bot.content import parse_schedule_args, post_prompt, split_message
from bot.ratelimit import RateLimiter
from bot.storage import Storage


def test_parse_schedule_args():
    assert parse_schedule_args("9:05 Python tips") == ("09:05", "Python tips")
    for bad in ["", "25:00 x", "09:5 topic", "09:30", "noon topic"]:
        with pytest.raises(ValueError):
            parse_schedule_args(bad)


def test_split_message_respects_limit_and_paragraphs():
    text = "\n\n".join(["a" * 300] * 20)
    parts = split_message(text, limit=1000)
    assert all(len(p) <= 1000 for p in parts)
    assert "".join(parts).replace("\n", "") == text.replace("\n", "")
    assert split_message("short") == ["short"]


def test_post_prompt_mentions_topic():
    assert "AI agents" in post_prompt("AI agents")[0]["content"]


def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(2, window_s=60, clock=lambda: now[0])
    assert rl.allow(1) and rl.allow(1) and not rl.allow(1)
    assert rl.allow(2)
    now[0] = 61
    assert rl.allow(1)


def test_history_starts_with_user_and_is_trimmed():
    s = Storage(":memory:")
    for i in range(6):
        s.add_message(7, "user", f"q{i}")
        s.add_message(7, "assistant", f"a{i}")
    h = s.history(7, turns=2)
    assert [m["content"] for m in h] == ["q4", "a4", "q5", "a5"]
    s.clear_history(7)
    assert s.history(7, 5) == []


def test_schedules_crud():
    s = Storage(":memory:")
    sid = s.add_schedule(1, "09:00", "tips")
    assert [x.topic for x in s.schedules()] == ["tips"]
    assert s.remove_schedule(sid) and not s.remove_schedule(sid)
    assert s.schedules() == []
