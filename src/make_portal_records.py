"""Records des PORTAILS (Pharm'Net, dzair-pharma) au format chunk_format.md.
Un record par rubrique [Titre] (dzair-pharma) ou un record par fiche (Pharm'Net).
Entrée : data/clean/portals/<portail>/*.txt  (sinon data/raw/portals/<portail>/*.txt)
Sortie : data/records/portal_records.jsonl
         et data/records/foreign_records_final_all.jsonl (= foreign_records_final + portals)
Usage  : python src/make_portal_records.py [dossier_data]   (défaut: data)
"""
import json, re, sys, pathlib, unicodedata, datetime
from collections import Counter

DATA = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "data")
OUT = DATA / "records" / "portal_records.jsonl"
FINAL_IN = DATA / "records" / "foreign_records_final.jsonl"
FINAL_OUT = DATA / "records" / "foreign_records_final_all.jsonl"

PORTALS = {"pharmnet": "Pharm'Net", "dzair_pharma": "dzair-pharma"}
REQUIRED = ["chunk_id", "drug", "text", "source_name", "tier", "url", "file",
            "section", "language", "version_date", "collected"]
MISSING = "médicament non disponible ou fiche incomplète"


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.split(r"_?\(", s)[0]                 # "cotrimoxazole_(sulfa...)" -> "cotrimoxazole"
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s.replace("_et_", "_")               # paracetamol_et_codeine -> paracetamol_codeine


def files_of(folder):
    clean = DATA / "clean" / "portals" / folder
    raw = DATA / "raw" / "portals" / folder
    base = clean if clean.is_dir() and any(clean.glob("*.txt")) else raw
    return sorted(base.glob("*.txt"))


def split_blocks(text):
    """[Titre] -> nouveau bloc ; tout ce qui précède = 'Fiche'."""
    blocks, cur, buf = [], "Fiche", []
    for line in text.splitlines():
        m = re.fullmatch(r"\s*\[(.+?)\]\s*", line)
        if m:
            blocks.append((cur, "\n".join(buf).strip()))
            cur, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    blocks.append((cur, "\n".join(buf).strip()))
    return [(h, b) for h, b in blocks if len(b.split()) >= 3]


records, counter = [], Counter()
for folder, source in PORTALS.items():
    for path in files_of(folder):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if MISSING in text.lower():
            print("IGNORÉ (fiche vide):", path.name)
            continue
        m = re.search(r"^URL\s*:\s*(\S+)", text, re.M)
        url = m.group(1) if m else ""
        collected = datetime.date.fromtimestamp(path.stat().st_mtime).isoformat()
        drug = slug(path.name.rsplit("_" + folder, 1)[0])
        # l'en-tête "--- Données pour ... ---", "Source :" et "URL :" ne sont pas du contenu
        body = "\n".join(l for l in text.splitlines()
                         if not l.startswith(("--- Données", "Source :", "URL :")))
        for heading, block in split_blocks(body):
            prefix = f"{drug}_{folder}"
            counter[prefix] += 1
            records.append({
                "chunk_id": f"{prefix}_{counter[prefix]:03d}",
                "drug": drug,
                "text": block,
                "source_name": source,
                "tier": 4,
                "url": url,
                "file": path.name,
                "section": "Autre",
                "language": "fr",
                "version_date": None,      # les portails n'affichent pas de date de version
                "collected": collected,
                "heading": heading,
            })

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    for r in records:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")

if FINAL_IN.exists():
    with open(FINAL_OUT, "w", encoding="utf-8", newline="\n") as fh:
        for p in (FINAL_IN, OUT):
            for line in open(p, encoding="utf-8"):
                if line.strip():
                    fh.write(line.rstrip("\n") + "\n")
    print("Fusion:", FINAL_OUT)

ids = [r["chunk_id"] for r in records]
pb = [f"{r['chunk_id']}: {k}" for r in records for k in REQUIRED if k not in r]
if len(ids) != len(set(ids)):
    pb.append("chunk_id en double")
print(f"{len(records)} records, {len({r['drug'] for r in records})} médicaments -> {OUT}")
print("Validation:", "OK" if not pb else pb[:5])