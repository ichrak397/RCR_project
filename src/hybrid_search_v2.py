"""
hybrid_search_v2.py
Weighted Reciprocal Rank Fusion (RRF) combining BM25 (bm25_v4) and
exact/Chroma semantic search (similarity_search), preserving per-retriever
ranks and scores for traceability.

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

from __future__ import annotations

try:
    from src.bm25_v4 import search as bm25_search
    from src.similarity_search import search as semantic_search
except ImportError:
    from bm25_v4 import search as bm25_search
    from similarity_search import search as semantic_search

RRF_K = 60
CANDIDATES_PER_RETRIEVER = 20

BM25_WEIGHT = 1.5
SEMANTIC_WEIGHT = 1.0


def search(query: str, k: int = 5) -> list[dict]:
    if not query or not query.strip() or k <= 0:
        return []

    n_cand = max(CANDIDATES_PER_RETRIEVER, k * 4)
    bm25_results = bm25_search(query, k=n_cand)
    semantic_results = semantic_search(query, k=n_cand)

    fused: dict[str, dict] = {}

    for label, results, weight in (
        ("bm25", bm25_results, BM25_WEIGHT),
        ("semantic", semantic_results, SEMANTIC_WEIGHT),
    ):
        for rank, chunk in enumerate(results, start=1):
            chunk_id = chunk.get("chunk_id")
            if not chunk_id:
                continue

            if chunk_id not in fused:
                fused[chunk_id] = {
                    **chunk,
                    "rrf_score": 0.0,
                    "bm25_rank": None,
                    "bm25_score": None,
                    "semantic_rank": None,
                    "semantic_score": None,
                }

            fused[chunk_id][f"{label}_rank"] = rank
            fused[chunk_id][f"{label}_score"] = float(chunk.get("score", 0.0))
            fused[chunk_id]["rrf_score"] += weight / (RRF_K + rank)

    ranked = sorted(
        fused.values(),
        key=lambda chunk: chunk["rrf_score"],
        reverse=True,
    )

    for chunk in ranked:
        chunk["score"] = chunk["rrf_score"]

    return ranked[:k]
