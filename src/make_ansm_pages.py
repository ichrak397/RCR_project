"""Records ANSM (solution de repli du plan: un record par PAGE du Thésaurus et des index).
Le texte de chaque page est conservé tel quel (conditions ANSM: information non altérée);
seuls les en-têtes/pieds de page répétés sont retirés.
Sortie: data/records/ansm_records.jsonl  et  data/records/foreign_records_with_ansm.jsonl
Usage:  python src/make_ansm_pages.py"""
import json, re, pathlib
from collections import Counter
try:
    import pymupdf as fitz
except ImportError:
    import fitz

RAW = pathlib.Path("data/raw/foreign")
OUT = pathlib.Path("data/records/ansm_records.jsonl")
BASE = pathlib.Path("data/records/foreign_records.jsonl")
MERGED = pathlib.Path("data/records/foreign_records_with_ansm.jsonl")
URL = "https://ansm.sante.fr/documents/reference/thesaurus-des-interactions-medicamenteuses-1"
COLLECTED = "2026-11-13"
PROTEGE = ("contre-indication", "association déconseillée",
           "précaution d'emploi", "à prendre en compte")

# fichier -> (préfixe chunk_id, section, version_date)
FILES = {
    "thesaurus_ansm_2026.pdf": ("ansm_thesaurus", "Interactions", "2024-06-07"),
    "index_substances_ansm_2026.pdf": ("ansm_index_substances", "Autre", "2023-09-15"),
    "index_classes_ansm_2026.pdf": ("ansm_index_classes", "Autre", "2023-09-15"),
}
REQUIRED = ["chunk_id", "drug", "text", "source_name", "tier", "url", "file",
            "section", "language", "version_date", "collected"]


def repeated_lines(pages):
    """Lignes répétées en tête/pied sur >= 60 % des pages (hors niveaux d'interaction)."""
    n = len(pages)
    c = Counter()
    for p in pages:
        lines = [l.strip() for l in p.splitlines() if l.strip()]
        for l in set(lines[:3] + lines[-3:]):
            c[l] += 1
    return {l for l, k in c.items()
            if n >= 5 and k >= 0.6 * n and len(l) < 100
            and not any(x in l.lower() for x in PROTEGE)}


def clean_page(text, repeated):
    out = []
    for l in text.splitlines():
        s = l.strip()
        if s in repeated:
            continue
        if re.fullmatch(r"(page\s*)?\d+\s*(/|sur|of)?\s*\d*", s, re.I):
            continue
        out.append(l.rstrip())
    return "\n".join(out).strip()


records = []
for fname, (prefix, section, vdate) in FILES.items():
    pdf = RAW / fname
    if not pdf.exists():
        print("MANQUE:", pdf)
        continue
    doc = fitz.open(pdf)
    pages = [p.get_text() for p in doc]
    rep = repeated_lines(pages)
    kept = 0
    for i, raw in enumerate(pages, 1):
        text = clean_page(raw, rep)
        if len(text.split()) < 5:
            continue
        records.append({
            "chunk_id": f"{prefix}_p{i:03d}",
            "drug": "thesaurus_ansm" if "thesaurus" in fname else "index_ansm",
            "text": text,
            "source_name": "ANSM",
            "tier": 3,
            "url": URL,
            "file": fname,
            "section": section,
            "language": "fr",
            "version_date": vdate,
            "collected": COLLECTED,
            "heading": f"page {i}",
        })
        kept += 1
    print(f"{fname}: {kept} pages -> records")

with open(OUT, "w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
if BASE.exists():
    with open(MERGED, "w", encoding="utf-8") as fh:
        for src in (BASE, OUT):
            for line in open(src, encoding="utf-8"):
                fh.write(line if line.endswith("\n") else line + "\n")

ids = [r["chunk_id"] for r in records]
pb = [f"{r['chunk_id']}: champ manquant" for r in records for k in REQUIRED if k not in r]
if len(ids) != len(set(ids)):
    pb.append("chunk_id en double")
print(f"Fini: {len(records)} lignes dans {OUT}" + (f" ; fusion: {MERGED}" if BASE.exists() else ""))
print("Validation:", "OK" if not pb else pb[:5])