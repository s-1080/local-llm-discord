from __future__ import annotations

import logging
import os
from pathlib import Path

from .bot import MemoryDiscordClient
from .config import Settings
from .db import MemoryDatabase
from .llm import OllamaClient
from .memory import MemoryManager


def main() -> None:
    _load_env_file(Path(".env"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    settings = Settings.from_env()
    if not settings.discord_token:
        raise SystemExit("DISCORD_TOKEN is required. Copy .env.example to .env and set the token.")

    db = MemoryDatabase(settings.database_path)
    db.initialize()

    llm = _build_llm(settings)
    memory = MemoryManager(
        db=db,
        short_term_limit=settings.short_term_limit,
        summary_after_messages=settings.summary_after_messages,
    )
    client = MemoryDiscordClient(settings=settings, db=db, memory=memory, llm=llm)
    client.run(settings.discord_token)


def _build_llm(settings: Settings) -> OllamaClient:
    if settings.llm_backend != "ollama":
        raise SystemExit(f"Unsupported LLM_BACKEND: {settings.llm_backend}")
    return OllamaClient(settings.ollama_base_url, settings.ollama_model, settings.ollama_num_ctx, settings.ollama_num_predict)


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


if __name__ == "__main__":
    main()

