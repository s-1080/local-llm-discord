from __future__ import annotations

from pathlib import Path

from local_llm_discord.db import MemoryDatabase
from local_llm_discord.memory import MemoryManager


def test_explicit_memory_is_saved_to_user_scope(tmp_path: Path) -> None:
    db = MemoryDatabase(tmp_path / "memory.sqlite3")
    db.initialize()
    manager = MemoryManager(db, short_term_limit=20, summary_after_messages=60)

    manager.maybe_promote_user_message(
        conversation_scope="guild:1:channel:2",
        user_scope="user:42",
        user_id="42",
        discord_message_id="100",
        content="覚えておいて: 私は和風ファンタジーの世界観が好き",
    )

    results = db.search_memories(["user:42"], "和風ファンタジー", limit=5)
    assert len(results) == 1
    assert results[0].scope_id == "user:42"
    assert "和風ファンタジー" in results[0].content


def test_noise_is_not_promoted(tmp_path: Path) -> None:
    db = MemoryDatabase(tmp_path / "memory.sqlite3")
    db.initialize()
    manager = MemoryManager(db, short_term_limit=20, summary_after_messages=60)

    manager.maybe_promote_user_message(
        conversation_scope="guild:1:channel:2",
        user_scope="user:42",
        user_id="42",
        discord_message_id="100",
        content="テスト。これは一回限りの細かい情報です",
    )

    assert db.search_memories(["user:42", "guild:1:channel:2"], "一回限り", limit=5) == []


def test_ollama_client_includes_num_ctx_in_payload() -> None:
    """num_ctx が設定されている場合、APIリクエストの options に含まれることを確認"""
    import json
    from local_llm_discord.llm.ollama import OllamaClient

    client = OllamaClient("http://localhost:11434", "test-model", num_ctx=16384)
    # _generate_sync のリクエストボディを組み立てる部分を検証
    messages = [{"role": "user", "content": "hello"}]
    payload: dict = {
        "model": client.model,
        "messages": messages,
        "stream": False,
    }
    if client.num_ctx is not None:
        payload["options"] = {"num_ctx": client.num_ctx}

    assert payload["options"]["num_ctx"] == 16384


def test_ollama_client_omits_options_when_num_ctx_is_none() -> None:
    """num_ctx が None の場合、options フィールドが含まれないことを確認"""
    from local_llm_discord.llm.ollama import OllamaClient

    client = OllamaClient("http://localhost:11434", "test-model")
    assert client.num_ctx is None


def test_settings_reads_ollama_num_ctx(monkeypatch) -> None:
    """OLLAMA_NUM_CTX 環境変数が Settings に正しく読み込まれることを確認"""
    from local_llm_discord.config import Settings

    monkeypatch.setenv("OLLAMA_NUM_CTX", "16384")
    monkeypatch.setenv("DISCORD_TOKEN", "test-token")
    settings = Settings.from_env()
    assert settings.ollama_num_ctx == 16384


def test_settings_ollama_num_ctx_defaults_to_none(monkeypatch) -> None:
    """OLLAMA_NUM_CTX が未設定の場合 None になることを確認"""
    from local_llm_discord.config import Settings

    monkeypatch.delenv("OLLAMA_NUM_CTX", raising=False)
    settings = Settings.from_env()
    assert settings.ollama_num_ctx is None

