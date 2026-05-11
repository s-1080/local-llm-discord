from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from .schema import ChatMessage, Memory


class MemoryDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

    def initialize(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope_id TEXT NOT NULL,
                channel_id TEXT NOT NULL,
                guild_id TEXT,
                discord_message_id TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL,
                user_id TEXT NOT NULL,
                user_name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_messages_scope_created
            ON messages(scope_id, created_at);

            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                importance INTEGER NOT NULL DEFAULT 1,
                source_message_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                content,
                kind,
                content='memories',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                INSERT INTO memory_fts(rowid, content, kind)
                VALUES (new.id, new.content, new.kind);
            END;

            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope_id TEXT NOT NULL,
                content TEXT NOT NULL,
                message_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def add_message(
        self,
        *,
        scope_id: str,
        channel_id: str,
        guild_id: str | None,
        discord_message_id: str,
        role: str,
        user_id: str,
        user_name: str,
        content: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR IGNORE INTO messages (
                scope_id, channel_id, guild_id, discord_message_id,
                role, user_id, user_name, content, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scope_id,
                channel_id,
                guild_id,
                discord_message_id,
                role,
                user_id,
                user_name,
                content,
                datetime.now(UTC).isoformat(),
            ),
        )
        self.connection.commit()

    def recent_messages(self, scope_id: str, limit: int) -> list[ChatMessage]:
        rows = self.connection.execute(
            """
            SELECT role, content, user_id, user_name, scope_id, created_at
            FROM messages
            WHERE scope_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (scope_id, limit),
        ).fetchall()
        return [
            ChatMessage(
                role=row["role"],
                content=row["content"],
                user_id=row["user_id"],
                user_name=row["user_name"],
                scope_id=row["scope_id"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in reversed(rows)
        ]

    def message_count(self, scope_id: str) -> int:
        row = self.connection.execute(
            "SELECT COUNT(*) AS count FROM messages WHERE scope_id = ?",
            (scope_id,),
        ).fetchone()
        return int(row["count"])

    def add_memory(
        self,
        *,
        scope_id: str,
        user_id: str,
        kind: str,
        content: str,
        importance: int,
        source_message_id: str | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO memories (
                scope_id, user_id, kind, content, importance, source_message_id, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scope_id,
                user_id,
                kind,
                content,
                importance,
                source_message_id,
                datetime.now(UTC).isoformat(),
            ),
        )
        self.connection.commit()

    def search_memories(self, scope_ids: list[str], query: str, limit: int = 5) -> list[Memory]:
        if not scope_ids:
            return []
        tokens = [token for token in query.split() if len(token) >= 2]
        if not tokens and len(query.strip()) >= 2:
            tokens = [query.strip()]
        if not tokens:
            return []

        scope_placeholders = ", ".join("?" for _ in scope_ids)
        like_clause = " OR ".join("m.content LIKE ?" for _ in tokens)
        rows = self.connection.execute(
            f"""
            SELECT m.id, m.scope_id, m.user_id, m.kind, m.content, m.importance, m.created_at
            FROM memories m
            WHERE m.scope_id IN ({scope_placeholders})
              AND ({like_clause})
            ORDER BY m.importance DESC, m.id DESC
            LIMIT ?
            """,
            (*scope_ids, *(f"%{token}%" for token in tokens), limit),
        ).fetchall()
        return [self._memory_from_row(row) for row in rows]

    def latest_summary(self, scope_id: str) -> str | None:
        row = self.connection.execute(
            """
            SELECT content FROM summaries
            WHERE scope_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (scope_id,),
        ).fetchone()
        return None if row is None else str(row["content"])

    def add_summary(self, scope_id: str, content: str, message_count: int) -> None:
        self.connection.execute(
            """
            INSERT INTO summaries(scope_id, content, message_count, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (scope_id, content, message_count, datetime.now(UTC).isoformat()),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    @staticmethod
    def _memory_from_row(row: sqlite3.Row) -> Memory:
        return Memory(
            id=int(row["id"]),
            scope_id=str(row["scope_id"]),
            user_id=str(row["user_id"]),
            kind=str(row["kind"]),
            content=str(row["content"]),
            importance=int(row["importance"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
