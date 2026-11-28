import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

INPUT_CHUNKS = "data/chunks.jsonl"
OUTPUT_EMBEDDINGS = "data/embeddings.npy"
OUTPUT_IDS = "data/embeddings_ids.json"

MODEL_NAME = "intfloat/multilingual-e5-small"
BATCH_SIZE = 64


def format_passage(chunk: dict) -> str:
    parts = []

    drug = str(chunk.get("drug") or "").strip()
    section = str(chunk.get("section") or "").strip()
    source_name = str(chunk.get("source_name") or "").strip()
    text = str(chunk.get("text") or "").strip()

    if drug:
        parts.append(f"Médicament: {drug}")
    if section:
        parts.append(f"Section: {section}")
    if source_name:
        parts.append(f"Source: {source_name}")
    if text:
        parts.append(text)

    return "passage: " + " | ".join(parts)


def main():
    chunks_path = Path(INPUT_CHUNKS)

    if not chunks_path.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_CHUNKS}. Run src/chunk_documents.py first."
        )

    ids = []
    passages = []

    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            chunk = json.loads(line)
            ids.append(chunk["chunk_id"])
            passages.append(format_passage(chunk))

    if not passages:
        raise ValueError("No chunks found in input file.")

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk IDs found!")

    print(f"Total chunks: {len(passages)}")
    print(f"Sample formatted passage:\n{passages[0][:200]}...\n")
    print(f"Loading model: {MODEL_NAME}...")

    model = SentenceTransformer(MODEL_NAME)

    embeddings = model.encode(
        passages,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).astype(np.float32)

    assert embeddings.shape[0] == len(ids), (
        "Mismatch between embeddings rows and chunk IDs!"
    )
    assert embeddings.shape[1] == 384, (
        f"Unexpected embedding dimension: {embeddings.shape[1]}"
    )
    assert embeddings.dtype == np.float32, (
        "Embeddings must be float32!"
    )

    Path(OUTPUT_EMBEDDINGS).parent.mkdir(parents=True, exist_ok=True)

    np.save(OUTPUT_EMBEDDINGS, embeddings)

    with open(OUTPUT_IDS, "w", encoding="utf-8") as f:
        json.dump(ids, f, ensure_ascii=False, indent=2)

    print("\nDone!")
    print(
        f"Saved {OUTPUT_EMBEDDINGS} "
        f"with shape {embeddings.shape} and dtype {embeddings.dtype}"
    )
    print(f"Saved {OUTPUT_IDS} with {len(ids)} IDs")


if __name__ == "__main__":
    main()