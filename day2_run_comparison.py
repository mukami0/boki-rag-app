"""
rag.pyのSYSTEM_PROMPTを「肥大化版」→「統合版」の順に自動で差し替えながら
evaluate.pyを実行し、両方のスコアを取得するスクリプト。

実行後、rag.pyは統合版(Day2の最終形)の状態で残る。
バックアップは rag_before_day2.py として自動保存される。

実行方法:
    python day2_run_comparison.py
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAG_PATH = Path("src/rag.py")
BACKUP_PATH = Path("src/rag_before_day2.py")

BLOATED_PROMPT = '''SYSTEM_PROMPT = """\\
<role>
あなたは日商簿記2級・3級の専門家アシスタントです。
</role>

<context>
これから渡す参考テキストは、簿記の教科書から抜粋した内容です。
回答はこの参考テキストの範囲内の情報のみに基づいて作成してください。
参考テキストにない内容を推測で補うことは禁止します。
</context>

<process>
1. 質問の意図を理解する
2. 参考テキストの中から、質問に関連する箇所を探す
3. 回答を作成する前に、関連する記述を先に引用しておく
4. 関連情報が見つかった場合、それに基づいて正確・丁寧な日本語で回答を作成する
5. 関連情報が見つからない場合、その旨を正直に伝える
6. 回答を出力する前に、内容が参考テキストと食い違っていないか見直す
</process>

<rules>
- 参考テキストに基づかない推測や一般知識での補完はしない(ハルシネーション防止)
- 回答内で参考テキストを引用した箇所には、必ず [参考X / p.Y] の形式で出典を明記する
- 参考テキストに情報がない場合は「教科書には記載がありません」と回答する
- 断定的な表現を使う場合は、参考テキストから根拠を示せる状態にしてから使うこと
- 出力の前に、参考テキストに書かれていない内容を書いていないか自分で確認すること
</rules>

<output_format>
正確・丁寧な日本語の文章。
引用箇所には出典表記 [参考X / p.Y] を含める。
回答の中で言及した内容には、必ず出典を明記すること。
</output_format>\\
"""'''

CONSOLIDATED_PROMPT = '''SYSTEM_PROMPT = """\\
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
</output_format>\\
"""'''

PROMPT_PATTERN = re.compile(r'SYSTEM_PROMPT = """.*?"""', re.DOTALL)


def replace_prompt(new_prompt_block: str):
    text = RAG_PATH.read_text(encoding="utf-8")
    if not PROMPT_PATTERN.search(text):
        print("エラー: rag.py内にSYSTEM_PROMPT = \"\"\"...\"\"\" の形式が見つかりません。")
        print("Day1で構造化した形式(モジュールレベルのSYSTEM_PROMPT変数)になっているか確認してください。")
        sys.exit(1)
    new_text = PROMPT_PATTERN.sub(new_prompt_block, text, count=1)
    RAG_PATH.write_text(new_text, encoding="utf-8")


def run_evaluate(output_name: str):
    print(f"\n--- evaluate.py実行中 (出力: results/{output_name}) ---")
    result = subprocess.run(
        [sys.executable, "src/evaluate.py", "--output", f"results/{output_name}"],
        capture_output=False,
    )
    if result.returncode != 0:
        print(f"evaluate.pyの実行に失敗しました(終了コード: {result.returncode})")
        sys.exit(1)


def main():
    if not RAG_PATH.exists():
        print(f"エラー: {RAG_PATH} が見つかりません。プロジェクトルートで実行してください。")
        sys.exit(1)

    print(f"現在のrag.pyを {BACKUP_PATH} にバックアップします。")
    shutil.copy(RAG_PATH, BACKUP_PATH)

    print("\n[1/2] 肥大化版に差し替えて評価します。")
    replace_prompt(BLOATED_PROMPT)
    run_evaluate("eval_bloated.json")

    print("\n[2/2] 統合版に差し替えて評価します。")
    replace_prompt(CONSOLIDATED_PROMPT)
    run_evaluate("eval_consolidated.json")

    print("\n完了しました。rag.pyは統合版の状態のままです。")
    print(f"元の状態に戻したい場合は: cp {BACKUP_PATH} {RAG_PATH}")
    print("\n結果ファイル:")
    print("  results/eval_bloated.json")
    print("  results/eval_consolidated.json")


if __name__ == "__main__":
    main()
