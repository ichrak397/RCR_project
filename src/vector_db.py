
import json
from pathlib import Path

import numpy as np
import chromadb

CHUNKS_PATH = Path("data/chunks.jsonl")
IDS_PATH = Path("data/embeddings_ids.json")
EMBEDDINGS_PATH = Path("data/embeddings.npy")

DB_PATH = "data/chroma_db"
COLLECTION_NAME = "pharmeazor_chunks"
BATCH_SIZE = 500


def main():
    # 1. Check input files
    for path in (CHUNKS_PATH, IDS_PATH, EMBEDDINGS_PATH):
        if not path.exists():
            raise FileNotFoundError(f"Missing file: {path}")

    # 2. Load data
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]

    with IDS_PATH.open("r", encoding="utf-8") as f:
        ids = json.load(f)

    embeddings = np.load(EMBEDDINGS_PATH)

    # 3. Validate before touching ChromaDB
    if not (len(chunks) == len(ids) == len(embeddings)):
        raise ValueError(
            f"Size mismatch: chunks={len(chunks)}, "
            f"ids={len(ids)}, embeddings={len(embeddings)}"
        )

    if embeddings.ndim != 2 or embeddings.shape[1] != 384:
        raise ValueError(
            f"Unexpected embedding shape: {embeddings.shape}"
        )

    if embeddings.dtype != np.float32:
        raise ValueError(
            f"Expected float32 embeddings, got {embeddings.dtype}"
        )

    if not np.isfinite(embeddings).all():
        raise ValueError("Embeddings contain NaN or infinity.")

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate IDs detected.")

    for chunk, chunk_id in zip(chunks, ids):
        if chunk.get("chunk_id") != chunk_id:
            raise ValueError(f"ID mismatch: {chunk_id}")

    print("Input validation passed.")
    print("Chunks:", len(chunks))
    print("Embedding shape:", embeddings.shape)

    # 4. Connect to persistent ChromaDB
    client = chromadb.PersistentClient(path=DB_PATH)

    # 5. Delete old collection only after validation
    existing = client.get_collection(name=COLLECTION_NAME) \
        if COLLECTION_NAME in [
            c.name for c in client.list_collections()
        ] else None

    if existing is not None:
        client.delete_collection(name=COLLECTION_NAME)
        print("Old collection deleted.")

    # 6. Create a clean collection with cosine HNSW space and high recall parameters
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={
            "description": "Pharmeazor pharmaceutical chunks",
            "hnsw:space": "cosine",
            "hnsw:construction_ef": 256,
            "hnsw:search_ef": 256,
            "hnsw:M": 32,
        },
    )

    # 7. Insert all chunks
    for start in range(0, len(chunks), BATCH_SIZE):
        end = min(start + BATCH_SIZE, len(chunks))

        batch_chunks = chunks[start:end]
        batch_ids = ids[start:end]
        batch_embeddings = embeddings[start:end].tolist()

        documents = [chunk["text"] for chunk in batch_chunks]

        metadatas = [
            {
                key: value
                for key, value in chunk.items()
                if key != "text"
                and isinstance(value, (str, int, float, bool))
            }
            for chunk in batch_chunks
        ]

        collection.add(
            ids=batch_ids,
            documents=documents,
            embeddings=batch_embeddings,
            metadatas=metadatas,
        )

        print(f"Inserted {end} / {len(chunks)}")

    # 8. Final verification
    stored_count = collection.count()

    if stored_count != len(chunks):
        raise RuntimeError(
            f"Storage mismatch: expected {len(chunks)}, "
            f"found {stored_count}"
        )

    print("\nChromaDB successfully rebuilt!")
    print("Collection:", COLLECTION_NAME)
    print("Total stored:", stored_count)


if __name__ == "__main__":
    main()
