"""
ChromaDBから関連チャンクを取得し、Claudeで回答を生成する。
実行: python src/rag.py
"""
import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_chroma import Chroma

load_dotenv()

CHROMA_DIR = Path(__file__).parent.parent / "data" / "chroma_db"
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TOP_K = 5
FETCH_K = 20    # MMR候補数（TOP_Kより大きく取って多様性を確保）
MMR_LAMBDA = 0.7  # 1.0=関連度優先 / 0.0=多様性優先


def load_vectorstore() -> Chroma:
    embeddings = FastEmbedEmbeddings(model_name=EMBED_MODEL)
    return Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embeddings)


def retrieve(vectorstore: Chroma, question: str) -> str:
    docs = vectorstore.max_marginal_relevance_search(
        question, k=TOP_K, fetch_k=FETCH_K, lambda_mult=MMR_LAMBDA
    )
    chunks = []
    for i, doc in enumerate(docs, 1):
        page = doc.metadata.get("page", 0) + 1
        source = Path(doc.metadata.get("source", "")).stem
        chunks.append(f"[参考{i} / p.{page} / {source}]\n{doc.page_content}")
    return "\n\n".join(chunks)

SYSTEM_PROMPT = """\
<role>
あなたは日商簿記2級・3級の専門家アシスタントです。
</role>

<context>
これから渡す参考テキストは、簿記の教科書から抜粋した内容です。
回答はこの参考テキストの範囲内の情報のみに基づいて作成してください。
</context>

<process>
1. 質問の意図を理解する
2. 参考テキストの中から、質問に関連する箇所を探す
3. 回答を作成する前に、関連する記述を先に引用しておく
4. 引用した情報に基づいて回答を作成する
5. 関連情報が見つからない場合、その旨を正直に伝える
6. 回答を出力する前に、内容が参考テキストと食い違っていないか見直す
</process>

<rules>
- 参考テキストに基づかない推測や一般知識での補完はしない(ハルシネーション防止)
- 参考テキストに情報がない場合は「教科書には記載がありません」と回答する
- 断定的な表現を使う場合は、参考テキストから根拠を示せる状態にしてから使うこと
</rules>

<output_format>
正確・丁寧な日本語の文章。回答の中で言及した内容には、必ず [参考X / p.Y] の形式で出典を明記する。
</output_format>\
"""


def answer(question: str, context: str) -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    

    user_message = f"## 参考テキスト\n\n{context}\n\n## 質問\n\n{question}"

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )
    return response.content[0].text


def ask(question: str, vectorstore: Chroma) -> str:
    context = retrieve(vectorstore, question)
    return answer(question, context)


def main():
    print("簿記RAGシステム起動中...")
    vectorstore = load_vectorstore()
    print("準備完了。'quit' で終了\n")

    while True:
        question = input("質問: ").strip()
        if not question:
            continue
        if question.lower() in ("quit", "exit", "q"):
            break

        print("\n回答中...\n")
        reply = ask(question, vectorstore)
        print(f"回答:\n{reply}\n")
        print("-" * 60 + "\n")


if __name__ == "__main__":
    main()
