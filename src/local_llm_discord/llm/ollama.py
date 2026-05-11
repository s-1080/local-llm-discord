from __future__ import annotations

import asyncio
import json
from urllib import request


class OllamaClient:
    def __init__(self, base_url: str, model: str, num_ctx: int | None = None, num_predict: int | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.num_ctx = num_ctx
        self.num_predict = num_predict

    async def generate(self, messages: list[dict[str, str]]) -> str:
        return await asyncio.to_thread(self._generate_sync, messages)

    def _generate_sync(self, messages: list[dict[str, str]]) -> str:
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,  # Qwen3 のThinkingモードを無効化
        }
        options: dict = {}
        if self.num_ctx is not None:
            options["num_ctx"] = self.num_ctx
        if self.num_predict is not None:
            options["num_predict"] = self.num_predict
        if options:
            payload["options"] = options
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with request.urlopen(req, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
        msg = data.get("message", {})
        # Qwen3 では content が空で thinking にだけ出力される場合がある
        content = msg.get("content", "") or msg.get("thinking", "")
        return str(content).strip()

