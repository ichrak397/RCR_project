import csv
import json
import os

gold_path = "tests/gold_triples.csv"
with open(gold_path, encoding="utf-8-sig") as f:
    gold_rows = list(csv.DictReader(f))


pred_path = "data/graph/triples_llm_antibiotiques_p4.jsonl"
with open(pred_path, encoding="utf-8") as f:
    pred_rows = [json.loads(line) for line in f if line.strip()]

gold_chunks = {r["chunk_id"] for r in gold_rows}
pred_on_gold_chunks = [r for r in pred_rows if r["chunk_id"] in gold_chunks]

gold_set = {(r["subject"], r["predicate"], r["object"]) for r in gold_rows}
pred_set = {(r["subject"], r["predicate"], r["object"]) for r in pred_on_gold_chunks}


tp = len(gold_set & pred_set)  
fp = len(pred_set - gold_set)  
fn = len(gold_set - pred_set)  


precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0


report = f"""=== Évaluation chiffrée (P4 - Antibiotiques LLM) ===
- Triplets Gold Standard      : {len(gold_set)}
- Triplets prédits (sur gold) : {len(pred_set)}
- Vrais Positifs (TP)         : {tp}
- Faux Positifs (FP)          : {fp}
- Faux Négatifs (FN)          : {fn}
-----------------------------------------------------
- Précision                   : {precision:.2%}
- Rappel (Recall)             : {recall:.2%}
- Score F1                    : {f1:.2%}
=====================================================
"""

print(report)


os.makedirs("docs", exist_ok=True)
with open("docs/evaluation_p4.txt", "w", encoding="utf-8") as out:
    out.write(report)

print("Résultat enregistré dans : docs/evaluation_p4.txt")