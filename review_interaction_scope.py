import json
import csv
import unicodedata
import re
from collections import Counter

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s.upper()).split())

with open("data/entities.csv", encoding="utf-8-sig", newline="") as f:
    drugs = list(csv.DictReader(f))

drug_names = set()
for d in drugs:
    for field in ("dci_fr", "dci_en"):
        for alias in d[field].split("/"):
            drug_names.add(norm(alias))

# Mapping explicite de la combinaison
drug_names.add(norm("SULFAMÉTHOXAZOLE + TRIMÉTHOPRIME"))
drug_names.add(norm("SULFAMETHOXAZOLE + TRIMETHOPRIME"))

with open("data/records/ansm_entries.jsonl", encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

class_names = {
    norm(r["heading"])
    for r in records if r.get("section") == "Classes"
}
known = drug_names | class_names

stats = Counter()
accepted = []

for r in records:
    if r.get("section") != "Interactions":
        continue

    parts = [x.strip() for x in r["heading"].split(" + ")]
    if len(parts) != 2:
        stats["manual_review"] += 1
        continue

    matches = [norm(x) in known for x in parts]

    if all(matches):
        stats["both_known"] += 1
        accepted.append(r)
    elif any(matches):
        stats["one_known"] += 1
    else:
        stats["none_known"] += 1

print("=== UPDATED COUNTS ===")
for k, v in stats.items():
    print(f"{k}: {v}")

print("\n=== CANDIDATE INTERACTIONS ===")
for r in accepted:
    print(r["chunk_id"], "|", r["heading"], "|", r["niveau"])
