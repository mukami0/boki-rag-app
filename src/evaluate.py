"""
RAGASを使った簿記RAGアプリの評価スクリプト。
実行: python src/evaluate.py
オプション:
  --output results/eval_result.json  結果の保存先（デフォルト: results/eval_result.json）
  --no-reference                     ground_truthを使わないメトリクスのみ実行
"""
import argparse
import json
import os
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_huggingface import HuggingFaceEmbeddings
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

from rag import answer as rag_answer
from rag import load_vectorstore, retrieve

load_dotenv()

EVAL_DATA_PATH = Path(__file__).parent.parent / "data" / "eval_dataset.json"
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def build_ragas_llm() -> LangchainLLMWrapper:
    llm = ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=os.environ["ANTHROPIC_API_KEY"],
        max_tokens=4096,
    )
    return LangchainLLMWrapper(llm)


def build_ragas_embeddings() -> LangchainEmbeddingsWrapper:
    return LangchainEmbeddingsWrapper(HuggingFaceEmbeddings(model_name=EMBED_MODEL))


def collect_rag_outputs(eval_data: list, vectorstore) -> list:
    """各質問に対してRAGパイプラインを実行しSingleTurnSampleのリストを返す。"""
    samples = []
    for i, item in enumerate(eval_data, 1):
        question = item["question"]
        print(f"  [{i}/{len(eval_data)}] {question[:45]}...")

        context_str = retrieve(vectorstore, question)
        contexts = [c for c in context_str.split("\n\n") if c.strip()]
        response = rag_answer(question, context_str)

        samples.append(
            SingleTurnSample(
                user_input=question,
                response=response,
                retrieved_contexts=contexts,
                reference=item.get("ground_truth"),
            )
        )
    return samples


def run_evaluation(samples: list, use_reference: bool):
    ragas_llm = build_ragas_llm()
    ragas_embeddings = build_ragas_embeddings()

    metrics = [
        Faithfulness(llm=ragas_llm),
        AnswerRelevancy(llm=ragas_llm, embeddings=ragas_embeddings),
    ]
    if use_reference:
        metrics += [
            ContextPrecision(llm=ragas_llm),
            ContextRecall(llm=ragas_llm),
        ]

    dataset = EvaluationDataset(samples=samples)
    return evaluate(dataset=dataset, metrics=metrics)


def save_results(result, samples: list, output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    scores_list = result.scores
    metric_names = list(scores_list[0].keys()) if scores_list else []

    def safe_float(v):
        try:
            return round(float(v), 4) if v is not None else None
        except (TypeError, ValueError):
            return None

    summary = {
        name: safe_float(
            sum(float(s.get(name) or 0) for s in scores_list) / len(scores_list)
        )
        for name in metric_names
    }

    output = {
        "summary": summary,
        "per_question": [
            {
                "question": s.user_input,
                "response": s.response,
                "contexts_count": len(s.retrieved_contexts),
                **{k: safe_float(v) for k, v in scores.items()},
            }
            for s, scores in zip(samples, scores_list)
        ],
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n結果を保存しました: {output_path}")


def print_summary(result):
    scores_list = result.scores
    if not scores_list:
        print("スコアなし")
        return

    metric_names = list(scores_list[0].keys())
    print("\n" + "=" * 50)
    print("評価結果サマリー")
    print("=" * 50)
    for name in metric_names:
        vals = [float(s[name]) for s in scores_list if s.get(name) is not None]
        mean_val = sum(vals) / len(vals) if vals else 0.0
        print(f"  {name:<30}: {mean_val:.4f}")
    print("=" * 50)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results/eval_result.json")
    parser.add_argument(
        "--no-reference",
        action="store_true",
        help="ground_truthを使わないメトリクスのみ実行（Faithfulness + AnswerRelevancy）",
    )
    args = parser.parse_args()

    print("評価データ読み込み中...")
    with open(EVAL_DATA_PATH, encoding="utf-8") as f:
        eval_data = json.load(f)

    use_reference = not args.no_reference
    if use_reference:
        print("メトリクス: Faithfulness + AnswerRelevancy + ContextPrecision + ContextRecall")
    else:
        print("メトリクス: Faithfulness + AnswerRelevancy（参照なしモード）")

    print("ベクトルストア読み込み中...")
    vectorstore = load_vectorstore()

    print(f"\nRAGパイプライン実行中 ({len(eval_data)}問)...")
    samples = collect_rag_outputs(eval_data, vectorstore)

    print("\nRAGAS評価実行中（LLM-as-judgeによる採点）...")
    result = run_evaluation(samples, use_reference=use_reference)

    print_summary(result)
    save_results(result, samples, Path(args.output))


if __name__ == "__main__":
    main()
