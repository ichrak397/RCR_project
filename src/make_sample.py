"""Échantillon de 5 médicaments au format de chunk partagé (docs/chunk_format.md).
Une ligne JSON par rubrique. Utilise split_sections() de sections_lib.py et
les métadonnées de data/provenance_foreign.csv.
Sortie: data/samples/foreign_sample_5drugs.jsonl"""
import csv, json, re, sys, pathlib, unicodedata
from collections import Counter
from datetime import datetime
from sections_lib import doc_type, split_sections

CLEAN = pathlib.Path("data/clean")
PROV = pathlib.Path("data/provenance_foreign.csv")
# python src/make_sample.py        -> échantillon de 5 médicaments
# python src/make_sample.py all    -> tous les médicaments (DailyMed + EMA)
ALL = len(sys.argv) > 1 and sys.argv[1] == "all"
OUT = pathlib.Path("data/records/foreign_records.jsonl" if ALL
                   else "data/samples/foreign_sample_5drugs.jsonl")
OUT.parent.mkdir(parents=True, exist_ok=True)

SAMPLE = ["paracetamol", "amoxicilline", "enalapril",
          "spironolactone", "hydrochlorothiazide"]
INCLUDE_HEADING = True   # champ en plus "heading" = titre original (mettre False pour le retirer)

REQUIRED = ["chunk_id", "drug", "text", "source_name", "tier", "url", "file",
            "section", "language", "version_date", "collected"]

# Noms de rubriques normalisés (français), pour comparer les sources entre elles.
# L'ordre compte: "contraindications" avant "indications".
CANON = [
    (r"contraindication", "Contre-indications"),
    (r"indication|^uses?$|^purposes?$", "Indications"),
    (r"posology|dosage|^directions$", "Posologie"),
    (r"interaction", "Interactions"),
    (r"adverse reaction|undesirable effect|side effect", "Effets indésirables"),
    (r"warning|precaution|^do not use|^ask a doctor|^stop use|^when using", "Mises en garde"),
    (r"pregnan|lactation|specific population", "Populations particulières"),
    (r"overdos", "Surdosage"),
    (r"name of the medicinal|composition|description|active ingredient|inactive ingredient",
     "Composition"),
    (r"^preamble$|^other information|^questions", "Autre"),
]
# DailyMed Rx: les sous-rubriques x.y héritent de la rubrique x
DM_NUM = {"1": "Indications", "2": "Posologie", "4": "Contre-indications",
          "5": "Mises en garde", "6": "Effets indésirables", "7": "Interactions",
          "8": "Populations particulières", "10": "Surdosage", "11": "Composition"}


def canon(heading, dtype):
    low = heading.lower()
    for pat, name in CANON:
        if re.search(pat, low):
            return name
    if dtype == "dailymed_rx":
        m = re.match(r"(\d{1,2})(?:\.\d+)?\s", heading)
        if m and m.group(1) in DM_NUM:
            return DM_NUM[m.group(1)]
    return heading


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40]


def iso(txt):
    """'label_last_updated=November 11, 2026' ou 'ema_page_last_updated=25/09/2025' -> 'AAAA-MM-JJ' ou None."""
    if "=" not in txt:
        return None
    val = txt.split("=", 1)[1].split(";")[0].strip()
    for fmt in ("%B %d, %Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(val, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


rows = [r for r in csv.DictReader(open(PROV, encoding="utf-8"))
        if (ALL or r["drug"] in SAMPLE) and r["source_name"] in ("DailyMed", "EMA")
        and r.get("fichier")]
records, counter = [], Counter()
for r in rows:
    txt_path = CLEAN / f"{r['fichier'].rsplit('.', 1)[0]}.txt"
    if not txt_path.exists():
        print("MANQUE:", txt_path)
        continue
    text = txt_path.read_text(encoding="utf-8", errors="ignore")
    dt = doc_type(txt_path.name, text)
    secs = split_sections(text, dt)
    src = r["source_name"].lower()
    for heading, body in secs:
        section = canon(heading, dt)
        prefix = f"{r['drug']}_{src}_{slug(section)}"
        counter[prefix] += 1
        rec = {
            "chunk_id": f"{prefix}_{counter[prefix]:03d}",
            "drug": r["drug"],
            "text": body,
            "source_name": r["source_name"],
            "tier": int(r["tier"]),
            "url": r["url"],
            "file": txt_path.name,
            "section": section,
            "language": r["language"],
            "version_date": iso(r["terms_of_use"]),
            "collected": r["download_date"],
        }
        if INCLUDE_HEADING:
            rec["heading"] = heading
        if r["drug"] == "enalapril" and r["source_name"] == "EMA":
            rec["population"] = "pediatric"      # Aqumeldi: pédiatrique seulement
        records.append(rec)
    print(f"{txt_path.name}: {len(secs)} rubriques ({dt})")

with open(OUT, "w", encoding="utf-8") as fh:
    for rec in records:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

# --- mini-validation (règles de la section 8 de chunk_format.md) ---
ids = [x["chunk_id"] for x in records]
problemes = []
for x in records:
    for k in REQUIRED:
        if k not in x:
            problemes.append(f"{x['chunk_id']}: champ manquant {k}")
    if not str(x["text"]).strip():
        problemes.append(f"{x['chunk_id']}: texte vide")
    if x["tier"] not in (1, 2, 3, 4):
        problemes.append(f"{x['chunk_id']}: tier invalide")
    if x["language"] not in ("fr", "en"):
        problemes.append(f"{x['chunk_id']}: langue invalide")
if len(ids) != len(set(ids)):
    problemes.append("chunk_id en double")
print(f"Fini: {len(records)} lignes dans {OUT}")
print("Validation:", "OK" if not problemes else problemes)