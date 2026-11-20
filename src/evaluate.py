"""Evaluate BM25 and semantic search on the question ground truth.

Search implementations are supplied as ``module:function`` specifications:

    python src/evaluate.py --bm25 src.bm25:search --semantic src.semantic:search

Each callable must implement ``search(query: str, k: int = 5) -> list[dict]``.
The result dictionaries must contain a ``text`` field. The script deliberately
fails when a search implementation is omitted instead of producing a
success-shaped empty report.
"""

from __future__ import annotations

import argparse
import csv
import importlib
import re
from pathlib import Path
from typing import Callable


Search = Callable[[str, int], list[dict]]


def load_search(spec: str) -> Search:
    try:
        module_name, function_name = spec.split(":", 1)
        function = getattr(importlib.import_module(module_name), function_name)
    except (ValueError, ImportError, AttributeError) as exc:
        raise ValueError(f"invalid search callable {spec!r}: expected module:function") from exc
    if not callable(function):
        raise ValueError(f"search target is not callable: {spec}")
    return function


def compact(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def matching_rank(results: list[dict], reference: str) -> int | None:
    expected = compact(reference)
    for rank, result in enumerate(results, 1):
        text = result.get("text")
        if not isinstance(text, str):
            raise ValueError("search result is missing a string 'text' field")
        if expected in compact(text):
            return rank
    return None


def evaluate(rows: list[dict], bm25: Search, semantic: Search) -> list[dict]:
    evaluated = []
    for row in rows:
        bm25_results = bm25(row["query"], 5)
        semantic_results = semantic(row["query"], 5)
        bm25_rank = matching_rank(bm25_results, row["reference_passage"])
        semantic_rank = matching_rank(semantic_results, row["reference_passage"])
        evaluated.append(
            {
                "question_id": row["question_id"],
                "query": row["query"],
                "expected_document": row["expected_document"],
                "expected_section": row["expected_section"],
                "bm25_hit": "yes" if bm25_rank else "no",
                "bm25_rank": bm25_rank or "",
                "semantic_hit": "yes" if semantic_rank else "no",
                "semantic_rank": semantic_rank or "",
            }
        )
    return evaluated


def metric(rows: list[dict], method: str) -> tuple[float, float]:
    ranks = [int(row[f"{method}_rank"]) for row in rows if row[f"{method}_rank"]]
    recall = len(ranks) / len(rows) if rows else 0.0
    mrr = sum(1 / rank for rank in ranks) / len(rows) if rows else 0.0
    return recall, mrr


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bm25", required=True, help="module:function")
    parser.add_argument("--semantic", required=True, help="module:function")
    parser.add_argument("--questions", type=Path, default=Path("tests/questions.csv"))
    parser.add_argument("--output", type=Path, default=Path("docs/evaluation_results.csv"))
    args = parser.parse_args()

    with args.questions.open(encoding="utf-8-sig", newline="") as handle:
        questions = list(csv.DictReader(handle))
    if not questions:
        raise ValueError(f"no questions found in {args.questions}")

    results = evaluate(questions, load_search(args.bm25), load_search(args.semantic))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = list(results[0]) + ["metric", "value"]
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)
        for method in ("bm25", "semantic"):
            recall, mrr = metric(results, method)
            writer.writerow(
                {
                    "metric": f"{method}_recall_at_5",
                    "value": f"{recall:.4f}",
                }
            )
            writer.writerow(
                {
                    "metric": f"{method}_mrr",
                    "value": f"{mrr:.4f}",
                }
            )
    print(f"{len(results)} questions evaluated; results written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
