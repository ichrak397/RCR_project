"""
check_ansm.py : controle rapide de data/records/ansm_entries.jsonl
Usage:  python src/check_ansm.py
"""
import json, sys, collections

sys.stdout.reconfigure(encoding="utf-8")
rs = [json.loads(l) for l in open("data/records/ansm_entries.jsonl", encoding="utf-8") if l.strip()]

print("records:", len(rs))
print("section / niveau:")
for k, v in sorted(collections.Counter((r["section"], r.get("niveau")) for r in rs).items(), key=lambda x: str(x)):
    print("  ", k, v)

no_drugs = [r for r in rs if not r.get("drugs")]
no_page = [r for r in rs if r.get("page") in (None, "")]
files = sorted(set(r["file"] for r in rs))
print("sans drugs:", len(no_drugs), "| sans page:", len(no_page), "| fichiers:", files)
for r in no_drugs[:5]:
    print("   sans drugs ->", r["drug"])

for name in ("ibuprofene", "enalapril"):
    inter = [r for r in rs if "|" + name + "|" in r.get("drugs", "") and r["section"] == "Interactions"]
    print(name, "- interactions:", len(inter), "| classes:",
          sum(1 for r in rs if "|" + name + "|" in r.get("drugs", "") and r["section"] == "Classes"))
    if inter:
        x = inter[0]
        print("   exemple:", x["chunk_id"], "| niveau:", x.get("niveau"), "| page:", x.get("page"))
        print("   ", x["text"][:200].replace("\n", " / "))

ok = not no_drugs and len(files) == 1
print("RESULTAT:", "OK" if ok else "A CORRIGER (drugs vide ou plusieurs noms de fichier)")