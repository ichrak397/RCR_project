import chromadb

client = chromadb.PersistentClient(path="data/chroma_db")
collection = client.get_collection(name="pharmeazor_chunks")

results = collection.get(
    where={"drug": "paracetamol"},
    include=["documents", "metadatas"]
)

for chunk_id, metadata, document in zip(
    results["ids"], results["metadatas"], results["documents"]
):
    if "interaction" in document.lower():
        print("\n--- MATCH ---")
        print("ID:", chunk_id)
        print("Section:", metadata.get("section"))
        print("Heading:", metadata.get("heading"))
        print("Text:", document[:500])