import json
import os
import sys

sys.path.insert(0, "src")

from ids import make_id
from graph_engine import validate_triple

with open("p3_memberships.json", encoding="utf-8-sig") as f:
    memberships = json.load(f)

with open("data/records/ansm_entries.jsonl", encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

chunks = {
    r["chunk_id"]: r
    for r in records
    if r.get("section") == "Classes"
}

triples = []

for m in memberships:
    chunk = chunks.get(m["ChunkID"])

    if not chunk:
        raise ValueError(f'Chunk absent: {m["ChunkID"]}')

    triple = {
        "subject": m["DrugID"],
        "predicate": "MEMBRE_DE",
        "object": make_id("CLS", m["Classe"]),
        "chunk_id": m["ChunkID"],
        "source": chunk["source_name"],
        "tier": chunk["tier"],
        "version_date": chunk["version_date"],
        "citation": m["Citation"],
        "extractor": "P3"
    }

    if triple["source"] != "ANSM":
        raise ValueError(f'Invalid source: {triple["source"]}')

    if triple["citation"] not in chunk["text"]:
        raise ValueError(f'Invalid citation: {triple["chunk_id"]}')

    errors = validate_triple(triple)

    if errors:
        raise ValueError(f'Invalid triple: {errors}')

    triples.append(triple)

if len(triples) != 119:
    raise ValueError(f"Expected 119 triples, got {len(triples)}")

os.makedirs("data/graph", exist_ok=True)

output = "data/graph/triples_ansm.jsonl"

with open(output, "w", encoding="utf-8") as f:
    for triple in triples:
        f.write(json.dumps(triple, ensure_ascii=False) + "\n")

print("Created:", output)
print("Total triples:", len(triples))
print("All triples passed validation.")
