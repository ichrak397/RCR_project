import json
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer

INPUT_CHUNKS = "data/chunks.jsonl"
OUTPUT_EMBEDDINGS = "data/embeddings.npy"
OUTPUT_IDS = "data/embeddings_ids.json"

# Modèle E5 partagé (à confirmer avec P1 pour src/semantic.py)
MODEL_NAME = "intfloat/multilingual-e5-small"
BATCH_SIZE = 64


def load_existing_cache() -> dict[str, np.ndarray]:
    emb_path = Path(OUTPUT_EMBEDDINGS)
    ids_path = Path(OUTPUT_IDS)
    if not (emb_path.exists() and ids_path.exists()):
        return {}
    old_embs = np.load(emb_path)
    with ids_path.open("r", encoding="utf-8") as f:
        old_ids = json.load(f)
    if len(old_ids) != old_embs.shape[0]:
        return {}
    print(f"Loaded {len(old_ids)} cached embeddings from {OUTPUT_EMBEDDINGS}")
    return {cid: old_embs[i] for i, cid in enumerate(old_ids)}


def main():
    chunks_path = Path(INPUT_CHUNKS)
    if not chunks_path.exists():
        raise FileNotFoundError(f"Missing {INPUT_CHUNKS}. Run src/chunk_documents.py first.")

    ids = []
    passages = []
    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            chunk = json.loads(line)
            ids.append(chunk["chunk_id"])
            passages.append(f"passage: {chunk['text']}")

    cache = load_existing_cache()
    missing_indices = [i for i, cid in enumerate(ids) if cid not in cache]
    print(f"Total chunks: {len(ids)} | Reused from cache: {len(ids) - len(missing_indices)} | To encode: {len(missing_indices)}")

    if missing_indices:
        print(f"Loading model: {MODEL_NAME}...")
        model = SentenceTransformer(MODEL_NAME)
        new_passages = [passages[i] for i in missing_indices]
        new_embs = model.encode(
            new_passages,
            batch_size=BATCH_SIZE,
            show_progress_bar=True,
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).astype(np.float32)

        for idx, emb in zip(missing_indices, new_embs):
            cache[ids[idx]] = emb

    embeddings = np.vstack([cache[cid] for cid in ids]).astype(np.float32)

    assert embeddings.shape[0] == len(ids), "Mismatch between embeddings rows and chunk IDs!"
    assert embeddings.dtype == np.float32, "Embeddings must be float32!"

    Path(OUTPUT_EMBEDDINGS).parent.mkdir(parents=True, exist_ok=True)
    np.save(OUTPUT_EMBEDDINGS, embeddings)

    with open(OUTPUT_IDS, "w", encoding="utf-8") as f:
        json.dump(ids, f, ensure_ascii=False, indent=2)

    print(f"\nDone!")
    print(f"Saved {OUTPUT_EMBEDDINGS} with shape {embeddings.shape} and dtype {embeddings.dtype}")
    print(f"Saved {OUTPUT_IDS} with {len(ids)} IDs")


if __name__ == "__main__":
    main()