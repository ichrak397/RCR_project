import json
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

    bm25_results = bm25_search(query, k=CANDIDATES_PER_RETRIEVER)
    semantic_results = semantic_search(query, k=CANDIDATES_PER_RETRIEVER)

    fused = {}

    for results, weight in (
        (bm25_results, BM25_WEIGHT),
        (semantic_results, SEMANTIC_WEIGHT),
    ):
        for rank, chunk in enumerate(results, start=1):
            chunk_id = chunk.get("chunk_id")

            if not chunk_id:
                continue

            if chunk_id not in fused:
                fused[chunk_id] = {
                    **chunk,
                    "rrf_score": 0.0,
                }

            fused[chunk_id]["rrf_score"] += (
                weight / (RRF_K + rank)
            )

    ranked = sorted(
        fused.values(),
        key=lambda chunk: chunk["rrf_score"],
        reverse=True,
    )

    for chunk in ranked:
        chunk["score"] = chunk["rrf_score"]

    return ranked[:k]
