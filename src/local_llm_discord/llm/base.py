from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):
    async def generate(self, messages: list[dict[str, str]]) -> str:
        """Generate a response from chat-style messages."""

