"""修正後のOllamaClientで応答が返るか確認（UTF-8出力）"""
import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, "src")

from local_llm_discord.llm.ollama import OllamaClient

async def main():
    client = OllamaClient(
        "http://localhost:11434",
        "hf.co/Aratako/Qwen3-8B-ERP-v0.1-GGUF:Q4_K_M",
        num_ctx=16384,
    )
    response = await client.generate([
        {"role": "user", "content": "こんにちは！自己紹介してください。"}
    ])
    print("=== RESPONSE ===")
    print(response)
    print(f"\n=== LENGTH: {len(response)} chars ===")

asyncio.run(main())
