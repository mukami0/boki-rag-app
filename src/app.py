"""
簿記RAG Webアプリ
実行: streamlit run src/app.py
"""
import re
import warnings
warnings.filterwarnings("ignore")

import json
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from rag import load_vectorstore, retrieve, answer

load_dotenv()

HISTORY_FILE = Path(__file__).parent.parent / "data" / "history.json"


def load_history() -> list:
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return []


def save_history(history: list):
    HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")


def linkify(text: str) -> str:
    """テキスト中の生URLをMarkdownハイパーリンクに変換する。末尾の句読点は除外する。"""
    pattern = re.compile(r'https?://[\w\-._~:/?#\[\]@!$&\'()*+,;=%]+')

    def replace(m: re.Match) -> str:
        url = m.group(0).rstrip('.,;:!?)）。、」』')
        return f'[{url}]({url})'

    return pattern.sub(replace, text)


st.set_page_config(
    page_title="簿記2級・3級 AI問題集",
    page_icon="📒",
    layout="wide",
)


@st.cache_resource(show_spinner="ベクトルDBを読み込み中...")
def get_vectorstore():
    return load_vectorstore()


vectorstore = get_vectorstore()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "history" not in st.session_state:
    st.session_state.history = load_history()

if "selected_history_idx" not in st.session_state:
    st.session_state.selected_history_idx = None

# サイドバー：質問履歴
with st.sidebar:
    st.header("📋 質問履歴")

    if st.button("✏️ 新しいチャット", use_container_width=True):
        st.session_state.messages = []
        st.session_state.selected_history_idx = None
        st.rerun()

    if st.button("🗑️ 履歴を全削除", use_container_width=True):
        st.session_state.history = []
        st.session_state.selected_history_idx = None
        save_history([])
        st.rerun()

    st.divider()

    if not st.session_state.history:
        st.caption("まだ質問がありません")
    else:
        for i, item in enumerate(reversed(st.session_state.history)):
            idx = len(st.session_state.history) - 1 - i
            label = f"🕐 {item['timestamp']}\n{item['question'][:30]}..."
            if st.button(label, key=f"hist_{idx}", use_container_width=True):
                st.session_state.selected_history_idx = idx
                st.rerun()

# メインエリア
st.title("📒 簿記2級・3級 AI問題集")
st.caption("日商簿記2級・3級の教科書をもとに回答します")

if st.session_state.selected_history_idx is not None:
    # 選択した履歴をメイン画面中央に表示
    idx = st.session_state.selected_history_idx
    if idx < len(st.session_state.history):
        item = st.session_state.history[idx]
        st.subheader(f"📖 過去の質問 ({item['timestamp']})")
        with st.chat_message("user"):
            st.markdown(item["question"])
        with st.chat_message("assistant"):
            st.markdown(linkify(item["answer"]))
            if item.get("sources"):
                with st.expander("参照箇所"):
                    st.markdown(item["sources"])
else:
    # 通常チャット表示
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                st.markdown(linkify(msg["content"]))
            else:
                st.markdown(msg["content"])
            if msg["role"] == "assistant" and "sources" in msg:
                with st.expander("参照箇所"):
                    st.markdown(msg["sources"])

    if prompt := st.chat_input("簿記の質問を入力してください"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("回答中..."):
                context = retrieve(vectorstore, prompt)
                reply = answer(prompt, context)

            st.markdown(linkify(reply))

            sources_md = ""
            for line in context.split("\n\n"):
                if line.startswith("[参考"):
                    header, *body = line.split("\n", 1)
                    sources_md += f"**{header}**\n\n{body[0] if body else ''}\n\n---\n\n"

            with st.expander("参照箇所"):
                st.markdown(sources_md)

        st.session_state.messages.append({
            "role": "assistant",
            "content": reply,
            "sources": sources_md,
        })

        # 履歴に保存
        st.session_state.history.append({
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "question": prompt,
            "answer": reply,
            "sources": sources_md,
        })
        save_history(st.session_state.history)
