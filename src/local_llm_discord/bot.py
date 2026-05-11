from __future__ import annotations

import asyncio
import logging

import discord

from .config import Settings
from .db import MemoryDatabase
from .llm.base import LLMClient
from .memory import MemoryManager

LOGGER = logging.getLogger(__name__)
DISCORD_MESSAGE_LIMIT = 2000


class MemoryDiscordClient(discord.Client):
    def __init__(
        self,
        *,
        settings: Settings,
        db: MemoryDatabase,
        memory: MemoryManager,
        llm: LLMClient,
    ) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.settings = settings
        self.db = db
        self.memory = memory
        self.llm = llm

    async def on_ready(self) -> None:
        LOGGER.info("Logged in as %s", self.user)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return
        if not self._is_allowed(message):
            return
        if not self._should_respond(message):
            return

        conversation_scope = self._conversation_scope(message)
        user_scope = self._user_scope(message)
        user_content = self._normalize_user_content(message)
        if not user_content:
            return

        self.db.add_message(
            scope_id=conversation_scope,
            channel_id=str(message.channel.id),
            guild_id=str(message.guild.id) if message.guild else None,
            discord_message_id=str(message.id),
            role="user",
            user_id=str(message.author.id),
            user_name=message.author.display_name,
            content=user_content,
        )
        self.memory.maybe_promote_user_message(
            conversation_scope=conversation_scope,
            user_scope=user_scope,
            user_id=str(message.author.id),
            discord_message_id=str(message.id),
            content=user_content,
        )

        bundle = self.memory.build_prompt(
            conversation_scope=conversation_scope,
            user_scope=user_scope,
            user_message=user_content,
        )

        async with message.channel.typing():
            try:
                await self.memory.maybe_summarize(conversation_scope, self.llm)
                response = await self.llm.generate(bundle.messages)
                # 創作リクエストで短すぎる場合、自動で続きを生成して連結する
                if self._is_creative_request(user_content) and len(response) < 800:
                    response = await self._extend_creative(bundle.messages, response)
            except Exception:
                LOGGER.exception("Failed to generate response")
                await message.reply("ローカルLLMの応答生成に失敗しました。ログを確認してください。")
                return

        sent_messages = await self._reply_in_chunks(message, response or "応答が空でした。")
        if sent_messages:
            self.db.add_message(
                scope_id=conversation_scope,
                channel_id=str(message.channel.id),
                guild_id=str(message.guild.id) if message.guild else None,
                discord_message_id=str(sent_messages[0].id),
                role="assistant",
                user_id=str(self.user.id if self.user else "bot"),
                user_name=str(self.user.display_name if self.user else "assistant"),
                content=response,
            )

    def _is_allowed(self, message: discord.Message) -> bool:
        if message.guild and self.settings.allowed_guild_ids:
            if message.guild.id not in self.settings.allowed_guild_ids:
                return False
        if self.settings.allowed_channel_ids:
            return message.channel.id in self.settings.allowed_channel_ids
        return True

    def _should_respond(self, message: discord.Message) -> bool:
        if message.guild is None:
            return True
        if self.settings.allowed_channel_ids and message.channel.id in self.settings.allowed_channel_ids:
            return True
        return self.user in message.mentions if self.user else False

    def _normalize_user_content(self, message: discord.Message) -> str:
        content = message.clean_content.strip()
        if self.user:
            content = content.replace(f"@{self.user.display_name}", "").strip()
            content = content.replace(f"@{self.user.name}", "").strip()
        prefix = self.settings.bot_command_prefix
        if content.startswith(prefix):
            content = content[len(prefix) :].strip()
        return content

    @staticmethod
    def _conversation_scope(message: discord.Message) -> str:
        if message.guild is None:
            return f"dm:{message.author.id}"
        if isinstance(message.channel, discord.Thread):
            return f"guild:{message.guild.id}:channel:{message.channel.parent_id}:thread:{message.channel.id}"
        return f"guild:{message.guild.id}:channel:{message.channel.id}"

    @staticmethod
    def _user_scope(message: discord.Message) -> str:
        return f"user:{message.author.id}"

    _CREATIVE_KEYWORDS = ("書いて", "小説", "短編", "物語", "SS", "ストーリー", "創作", "シナリオ")

    @classmethod
    def _is_creative_request(cls, content: str) -> bool:
        return any(kw in content for kw in cls._CREATIVE_KEYWORDS)

    async def _extend_creative(
        self, original_messages: list[dict[str, str]], first_response: str
    ) -> str:
        """応答が短い場合、続きを生成して連結する（最大3回）"""
        combined = first_response
        messages = list(original_messages)
        for _ in range(3):
            messages.append({"role": "assistant", "content": combined})
            messages.append({"role": "user", "content": "続きを書いて。物語を最後まで完結させて。"})
            continuation = await self.llm.generate(messages)
            if not continuation:
                break
            combined += "\n\n" + continuation
            if len(combined) >= 800:
                break
            # 次のループ用にメッセージを巻き戻す
            messages = messages[:-2]
        return combined

    @staticmethod
    async def _reply_in_chunks(message: discord.Message, text: str) -> list[discord.Message]:
        chunks = _chunk_message(text)
        sent: list[discord.Message] = []
        for index, chunk in enumerate(chunks):
            if index == 0:
                sent.append(await message.reply(chunk))
            else:
                sent.append(await message.channel.send(chunk))
            await asyncio.sleep(0.2)
        return sent



def _chunk_message(text: str) -> list[str]:
    if len(text) <= DISCORD_MESSAGE_LIMIT:
        return [text]
    chunks: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        if len(current) + len(line) > DISCORD_MESSAGE_LIMIT:
            chunks.append(current.rstrip())
            current = ""
        while len(line) > DISCORD_MESSAGE_LIMIT:
            chunks.append(line[:DISCORD_MESSAGE_LIMIT])
            line = line[DISCORD_MESSAGE_LIMIT:]
        current += line
    if current:
        chunks.append(current.rstrip())
    return chunks

