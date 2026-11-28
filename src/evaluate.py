
"""Evaluate BM25 and semantic retrieval against verified chunk IDs.

Each search callable must implement:
    search(query: str, k: int = 5) -> list[dict]

Each result must contain:
    chunk_id: str
    text: str
"""

from __future__ import annotations

import argparse
import csv
import importlib
import json
from pathlib import Path
from typing import Callable


Search = Callable[[str, int], list[dict]]


def load_search(spec: str) -> Search:
    try:
        module_name, function_name = spec.split(":", 1)
        function = getattr(importlib.import_module(module_name), function_name)
    except (ValueError, ImportError, AttributeError) as exc:
        raise ValueError(
            f"Invalid search callable {spec!r}: expected module:function"
        ) from exc

    if not callable(function):
        raise ValueError(f"Search target is not callable: {spec}")

    return function


def load_questions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        raise ValueError(f"No questions found in {path}")

    required = {
        "question_id",
        "query",
        "expected_document",
        "expected_section",
        "expected_chunk_id",
        "reference_passage",
    }

    missing_columns = required - set(rows[0])
    if missing_columns:
        raise ValueError(
            f"Missing CSV columns: {sorted(missing_columns)}"
        )

    seen_questions = set()

    for row in rows:
        for field in required:
            if not row.get(field, "").strip():
                raise ValueError(
                    f"Question {row.get('question_id')}: "
                    f"missing value for {field}"
                )

        question_id = row["question_id"]
        if question_id in seen_questions:
            raise ValueError(f"Duplicate question ID: {question_id}")

        seen_questions.add(question_id)

    return rows


def validate_ground_truth(
    rows: list[dict],
    corpus_path: Path,
) -> None:
    corpus_ids = set()

    with corpus_path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue

            chunk = json.loads(line)
            chunk_id = chunk.get("chunk_id")

            if not chunk_id:
                raise ValueError(
                    f"Corpus line {line_number} has no chunk_id"
                )

            if chunk_id in corpus_ids:
                raise ValueError(
                    f"Duplicate chunk_id in corpus: {chunk_id}"
                )

            corpus_ids.add(chunk_id)

    expected_ids = {
        row["expected_chunk_id"] for row in rows
    }

    missing = expected_ids - corpus_ids

    if missing:
        raise ValueError(
            "Expected chunk IDs missing from corpus: "
            + ", ".join(sorted(missing))
        )

    print(
        f"Ground truth validation passed: "
        f"{len(expected_ids)} expected chunks found."
    )


def matching_rank(
    results: list[dict],
    expected_chunk_id: str,
) -> int | None:
    for rank, result in enumerate(results, 1):
        if not isinstance(result, dict):
            raise ValueError("Search result must be a dictionary")

        chunk_id = result.get("chunk_id")
        text = result.get("text")

        if not isinstance(chunk_id, str) or not chunk_id:
            raise ValueError(
                "Search result is missing a string 'chunk_id' field"
            )

        if not isinstance(text, str):
            raise ValueError(
                "Search result is missing a string 'text' field"
            )

        if chunk_id == expected_chunk_id:
            return rank

    return None


def evaluate_method(
    search: Search,
    query: str,
    expected_chunk_id: str,
    k: int = 5,
) -> dict:
    results = search(query, k)

    if not isinstance(results, list):
        raise ValueError("Search callable must return a list")

    rank = matching_rank(results, expected_chunk_id)

    return {
        "hit": "yes" if rank is not None else "no",
        "rank": rank if rank is not None else "",
        "reciprocal_rank": (
            f"{1 / rank:.4f}" if rank is not None else "0.0000"
        ),
        "error_type": "" if rank is not None else "retrieval_miss",
    }


def evaluate(
    rows: list[dict],
    bm25: Search,
    semantic: Search,
) -> list[dict]:
    evaluated = []

    for row in rows:
        bm25_result = evaluate_method(
            bm25, row["query"], row["expected_chunk_id"]
        )
        semantic_result = evaluate_method(
            semantic, row["query"], row["expected_chunk_id"]
        )

        evaluated.append({
            "question_id": row["question_id"],
            "query": row["query"],
            "expected_document": row["expected_document"],
            "expected_section": row["expected_section"],
            "expected_chunk_id": row["expected_chunk_id"],
            "bm25_hit": bm25_result["hit"],
            "bm25_rank": bm25_result["rank"],
            "bm25_reciprocal_rank": bm25_result["reciprocal_rank"],
            "bm25_error_type": bm25_result["error_type"],
            "semantic_hit": semantic_result["hit"],
            "semantic_rank": semantic_result["rank"],
            "semantic_reciprocal_rank": semantic_result["reciprocal_rank"],
            "semantic_error_type": semantic_result["error_type"],
        })

    return evaluated


def metric(rows: list[dict], method: str) -> tuple[float, float, int, int]:
    total = len(rows)

    hits = [
        row for row in rows
        if row[f"{method}_hit"] == "yes"
    ]

    recall = len(hits) / total if total else 0.0

    reciprocal_ranks = [
        float(row[f"{method}_reciprocal_rank"])
        for row in rows
    ]

    mrr = (
        sum(reciprocal_ranks) / total
        if total else 0.0
    )

    return recall, mrr, len(hits), total - len(hits)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--bm25", required=True, help="module:function")
    parser.add_argument("--semantic", required=True, help="module:function")
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("tests/benchmark_questions.csv"),
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path("data/chunks.jsonl"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/evaluation_results.csv"),
    )

    args = parser.parse_args()

    questions = load_questions(args.questions)
    validate_ground_truth(questions, args.corpus)

    bm25 = load_search(args.bm25)
    semantic = load_search(args.semantic)

    results = evaluate(questions, bm25, semantic)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    fields = list(results[0].keys()) + ["metric", "value"]

    with args.output.open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)

        for method in ("bm25", "semantic"):
            recall, mrr, hits, misses = metric(results, method)

            metrics = {
                f"{method}_recall_at_5": recall,
                f"{method}_mrr": mrr,
                f"{method}_hits": hits,
                f"{method}_misses": misses,
            }

            for name, value in metrics.items():
                writer.writerow({
                    "metric": name,
                    "value": (
                        f"{value:.4f}"
                        if isinstance(value, float)
                        else value
                    ),
                })

    print(f"\nEvaluation completed: {len(results)} questions")

    for method in ("bm25", "semantic"):
        recall, mrr, hits, misses = metric(results, method)

        print(f"\n{method.upper()}")
        print(f"  Recall@5: {recall:.4f}")
        print(f"  MRR:      {mrr:.4f}")
        print(f"  Hits:     {hits}")
        print(f"  Misses:   {misses}")

    print(f"\nResults saved to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
