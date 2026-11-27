import json
import sys

sys.path.insert(0, "src")
from ids import make_id

used_chunks = set(json.load(open("used_class_chunks.json", encoding="utf-8")))

records = [
    json.loads(line)
    for line in open("data/records/ansm_entries.jsonl", encoding="utf-8")
    if line.strip()
]

mapping = {}
for record in records:
    if record.get("section") == "Classes" and record["chunk_id"] in used_chunks:
        mapping[record["chunk_id"]] = {
            "name": record["heading"],
            "id": make_id("CLS", record["heading"])
        }

for chunk_id, item in sorted(mapping.items(), key=lambda x: x[1]["id"]):
    print(f'{item["name"]} -> {item["id"]}')

ids = [item["id"] for item in mapping.values()]
print("\nTotal classes:", len(mapping))
print("Unique IDs:", len(set(ids)))
print("Missing chunks:", len(used_chunks - set(mapping)))
print("ID collisions:", len(ids) - len(set(ids)))
