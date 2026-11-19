"""Contrôle rapide d'un fichier de records (JSONL au format chunk_format.md).
Usage: python src/stats_records.py [fichier.jsonl]"""
import json, sys, collections

path = sys.argv[1] if len(sys.argv) > 1 else "data/samples/foreign_sample_5drugs.jsonl"
rows = [json.loads(l) for l in open(path, encoding="utf-8")]
words = sorted(len(r["text"].split()) for r in rows)
print(f"{len(rows)} lignes | mots par ligne: min {words[0]}, médiane {words[len(words)//2]}, max {words[-1]}")
print("Lignes > 300 mots (P5 devra les découper):", sum(w > 300 for w in words))
print("\nLes 5 lignes les plus longues:")
for r in sorted(rows, key=lambda r: -len(r["text"].split()))[:5]:
    print(f"  {len(r['text'].split()):6d} mots | {r['drug']} | {r['source_name']} | "
          f"{r['section']} | {r.get('heading', '')[:60]}")

CANON = {"Indications", "Contre-indications", "Posologie", "Interactions",
         "Effets indésirables", "Mises en garde", "Populations particulières",
         "Surdosage", "Composition", "Autre", "Effets sur la conduite",
         "Pharmacologie", "Sécurité préclinique", "Conservation et présentation",
         "Études cliniques", "Information patient", "Formes et dosages"}
c = collections.Counter(r["section"] for r in rows)
print("\nRubriques normalisées:")
for k, v in sorted(c.items(), key=lambda x: -x[1]):
    if k in CANON:
        print(f"  {k}: {v}")
brut = collections.Counter(r.get("heading", r["section"]) for r in rows
                           if r["section"] not in CANON)
print(f"\nTitres NON normalisés ({sum(brut.values())} lignes), les plus fréquents:")
for k, v in brut.most_common(25):
    print(f"  {v:3d}  {k}")

CORE = ["Indications", "Contre-indications", "Posologie", "Interactions"]
par = collections.defaultdict(set)
for r in rows:
    par[(r["drug"], r["source_name"])].add(r["section"])
manque = {k: [s for s in CORE if s not in v] for k, v in par.items()}
manque = {k: v for k, v in manque.items() if v}
print("\nDocuments où il manque une rubrique clé:")
if not manque:
    print("  aucun")
for (d, s), v in sorted(manque.items()):
    print(f"  {d} ({s}): {', '.join(v)}")