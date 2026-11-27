import csv
import json
import os
import sys
import time
from pathlib import Path
from groq import Groq

sys.path.append(str(Path(__file__).resolve().parent.parent))
from src.ids import make_id

api_key = os.environ.get("GROQ_API_KEY")
if not api_key:
    raise ValueError("GROQ_API_KEY is not set! Run: set GROQ_API_KEY=gsk_...")

client = Groq(api_key=api_key)
MODEL = "openai/gpt-oss-120b"

drug_to_id = {}
with open("data/entities.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        did = r.get("drug_id", "")
        parts = did.split("_", 2)
        if len(parts) == 3:
            drug_to_id[parts[2].replace("_", " ")] = did
        for col in ("canonical_name", "drug", "name"):
            if r.get(col):
                drug_to_id[r[col].strip().lower()] = did

my_antibiotics = {
    "amoxicilline",
    "amoxicilline + acide clavulanique",
    "céfixime",
    "céfuroxime",
    "ceftriaxone",
    "azithromycine",
    "clarithromycine",
    "ciprofloxacine",
    "lévofloxacine",
    "doxycycline",
    "cotrimoxazole (sulfaméthoxazole + triméthoprime)",
    "métronidazole",
    "gentamicine",
    "clindamycine",
}

with open("data/chunks.jsonl", encoding="utf-8") as f:
    all_chunks = [json.loads(l) for l in f if l.strip()]

target_chunks = [
    r for r in all_chunks
    if r.get("drug") in my_antibiotics
    and r.get("source_name") in ("DailyMed", "EMA")
    and ("indic" in r.get("section", "").lower() or "contra" in r.get("section", "").lower())
][:40]

print(f"Found {len(target_chunks)} chunks to process with {MODEL}...")

SYSTEM_PROMPT = """You are a clinical knowledge graph extractor.
Extract medical relations from the provided drug leaflet excerpt ONLY using these two predicates:
- TRAITE: the drug is indicated to treat or prevent a specific disease, infection, or condition.
- CONTRE_INDIQUE_DANS: the drug is contraindicated in a specific condition, allergy, population, or concomitant drug.

Rules:
1. Extract ONLY explicit facts present in the text. Do NOT infer or invent anything.
2. For each triple, provide an exact verbatim quote ("citation") copied directly from the text.
3. Return ONLY valid JSON with this exact structure:
{"triples": [{"predicate": "TRAITE or CONTRE_INDIQUE_DANS", "object": "concise condition/infection name", "citation": "exact substring from text"}]}
If no clear indication or contraindication is stated, return {"triples": []}.
"""

PREFIX_MAP = {
    "TRAITE": "IND",
    "CONTRE_INDIQUE_DANS": "CI",
}

os.makedirs("data/graph", exist_ok=True)
out_jsonl = "data/graph/triples_p4.jsonl"
out_csv = "data/graph/triples_p4.csv"

done_chunks = set()
extracted = []
if os.path.exists(out_jsonl):
    with open(out_jsonl, encoding="utf-8") as f:
        for l in f:
            if l.strip():
                rec = json.loads(l)
                extracted.append(rec)
                done_chunks.add(rec["chunk_id"])

with open(out_jsonl, "a", encoding="utf-8") as jf:
    for idx, ch in enumerate(target_chunks, 1):
        cid = ch["chunk_id"]
        if cid in done_chunks:
            print(f"[{idx}/{len(target_chunks)}] Skipping {cid} (already done)")
            continue

        drug_name = ch["drug"]
        subj_id = drug_to_id.get(drug_name) or drug_to_id.get(drug_name.replace(" + ", " ")) or f"DRUG_{drug_name}"

        user_msg = f"Drug: {drug_name}\nSection: {ch['section']}\nText:\n{ch['text']}"

        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            raw = resp.choices[0].message.content
            data = json.loads(raw)
            items = data.get("triples", [])

            count_added = 0
            for t in items:
                pred = t.get("predicate", "").strip()
                raw_obj = t.get("object", "").strip()
                cit = t.get("citation", "").strip()
                if pred in PREFIX_MAP and raw_obj:
                    obj_id = raw_obj if raw_obj.startswith(PREFIX_MAP[pred] + "_") else make_id(PREFIX_MAP[pred], raw_obj)
                    record = {
                        "subject": subj_id,
                        "predicate": pred,
                        "object": obj_id,
                        "chunk_id": cid,
                        "source": ch["source_name"],
                        "tier": int(ch["tier"]),
                        "version_date": ch.get("version_date") or "",
                        "citation": cit,
                        "niveau": "",
                        "extractor": "P4",
                        "model": MODEL,
                    }
                    jf.write(json.dumps(record, ensure_ascii=False) + "\n")
                    jf.flush()
                    extracted.append(record)
                    count_added += 1

            print(f"[{idx}/{len(target_chunks)}] {cid} -> extracted {count_added} triples")
        except Exception as e:
            print(f"[{idx}/{len(target_chunks)}] ERROR on {cid}: {e}")

        time.sleep(3)

with open(out_csv, "w", newline="", encoding="utf-8-sig") as cf:
    writer = csv.writer(cf)
    writer.writerow(["subject", "predicate", "object", "chunk_id", "source", "tier", "version_date", "citation", "niveau", "extractor", "model"])
    for r in extracted:
        writer.writerow([
            r["subject"], r["predicate"], r["object"],
            r["chunk_id"], r["source"], r["tier"],
            r["version_date"], r["citation"], r["niveau"],
            r["extractor"], r["model"]
        ])

print(f"\nDone! Total triples saved: {len(extracted)} in {out_jsonl} and {out_csv}")