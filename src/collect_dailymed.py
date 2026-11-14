import requests, time, csv, datetime, pathlib, re

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
OUT = pathlib.Path("data/raw/foreign")
OUT.mkdir(parents=True, exist_ok=True)
PROV = pathlib.Path("data/provenance_foreign.csv")
today = datetime.date.today().isoformat()
FIELDS = ["drug", "source_name", "tier", "url", "download_date",
          "terms_of_use", "language", "title"]

# (nom dans drugs.csv sans accents, nom anglais pour DailyMed)
DRUGS = [
    ("paracetamol", "acetaminophen"),
    ("ibuprofene", "ibuprofen"),
    ("diclofenac", "diclofenac"),
    ("ketoprofene", "ketoprofen"),
    ("naproxene", "naproxen"),
    ("acide_acetylsalicylique", "aspirin"),
    ("meloxicam", "meloxicam"),
    ("piroxicam", "piroxicam"),
    ("celecoxib", "celecoxib"),
    ("tramadol", "tramadol"),
    ("paracetamol_codeine", "acetaminophen and codeine"),
    ("nefopam", "nefopam"),
    ("amoxicilline", "amoxicillin"),
    ("amoxicilline_acide_clavulanique", "amoxicillin and clavulanate potassium"),
    ("cefixime", "cefixime"),
    ("cefuroxime", "cefuroxime"),
    ("ceftriaxone", "ceftriaxone"),
    ("azithromycine", "azithromycin"),
    ("clarithromycine", "clarithromycin"),
    ("ciprofloxacine", "ciprofloxacin"),
    ("levofloxacine", "levofloxacin"),
    ("doxycycline", "doxycycline"),
    ("cotrimoxazole", "sulfamethoxazole and trimethoprim"),
    ("metronidazole", "metronidazole"),
    ("gentamicine", "gentamicin"),
    ("clindamycine", "clindamycin"),
    ("amlodipine", "amlodipine"),
    ("nifedipine", "nifedipine"),
    ("perindopril", "perindopril"),
    ("ramipril", "ramipril"),
    ("enalapril", "enalapril"),
    ("losartan", "losartan"),
    ("valsartan", "valsartan"),
    ("bisoprolol", "bisoprolol"),
    ("atenolol", "atenolol"),
    ("nebivolol", "nebivolol"),
    ("hydrochlorothiazide", "hydrochlorothiazide"),
    ("indapamide", "indapamide"),
    ("spironolactone", "spironolactone"),
    ("methyldopa", "methyldopa"),
]

# Formes à écarter (gel, crème, collyre...): on veut les formes orales/injectables
EXCLURE = re.compile(
    r"\b(kit|gel|cream|ointment|ophthalmic|lotion|foam|topical|shampoo)\b")


def choisir(data, en):
    """Garde les labels dont le titre correspond au médicament demandé."""
    mots = [w for w in en.lower().split() if w != "and"]
    combo = " and " in en.lower()
    good = []
    for d in data:
        t = d["title"].lower()
        if EXCLURE.search(t):
            continue
        if combo:
            # médicament composé: tous les mots doivent être présents
            if all(w in t for w in mots):
                good.append(d)
        else:
            # médicament simple: le titre commence par son nom et n'est pas
            # une association ("... AND ...")
            if t.startswith(mots[0]) and " and " not in t:
                good.append(d)
    return good


# Reprise: on relit ce qui est déjà fait (pas de doublons)
rows = {}
if PROV.exists():
    with open(PROV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[r["drug"]] = r

for slug, en in DRUGS:
    pdf_path = OUT / f"{slug}_dailymed_{today[:4]}.pdf"
    if slug in rows and (pdf_path.exists()
                         or rows[slug]["terms_of_use"].startswith("AUCUN")):
        print(slug, "-> déjà fait, on saute")
        continue
    try:
        r = requests.get(f"{BASE}/spls.json",
                         params={"drug_name": en, "pagesize": 25}, timeout=60)
        r.raise_for_status()
        data = r.json().get("data", [])
        good = choisir(data, en)
        if not good:
            rows[slug] = dict(zip(FIELDS, [slug, "DailyMed", 3, "", today,
                                           "AUCUN LABEL TROUVE", "en", ""]))
            print(slug, "-> aucun label")
        else:
            setid = good[0]["setid"]
            title = good[0]["title"]
            pdf = requests.get(
                f"https://dailymed.nlm.nih.gov/dailymed/downloadpdffile.cfm?setId={setid}",
                timeout=120)
            pdf.raise_for_status()
            last_updated = pdf.headers.get("X-DAILYMED-LABEL-LAST-UPDATED", "")
            pdf_path.write_bytes(pdf.content)
            rows[slug] = dict(zip(FIELDS, [
                slug, "DailyMed", 3,
                f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={setid}",
                today,
                f"label_last_updated={last_updated}; voir terms_log.md",
                "en", title]))
            print(slug, "->", title)
    except Exception as e:
        print(slug, "-> ERREUR:", e)
        rows[slug] = dict(zip(FIELDS, [slug, "DailyMed", 3, "", today,
                                       f"ERREUR: {e}", "en", ""]))
    time.sleep(2)

with open(PROV, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows.values())

print("Fini:", len(rows), "médicaments traités")