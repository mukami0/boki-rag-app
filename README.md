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

## プロンプト改善の取り組み

回答品質の改善に向けて、`rag.py`のsystem_promptを単一の文字列からXMLタグによる構造化プロンプトに変更し、[RAGAS](https://github.com/explodinggradients/ragas)を用いて効果を定量検証した。

**変更内容**

system_promptを役割・参考情報・処理手順・ルール・出力形式に分離。

```
<role>          役割定義
<context>       参考テキストの扱い方
<process>       回答生成の手順
<rules>         常に守るべきルール(ハルシネーション防止・出典明記など)
<output_format> 出力形式
```

**検証結果(RAGAS 4指標、同一10問で比較)**

| メトリクス | 変更前 | 変更後 | 差分 |
|---|---|---|---|
| Faithfulness(忠実性) | 0.7494 | 0.8745 | +0.1251 |
| Answer Relevancy(関連性) | 0.5202 | 0.4530 | -0.0672 |
| Context Precision(検索精度) | 0.4672 | 0.4644 | 変化なし |
| Context Recall(検索網羅性) | 0.4917 | 0.4917 | 変化なし |

構造化によりハルシネーションが抑制され忠実性は向上した一方、一部の比較質問(例:「AとBの違いは」)で検索側の弱点が回答の欠落として表面化し、関連性が一時的に低下するケースを確認した。検索(retrieve)は今回変更していないため、Context系の指標は不変。

詳細な分析は [`results/summary.md`](./results/summary.md) を参照。

## プロンプトの重複・統合(Day2)

構造化後もパッチ運用を繰り返すと、同じ内容のルールが複数箇所に重複して肥大化しうる。この課題を実際に再現し、棚卸し・統合による改善効果を検証した。

**手順**

1. 「正しさを上げる目的の定義」を複数回に分けて継ぎ足した想定の"肥大化版"プロンプトを作成
2. 各行を目的でタグ付けし、重複箇所を洗い出す
3. 完全に同じ内容は1箇所に統合、条件や役割が異なるものは意図的に残す、という基準で"統合版"を作成
4. RAGASで肥大化版・統合版それぞれのスコアを比較

**検証結果**

| メトリクス | 肥大化版 | 統合版 | 差分 |
|---|---|---|---|
| Faithfulness(忠実性) | 0.8544 | 0.8876 | +0.0332 |
| Answer Relevancy(関連性) | 0.5013 | 0.4895 | -0.0118 |
| Context Precision(検索精度) | 0.4672 | 0.4672 | 変化なし |
| Context Recall(検索網羅性) | 0.4917 | 0.4417 | -0.0500(下記参照) |

プロンプトの文字数を約22%削減しても、品質は落ちるどころかfaithfulnessはむしろ向上した。なお、検索ロジックを変更していないにもかかわらずContext Recallが変動しており、RAGASのLLM-as-judge自体に実行ごとのブレがあることも確認した。

詳細な分析は [`results/day2_summary.md`](./results/day2_summary.md) を参照。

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
