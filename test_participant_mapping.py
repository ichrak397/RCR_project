import csv
import json
import unicodedata
import re

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.upper()
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return " ".join(s.split())

with open("data/entities.csv", encoding="utf-8-sig", newline="") as f:
    drugs = list(csv.DictReader(f))

drug_map = {}
for d in drugs:
    for field in ("dci_fr", "dci_en"):
        for alias in d[field].split("/"):
            key = norm(alias)
            if key:
                drug_map.setdefault(key, set()).add(d["drug_id"])

with open("data/records/ansm_entries.jsonl", encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

classes = [r for r in records if r.get("section") == "Classes"]
class_map = {norm(r["heading"]): "CLS_" + r["heading"] for r in classes}

interactions = [r for r in records if r.get("section") == "Interactions"]

participants = set()
for r in interactions:
    for part in r["heading"].split(" + "):
        participants.add(part.strip())

matched_drugs = {}
matched_classes = {}
unmatched = []

for p in sorted(participants):
    key = norm(p)

    if key in drug_map and len(drug_map[key]) == 1:
        matched_drugs[p] = next(iter(drug_map[key]))
    elif key in class_map:
        matched_classes[p] = class_map[key]
    else:
        unmatched.append(p)

print("Unique participants:", len(participants))
print("Matched DRUG names:", len(matched_drugs))
print("Matched CLS names:", len(matched_classes))
print("Unmatched names:", len(unmatched))

print("\n=== DRUG MATCHES ===")
for name, id_ in matched_drugs.items():
    print(name, "=>", id_)

print("\n=== CLS MATCHES ===")
for name, id_ in matched_classes.items():
    print(name, "=>", id_)

print("\n=== UNMATCHED ===")
for name in unmatched:
    print(name)
