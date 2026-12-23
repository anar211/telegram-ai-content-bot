import pytest

from bot.llm import Claude, LLMError

from .conftest import ADMIN, FakeAnthropic


async def test_chat_keeps_history(service, fake_llm):
    await service.chat(5, "Hi")
    await service.chat(5, "And again")
    second = fake_llm.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[-1]["content"] == "And again"
    assert fake_llm.requests[0]["fallbacks"] == "default"


async def test_refusal_raises():
    llm = Claude("m", client=FakeAnthropic(stop_reason="refusal"))
    with pytest.raises(LLMError):
        await llm.complete("sys", [{"role": "user", "content": "x"}])


async def test_autopost_publishes_and_notifies(service, bot, session):
    await service.autopost(bot, schedule_id=3, topic="Python tips", author_id=ADMIN)
    assert session.sent_texts("@test_channel")[0].startswith("Hello from Claude")
    assert "published" in session.sent_texts(ADMIN)[0]


async def test_autopost_failure_is_reported(service, bot, session, fake_llm):
    fake_llm.stop_reason = "refusal"
    await service.autopost(bot, schedule_id=4, topic="x", author_id=ADMIN)
    assert session.sent_texts("@test_channel") == []
    assert "failed" in session.sent_texts(ADMIN)[0]
