# 開発サマリー — 簿記RAGアプリ Day 2

**日付:** 2026-05-01

---

## 本日の変更サマリー

### `src/ingest.py`
- `CHUNK_SIZE` を `500` → `800` に変更し、`.env` から `os.environ.get("CHUNK_SIZE", 800)` で読むよう変更
- `CHUNK_OVERLAP` を `50` → `100` に変更し、同様に `.env` から読むよう変更
- `EMBED_MODEL` を定数変数として切り出し（`"sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"`）
- `argparse` で `--rebuild` フラグを追加 — 既存の `CHROMA_DIR` を `shutil.rmtree()` で削除してからDB再構築する処理を追加

### `src/rag.py`
- `FETCH_K = 20`、`MMR_LAMBDA = 0.7` 定数を追加
- `retrieve()` の検索メソッドを `similarity_search` → `max_marginal_relevance_search(k=TOP_K, fetch_k=FETCH_K, lambda_mult=MMR_LAMBDA)` に変更（MMR検索導入）
- `retrieve()` 内でチャンクのフォーマットを変更 — `doc.metadata["page"]+1`（ページ番号）と `Path(doc.metadata["source"]).stem`（ファイル名）を抽出し、`[参考{i} / p.{page} / {source}]` 形式でヘッダーを付与
- `answer()` を `langchain-anthropic` → `anthropic` SDK直呼び出しに変更（`anthropic.Anthropic(api_key=...)` → `client.messages.create()`）
- `answer()` のシステムプロンプトに `[参考X / p.Y]` 形式での出典明記指示を追加
- `answer()` のシステムメッセージに `"cache_control": {"type": "ephemeral"}` を追加（プロンプトキャッシュ有効化）
- `ask(question, vectorstore)` 関数を新規追加（`retrieve` + `answer` のラッパー）

### `src/app.py`
- `linkify(text: str) -> str` 関数を新規追加 — 正規表現で生URLを `[url](url)` 形式のMarkdownリンクに変換、末尾の句読点を除外する処理付き
- アシスタントメッセージの表示箇所すべてに `linkify()` を適用（チャット表示・履歴詳細表示）
- `st.session_state.selected_history_idx` を追加 — サイドバーの履歴ボタン押下時にインデックスを保持
- サイドバーの履歴ボタンクリック時に `selected_history_idx` をセットして `st.rerun()` する処理を追加
- メインエリアに `selected_history_idx is not None` の分岐を追加 — 選択中の過去履歴を `st.subheader` + `st.chat_message` で単体表示
- `sources_md` のパース処理を追加 — `context` を `\n\n` で分割し `[参考` で始まる行をヘッダー/本文に分けて `---` 区切りのMarkdownに整形

### `.env`
- `CHUNK_SIZE=800` を追加
- `CHUNK_OVERLAP=100` を追加

### 実行コマンド
- `python src/ingest.py --rebuild` — チャンク設定変更後にDBを全削除・再構築
