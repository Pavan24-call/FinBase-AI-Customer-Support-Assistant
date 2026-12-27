"""Simple RAG evaluation script for retrieval metrics (Precision@K, Recall@K, MRR) and answer checks.

Usage:
    cd backend
    python app/evaluation/evaluate.py --retrieval-only   # no Gemini API key needed
    python app/evaluation/evaluate.py                    # full retrieval + LLM evaluation
"""

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import TOP_K, MAX_DISTANCE_THRESHOLD
from app.services.retriever import build_citations, get_vector_store, retrieve_chunks
from app.services.llm_service import generate_grounded_answer

QUESTIONS_PATH = Path(__file__).resolve().parent / "test_questions.json"
RESULTS_PATH = Path(__file__).resolve().parent / "eval_results.json"


def compute_retrieval_metrics(retrieved_chunks: list, expected_source: str, top_k: int) -> dict:
    """Calculate Precision@K, Recall@K (doc-level), and Reciprocal Rank for one query."""
    if not expected_source:
        return {"precision": 0.0, "recall": 0.0, "rr": 0.0, "hit": False}

    relevant_count = 0
    first_rank = None

    for rank, chunk in enumerate(retrieved_chunks[:top_k], start=1):
        source = chunk.get("metadata", {}).get("source", "")
        if source == expected_source:
            relevant_count += 1
            if first_rank is None:
                first_rank = rank

    precision = relevant_count / top_k if top_k > 0 else 0.0
    # At document level, there is 1 target PDF per question
    recall = 1.0 if relevant_count > 0 else 0.0
    rr = (1.0 / first_rank) if first_rank is not None else 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "rr": round(rr, 4),
        "hit": relevant_count > 0,
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluate the FinBase RAG pipeline.")
    parser.add_argument("--top-k", type=int, default=TOP_K, help="Number of chunks to retrieve.")
    parser.add_argument(
        "--max-distance",
        type=float,
        default=MAX_DISTANCE_THRESHOLD,
        help="Cosine distance cutoff for relevance.",
    )
    parser.add_argument(
        "--no-filter",
        action="store_true",
        help="Disable metadata category filtering (useful for comparing configs).",
    )
    parser.add_argument(
        "--retrieval-only",
        action="store_true",
        help="Evaluate only retrieval without calling the LLM API.",
    )
    args = parser.parse_args()

    store = get_vector_store()
    if store.count() == 0:
        print("Vector store is empty. Run 'python ingest.py' first after adding PDFs to backend/data/.")
        sys.exit(1)

    with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    detailed_results = []
    precisions, recalls, rrs = [], [], []
    answer_passes = 0
    citation_hits = 0
    abstention_passes = 0
    total_answerable = 0
    total_unanswerable = 0

    for item in questions:
        q_id = item["id"]
        question = item["question"]
        expected_source = item["expected_source"]
        answerable = item["answerable"]

        chunks = retrieve_chunks(
            question,
            top_k=args.top_k,
            max_distance=args.max_distance,
            use_category_filter=not args.no_filter,
            vector_store=store,
        )

        record = {
            "id": q_id,
            "type": item["type"],
            "question": question,
            "expected_source": expected_source,
            "retrieved_sources": [c["metadata"].get("source") for c in chunks],
            "answerable": answerable,
        }

        if answerable:
            total_answerable += 1
            metrics = compute_retrieval_metrics(chunks, expected_source, args.top_k)
            precisions.append(metrics["precision"])
            recalls.append(metrics["recall"])
            rrs.append(metrics["rr"])
            record["retrieval"] = metrics
            status = "PASS" if metrics["hit"] else "MISS"
        else:
            total_unanswerable += 1
            retrieval_abstained = len(chunks) == 0
            record["retrieval_abstained"] = retrieval_abstained
            status = "ABSTAIN" if retrieval_abstained else "CHECK"

        if not args.retrieval_only:
            llm_out = generate_grounded_answer(question, chunks)
            answer_text = llm_out["answer"]
            grounded = llm_out["grounded"]
            citations = build_citations(chunks) if grounded else []
            cited_docs = [c["document"] for c in citations]

            record["answer"] = answer_text
            record["grounded"] = grounded
            record["cited_documents"] = cited_docs

            if answerable:
                keywords = item.get("expected_keywords", [])
                keyword_ok = all(kw.lower() in answer_text.lower() for kw in keywords) if keywords else grounded
                if grounded and keyword_ok:
                    answer_passes += 1
                if expected_source in cited_docs:
                    citation_hits += 1
                status = "PASS" if (grounded and keyword_ok and expected_source in cited_docs) else "FAIL"
            else:
                if not grounded:
                    abstention_passes += 1
                    status = "PASS"
                else:
                    status = "FAIL"

        record["status"] = status
        detailed_results.append(record)
        print(f"[{status:7}] {q_id} ({item['type']}): {question[:65]}")

    summary = {
        "config": {
            "top_k": args.top_k,
            "max_distance": args.max_distance,
            "category_filter": not args.no_filter,
            "retrieval_only": args.retrieval_only,
        },
        "total_questions": len(questions),
        "answerable_questions": total_answerable,
        "unanswerable_questions": total_unanswerable,
        "mean_precision_at_k": round(sum(precisions) / len(precisions), 4) if precisions else 0.0,
        "mean_recall_at_k": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "mrr": round(sum(rrs) / len(rrs), 4) if rrs else 0.0,
    }

    if not args.retrieval_only:
        summary["answer_keyword_accuracy"] = (
            round(answer_passes / total_answerable, 4) if total_answerable else 0.0
        )
        summary["citation_accuracy"] = (
            round(citation_hits / total_answerable, 4) if total_answerable else 0.0
        )
        summary["abstention_accuracy"] = (
            round(abstention_passes / total_unanswerable, 4) if total_unanswerable else 0.0
        )

    output = {"summary": summary, "results": detailed_results}
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 55)
    print("EVALUATION SUMMARY")
    print("=" * 55)
    for key, value in summary.items():
        print(f"{key}: {value}")
    print(f"\nSaved detailed results to: {RESULTS_PATH}")


if __name__ == "__main__":
    main()
