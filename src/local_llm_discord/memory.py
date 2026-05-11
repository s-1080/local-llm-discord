from __future__ import annotations

from dataclasses import dataclass

from .db import MemoryDatabase
from .llm.base import LLMClient
from .prompts import SUMMARY_PROMPT, SYSTEM_PROMPT
from .schema import ChatMessage, Memory


EXPLICIT_MEMORY_MARKERS = (
    "覚えておいて",
    "覚えといて",
    "記憶して",
    "メモして",
    "忘れないで",
)

PREFERENCE_MARKERS = (
    "好き",
    "嫌い",
    "苦手",
    "好み",
    "推し",
)

CREATIVE_MARKERS = (
    "キャラ",
    "キャラクター",
    "設定",
    "世界観",
    "作品",
    "小説",
    "プロジェクト",
)

NOISE_MARKERS = (
    "なんでもない",
    "気にしないで",
    "テスト",
)


@dataclass(frozen=True)
class PromptBundle:
    messages: list[dict[str, str]]
    recalled_memories: list[Memory]
    latest_summary: str | None


class MemoryManager:
    def __init__(self, db: MemoryDatabase, short_term_limit: int, summary_after_messages: int) -> None:
        self.db = db
        self.short_term_limit = short_term_limit
        self.summary_after_messages = summary_after_messages

    def build_prompt(
        self,
        *,
        conversation_scope: str,
        user_scope: str,
        user_message: str,
    ) -> PromptBundle:
        recent = self.db.recent_messages(conversation_scope, self.short_term_limit)
        summary = self.db.latest_summary(conversation_scope)
        memories = self.db.search_memories([conversation_scope, user_scope], user_message, limit=8)

        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        if summary:
            messages.append({"role": "system", "content": f"会話要約:\n{summary}"})
        if memories:
            memory_text = "\n".join(
                f"- [{memory.kind}] {memory.content}" for memory in memories
            )
            messages.append({"role": "system", "content": f"関連記憶:\n{memory_text}"})

        # 最新のユーザーメッセージは末尾で別途追加するため、履歴から除外する
        if recent and recent[-1].role == "user" and recent[-1].content == user_message:
            recent = recent[:-1]

        for item in recent:
            role = "assistant" if item.role == "assistant" else "user"
            if role == "user":
                messages.append({"role": role, "content": f"{item.user_name}: {item.content}"})
            else:
                messages.append({"role": role, "content": item.content})

        messages.append({"role": "user", "content": user_message})
        return PromptBundle(messages=messages, recalled_memories=memories, latest_summary=summary)

    async def maybe_summarize(self, scope_id: str, llm: LLMClient) -> None:
        count = self.db.message_count(scope_id)
        if count == 0 or count % self.summary_after_messages != 0:
            return
        recent = self.db.recent_messages(scope_id, self.summary_after_messages)
        transcript = "\n".join(f"{msg.user_name}({msg.role}): {msg.content}" for msg in recent)
        summary = await llm.generate(
            [
                {"role": "system", "content": SUMMARY_PROMPT},
                {"role": "user", "content": transcript},
            ]
        )
        self.db.add_summary(scope_id, summary.strip(), count)

    def maybe_promote_user_message(
        self,
        *,
        conversation_scope: str,
        user_scope: str,
        user_id: str,
        discord_message_id: str,
        content: str,
    ) -> None:
        candidate = content.strip()
        if not self._is_promotable(candidate):
            return

        kind = self._classify(candidate)
        target_scope = user_scope if kind in {"explicit", "preference"} else conversation_scope
        importance = 5 if kind == "explicit" else 3
        self.db.add_memory(
            scope_id=target_scope,
            user_id=user_id,
            kind=kind,
            content=self._clean_explicit_marker(candidate),
            importance=importance,
            source_message_id=discord_message_id,
        )

    @staticmethod
    def _is_promotable(content: str) -> bool:
        if len(content) < 8:
            return False
        if any(marker in content for marker in NOISE_MARKERS):
            return False
        return any(marker in content for marker in EXPLICIT_MEMORY_MARKERS + PREFERENCE_MARKERS + CREATIVE_MARKERS)

    @staticmethod
    def _classify(content: str) -> str:
        if any(marker in content for marker in EXPLICIT_MEMORY_MARKERS):
            return "explicit"
        if any(marker in content for marker in PREFERENCE_MARKERS):
            return "preference"
        if any(marker in content for marker in CREATIVE_MARKERS):
            return "creative"
        return "note"

    @staticmethod
    def _clean_explicit_marker(content: str) -> str:
        cleaned = content
        for marker in EXPLICIT_MEMORY_MARKERS:
            cleaned = cleaned.replace(marker, "")
        return cleaned.lstrip(" :：、。").strip()

