import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

DATA_PATH = Path("data/chunks.jsonl")

_chunks = None
_bm25 = None


def _load_chunks():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Corpus not found: {DATA_PATH}")

    chunks = []
    with DATA_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks


def _tokenize(text):
    return re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)


def _get_index():
    global _chunks, _bm25

    if _bm25 is None:
        _chunks = _load_chunks()

        tokenized_corpus = []

        for chunk in _chunks:
            searchable_text = " ".join([
                str(chunk.get("drug", "")),
                str(chunk.get("section", "")),
                str(chunk.get("source_name", "")),
                str(chunk.get("text", "")),
            ])

            tokenized_corpus.append(_tokenize(searchable_text))

        _bm25 = BM25Okapi(tokenized_corpus)

    return _bm25, _chunks


def search(query: str, k: int = 5) -> list[dict]:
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

    for index in ranked_indices:
        if scores[index] <= 0:
            continue

        chunk = dict(chunks[index])
        chunk["score"] = float(scores[index])
        results.append(chunk)

        if len(results) >= k:
            break

    return results
