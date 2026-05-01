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


def answer(question: str, context: str) -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    system_prompt = (
        "あなたは日商簿記の専門家アシスタントです。\n"
        "以下の参考テキストは簿記の教科書から抜粋したものです。\n"
        "参考テキストに基づいて、正確・丁寧に日本語で回答してください。\n"
        "回答内で参考テキストを引用した箇所には [参考X / p.Y] の形式で出典を明記してください。\n"
        "参考テキストに情報がない場合は「教科書には記載がありません」と答えてください。"
    )

    user_message = f"## 参考テキスト\n\n{context}\n\n## 質問\n\n{question}"

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=[
            {
                "type": "text",
                "text": system_prompt,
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
