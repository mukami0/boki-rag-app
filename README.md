# 簿記RAGアプリ

日商簿記2級・3級の教科書PDFを知識ソースとして、自然言語で質問すると教科書の内容をもとに回答するRAGアプリ。

## RAGの仕組み

```
PDFテキスト → チャンク分割 → ベクトルDB保存
質問 → 類似チャンク検索（MMR） → Claude APIで回答生成
```

## ディレクトリ構成

```
boki-rag-app/
├── data/
│   ├── pdfs/          # 教科書PDF（3冊）
│   ├── chroma_db/     # ベクトルDB（自動生成）
│   └── history.json   # 質問履歴（自動生成）
├── src/
│   ├── ingest.py      # PDF取り込み・ベクトルDB構築
│   ├── rag.py         # 検索・回答生成
│   └── app.py         # Streamlit WebUI
├── .env.example
└── requirements.txt
```

## セットアップ

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# .env に ANTHROPIC_API_KEY を設定
```

## 使い方

**1. ベクトルDBを構築する（初回・PDF追加時）**

```bash
python src/ingest.py
# 再構築する場合
python src/ingest.py --rebuild
```

**2. WebUIを起動する**

```bash
.venv/bin/streamlit run src/app.py
```

**3. CLIで使う**

```bash
python src/rag.py
```

## 主な機能

| 機能 | 内容 |
|------|------|
| PDF取り込み | 複数PDF対応・チャンク分割（800文字 / オーバーラップ100文字） |
| 類似検索 | MMR検索で多様性を確保しながら上位5チャンクを取得 |
| 出典明記 | 回答に `[参考X / p.Y]` 形式でページ番号を付与 |
| プロンプトキャッシュ | Anthropic API のキャッシュ機能でコスト削減 |
| 質問履歴 | サイドバーに過去の質問を一覧表示・永続化 |

## 使用技術

| ライブラリ | 用途 |
|-----------|------|
| LangChain | RAGパイプライン |
| ChromaDB | ベクトルDB |
| FastEmbed | 日本語対応埋め込みモデル（torch不要） |
| Claude API | 回答生成 |
| Streamlit | WebUI |

## 対象教材

- 日商簿記3級 教科書
- 日商簿記2級 商業簿記 教科書
- 日商簿記2級 工業簿記 教科書
