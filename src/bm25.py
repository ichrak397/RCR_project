
import json
from pathlib import Path
from rank_bm25 import BM25Okapi


# Configuration
DATA_PATH = Path("data/chunks.jsonl")


def _load_chunks() -> list[dict]:
    """Load all chunks from the JSONL corpus."""

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Corpus file not found: {DATA_PATH}"
        )

    chunks = []

    with DATA_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks


def _tokenize(text: str) -> list[str]:
    """Normalize text and split it into tokens."""
    return text.lower().split()


# Lazy-loaded globals
_chunks = None
_bm25 = None


def _get_index():
    """Load chunks and build the BM25 index only once."""
    global _chunks, _bm25

    if _bm25 is None:
        _chunks = _load_chunks()

        tokenized_corpus = [
        _tokenize(chunk["drug"] + " " + chunk["text"])
        for chunk in _chunks
    ]

        _bm25 = BM25Okapi(tokenized_corpus)

    return _bm25, _chunks


def search(query: str, k: int = 5) -> list[dict]:
    """Return the top-k chunks ranked by BM25."""

    if not query or not query.strip() or k <= 0:
        return []

    bm25, chunks = _get_index()

    query_tokens = _tokenize(query)

    if not query_tokens:
        return []

    scores = bm25.get_scores(query_tokens)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True
    )

    results = []

    for index in ranked_indices[:k]:
        if scores[index] <= 0:
            continue

        chunk = dict(chunks[index])
        chunk["score"] = float(scores[index])

        results.append(chunk)

    return results
