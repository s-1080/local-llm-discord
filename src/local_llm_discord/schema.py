from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str
    user_id: str
    user_name: str
    scope_id: str
    created_at: datetime


@dataclass(frozen=True)
class Memory:
    id: int
    scope_id: str
    user_id: str
    kind: str
    content: str
    importance: int
    created_at: datetime

