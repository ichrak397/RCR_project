import json
from pathlib import Path
from collections import Counter

base = Path("data/records")

inputs = [
    base / "foreign_records.jsonl",
    base / "ansm_entries.jsonl",
    base / "portal_records.jsonl",
]

output = base / "foreign_records_final_all_v2.jsonl"

records = []
for path in inputs:
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

ids = [r["chunk_id"] for r in records]

if len(ids) != len(set(ids)):
    raise ValueError("Duplicate chunk_id detected. Merge stopped.")

with output.open("w", encoding="utf-8", newline="\n") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

sources = Counter(r.get("source_name") for r in records)

print("Output:", output)
print("Total records:", len(records))
print("Duplicate chunk_id:", len(ids) - len(set(ids)))
print("Sources:", dict(sources))
