import json
import numpy as np
import chromadb

# Paths
CHUNKS_PATH = "data/chunks.jsonl"
IDS_PATH = "data/embeddings_ids.json"
EMBEDDINGS_PATH = "data/embeddings.npy"

# 1. Load chunks
with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
    chunks = [json.loads(line) for line in f if line.strip()]

# 2. Load IDs
with open(IDS_PATH, "r", encoding="utf-8") as f:
    ids = json.load(f)

# 3. Load embeddings
embeddings = np.load(EMBEDDINGS_PATH)

# 4. Validate
assert len(chunks) == len(ids) == len(embeddings), "Size mismatch!"

for chunk, chunk_id in zip(chunks, ids):
    assert chunk["chunk_id"] == chunk_id, "ID mismatch!"

print("Validation passed!")

# 5. Create persistent ChromaDB
client = chromadb.PersistentClient(path="data/chroma_db")

collection = client.get_or_create_collection(
    name="pharmeazor_chunks"
)

# 6. Insert chunks in batches
batch_size = 500

for start in range(0, len(chunks), batch_size):
    end = start + batch_size

    batch_chunks = chunks[start:end]
    batch_ids = ids[start:end]
    batch_embeddings = embeddings[start:end].tolist()

    documents = [chunk["text"] for chunk in batch_chunks]

    metadatas = [
        {
            key: value
            for key, value in chunk.items()
            if key != "text" and isinstance(value, (str, int, float, bool))
        }
        for chunk in batch_chunks
    ]

    collection.upsert(
        ids=batch_ids,
        documents=documents,
        embeddings=batch_embeddings,
        metadatas=metadatas
    )

    print(f"Inserted {end if end < len(chunks) else len(chunks)} / {len(chunks)}")

# 7. Final result
print("Total stored:", collection.count())
print("ChromaDB successfully populated!")