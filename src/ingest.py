"""
PDFを読み込み、チャンク分割してChromaDBに保存する。
実行: python src/ingest.py
再構築: python src/ingest.py --rebuild
"""
import argparse
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

PDF_DIR = Path(__file__).parent.parent / "data" / "pdfs"
CHROMA_DIR = Path(__file__).parent.parent / "data" / "chroma_db"

CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", 800))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", 100))

EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load_and_split(pdf_path: Path) -> list:
    loader = PyPDFLoader(str(pdf_path))
    pages = loader.load()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", "。", "、", " ", ""],
    )
    return splitter.split_documents(pages)


def build_vectorstore(docs: list) -> Chroma:
    embeddings = FastEmbedEmbeddings(model_name=EMBED_MODEL)
    vectorstore = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        persist_directory=str(CHROMA_DIR),
    )
    return vectorstore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true", help="既存のDBを削除して再構築する")
    args = parser.parse_args()

    if args.rebuild and CHROMA_DIR.exists():
        print(f"既存のDBを削除中: {CHROMA_DIR}")
        shutil.rmtree(CHROMA_DIR)

    pdfs = list(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        print("data/pdfs/ にPDFファイルが見つかりません")
        return

    all_docs = []
    for pdf in pdfs:
        print(f"読み込み中: {pdf.name}")
        docs = load_and_split(pdf)
        print(f"  → {len(docs)} チャンク")
        all_docs.extend(docs)

    print(f"\nベクトルDB構築中... (合計 {len(all_docs)} チャンク)")
    print(f"埋め込みモデル: {EMBED_MODEL}")
    print("(初回はモデルのダウンロードがあるため数分かかります)")

    build_vectorstore(all_docs)
    print(f"\n完了: {CHROMA_DIR}")


if __name__ == "__main__":
    main()
