
"""
similarity_search.py
Semantic search over the Pharmeazor ChromaDB vector database.

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

import chromadb
from sentence_transformers import SentenceTransformer

# Configuration
MODEL_NAME = "intfloat/multilingual-e5-small"
DB_PATH = "data/chroma_db"
COLLECTION_NAME = "pharmeazor_chunks"

# Lazy-loaded globals
_model = None
_collection = None


def _get_model() -> SentenceTransformer:
    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def _get_collection():
    global _collection

    if _collection is None:
        client = chromadb.PersistentClient(path=DB_PATH)

        try:
            _collection = client.get_collection(
                name=COLLECTION_NAME
            )
        except Exception as e:
            raise RuntimeError(
                f"Collection '{COLLECTION_NAME}' not found "
                f"in '{DB_PATH}'. Check the database path "
                f"and ingestion."
            ) from e

    return _collection


def search(query: str, k: int = 5, where: dict | None = None) -> list[dict]:
    """Return the top-k chunks with metadata and similarity score."""

    if not query or not query.strip() or k <= 0:
        return []

    collection = _get_collection()
    total = collection.count()

    if total == 0:
        return []

    k = min(k, total)

    query_embedding = _get_model().encode(
        [f"query: {query.strip()}"],
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=k,
        include=["documents", "metadatas", "distances"],
         where=where,
    )

    space = (collection.metadata or {}).get(
        "hnsw:space", "l2"
    )

    found_chunks = []

    for chunk_id, text, meta, dist in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):

        if space == "cosine":
            score = 1.0 - dist

        elif space == "ip":
            score = 1.0 - dist

        else:  # Normalized vectors with squared L2 distance
            score = 1.0 - dist / 2.0

        chunk = {
            "chunk_id": chunk_id,
            "text": text,
        }

        chunk.update(meta or {})
        chunk["score"] = float(score)

        found_chunks.append(chunk)

    found_chunks.sort(
        key=lambda c: c["score"],
        reverse=True
    )

    return found_chunks



if __name__ == "__main__":

    test_queries = [
    "Quels sont les effets indésirables de l'amlodipine ?",
    "Quels sont les risques cardiovasculaires du celecoxib ?",
    "Quels sont les effets indésirables du celecoxib ?",
]

    for q in test_queries:

        print("\n" + "=" * 70)
        print("QUERY:", q)

        results = search(q, k=5)

        for i, r in enumerate(results, 1):

            print(f"\n--- Result {i} ---")
            print("ID      :", r["chunk_id"])
            print("Score   :", round(r["score"], 4))
            print("Drug    :", r.get("drug"))
            print("Section :", r.get("section"))
            print("Source  :", r.get("source_name"),
                      "| tier:", r.get("tier"))
            print("Lang    :", r.get("language"))
            print("Text    :", r["text"][:300].replace("\n", " "))
