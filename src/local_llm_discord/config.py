from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _csv_ints(value: str | None) -> set[int]:
    if not value:
        return set()
    return {int(item.strip()) for item in value.split(",") if item.strip()}


@dataclass(frozen=True)
class Settings:
    discord_token: str
    llm_backend: str
    ollama_base_url: str
    ollama_model: str
    ollama_num_ctx: int | None
    ollama_num_predict: int | None
    database_path: Path
    bot_command_prefix: str
    allowed_guild_ids: set[int]
    allowed_channel_ids: set[int]
    short_term_limit: int
    summary_after_messages: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            discord_token=os.environ.get("DISCORD_TOKEN", ""),
            llm_backend=os.environ.get("LLM_BACKEND", "ollama"),
            ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            ollama_model=os.environ.get("OLLAMA_MODEL", "llama3.1:8b"),
            ollama_num_ctx=int(v) if (v := os.environ.get("OLLAMA_NUM_CTX")) else None,
            ollama_num_predict=int(v2) if (v2 := os.environ.get("OLLAMA_NUM_PREDICT")) else -1,
            database_path=Path(os.environ.get("DATABASE_PATH", "data/memory.sqlite3")),
            bot_command_prefix=os.environ.get("BOT_COMMAND_PREFIX", "!"),
            allowed_guild_ids=_csv_ints(os.environ.get("ALLOWED_GUILD_IDS")),
            allowed_channel_ids=_csv_ints(os.environ.get("ALLOWED_CHANNEL_IDS")),
            short_term_limit=int(os.environ.get("SHORT_TERM_LIMIT", "20")),
            summary_after_messages=int(os.environ.get("SUMMARY_AFTER_MESSAGES", "60")),
        )

