# local-llm-discord

Discord をフロントエンドにして、ローカル LLM に短期記憶・長期記憶を持たせるための最小実装です。

## 現在の実装範囲

Phase 1:
- Discord Bot で DM とサーバーメッセージを受信
- SQLite に会話ログを永続保存
- 直近 `SHORT_TERM_LIMIT` 件を LLM コンテキストへ投入
- Ollama を初期バックエンドとして利用

Phase 2 の一部:
- 「覚えておいて」「好き」「設定」「キャラ」などを検出して長期記憶へ昇格
- SQLite の `LIKE` ベースで記憶検索
- 一定件数ごとの会話要約保存
- 個人メモリ `user:{discord_user_id}` と会話スコープを分離

未実装:
- 埋め込み検索
- ベクトル DB
- キャラ別プロファイル
- 高精度な記憶抽出用 LLM 判定

## セットアップ

```powershell
cd C:\Users\sawak_ic9p38p\myprojects\local-llm-discord
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
Copy-Item .env.example .env
```

`.env` を編集します。

```env
DISCORD_TOKEN=Discord Bot Token
LLM_BACKEND=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
DATABASE_PATH=data/memory.sqlite3
SHORT_TERM_LIMIT=20
SUMMARY_AFTER_MESSAGES=60
```

Ollama 側でモデルを用意します。

```powershell
ollama pull llama3.1:8b
ollama serve
```

起動:

```powershell
python -m local_llm_discord.main
```

## Discord の動作

- DM は常に応答します。
- サーバーでは、`ALLOWED_CHANNEL_IDS` が空なら Bot へのメンション時だけ応答します。
- `ALLOWED_CHANNEL_IDS` にチャンネル ID を指定すると、そのチャンネルでは通常発言にも応答します。
- `ALLOWED_GUILD_IDS` を指定すると、対象サーバーを制限できます。

スコープ:
- DM: `dm:{user_id}`
- サーバーチャンネル: `guild:{guild_id}:channel:{channel_id}`
- スレッド: `guild:{guild_id}:channel:{parent_channel_id}:thread:{thread_id}`
- 個人メモリ: `user:{user_id}`

## 記憶昇格ルール

長期記憶に入りやすいもの:
- `覚えておいて`、`記憶して`、`メモして` など明示された内容
- 好き、嫌い、苦手、好み、推しなどのユーザー嗜好
- キャラ、設定、世界観、作品、プロジェクトなど創作・継続作業の情報

長期記憶に入れにくいもの:
- 雑談の一時的な話題
- ノイズの多い発言
- 一回限りの細かい情報
- `テスト`、`なんでもない`、`気にしないで` を含む発言

## LLM バックエンド差し替え

`src/local_llm_discord/llm/base.py` の `LLMClient` プロトコルに合わせて `generate()` を実装すれば差し替えできます。

現在の実装:
- `src/local_llm_discord/llm/ollama.py`

差し替え時は `src/local_llm_discord/main.py` の `_build_llm()` に分岐を追加します。

## DB

SQLite ファイルは標準で `data/memory.sqlite3` に作られます。

主なテーブル:
- `messages`: 全会話ログ
- `memories`: 長期記憶
- `summaries`: 会話要約
- `memory_fts`: 将来用の全文検索インデックス

## テスト

```powershell
pytest
```
