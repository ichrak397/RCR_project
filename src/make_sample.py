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
    (r"^do not use", "Contre-indications"),                 # OTC "Drug Facts"
    (r"contraindication", "Contre-indications"),
    (r"indication|^uses?$|^purposes?$", "Indications"),
    (r"dosage forms", "Formes et dosages"),
    (r"posology|dosage|^directions$", "Posologie"),
    (r"interaction", "Interactions"),
    (r"adverse reaction|undesirable effect|side effect", "Effets indésirables"),
    (r"what .* is used for", "Indications"),
    (r"how to take|how to use", "Posologie"),
    (r"what you need to know", "Mises en garde"),
    (r"excipients|shelf life|nature and contents|storage|disposal|container|how supplied|how to store|contents of the pack",
     "Conservation et présentation"),
    (r"warning|precaution|^ask a doctor|^stop use|^when using", "Mises en garde"),
    (r"pregnan|lactation|specific population", "Populations particulières"),
    (r"overdos", "Surdosage"),
    (r"clinical studies", "Études cliniques"),
    (r"patient counseling|medication guide|patient information|information for patients",
     "Information patient"),
    (r"ability to drive", "Effets sur la conduite"),
    (r"pharmacodynamic|pharmacokinetic|pharmacolog|mechanism of action|microbiology",
     "Pharmacologie"),
    (r"carcinogenesis|preclinical|toxicolog", "Sécurité préclinique"),
    (r"name of the medicinal|composition|description|active ingredient|inactive ingredient",
     "Composition"),
    (r"^annex|labelling|package leaflet|^preamble$|^other information|^questions|references|package label|abuse|dependence|controlled substance", "Autre"),
]
# DailyMed Rx: les sous-rubriques x.y héritent de la rubrique x
DM_NUM = {"1": "Indications", "2": "Posologie", "4": "Contre-indications",
          "5": "Mises en garde", "6": "Effets indésirables", "7": "Interactions",
          "8": "Populations particulières", "10": "Surdosage", "11": "Composition",
          "3": "Formes et dosages", "9": "Autre", "12": "Pharmacologie", "13": "Sécurité préclinique", "14": "Études cliniques", "15": "Autre", "17": "Information patient",
          "16": "Conservation et présentation"}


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
    """Extract label update date and convert it to YYYY-MM-DD."""
    if "=" not in txt:
        return None

    val = txt.split("=", 1)[1].split(";")[0].strip()
    val = re.sub(r"([A-Za-z]+)(\d)", r"\1 \2", val)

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