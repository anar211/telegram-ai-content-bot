"""Thin async wrapper around the Claude Messages API."""
from __future__ import annotations

from typing import Any

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(RuntimeError):
    pass


class Claude:
    def __init__(self, model: str, client: Any | None = None):
        if client is None:
            import anthropic

            client = anthropic.AsyncAnthropic()
        self.client, self.model = client, model

    async def complete(self, system: str, messages: list[dict[str, Any]], *,
                       effort: str = "low", max_tokens: int = 4000) -> str:
        response = await self.client.beta.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            output_config={"effort": effort},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise LLMError("The model declined this request.")
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        if not text.strip():
            raise LLMError(f"Empty reply (stop_reason={response.stop_reason}).")
        return text.strip()
