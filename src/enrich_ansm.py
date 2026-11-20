"""
enrich_ansm.py
Ajoute aux records ANSM par interaction:
  - drugs : tous les medicaments concernes, format "|ibuprofene|diclofenac|"
            (les records de classe portaient seulement "classe_...": un filtre par medicament ne les trouvait pas)
  - page  : numero de page du Thesaurus (retrouve dans ansm_records.jsonl), null si introuvable
  - file  : nom reel du PDF
Ajoute aussi "drugs" aux records DailyMed/EMA, puis reecrit foreign_records_final.jsonl.

Usage:  python src/enrich_ansm.py thesaurus_ansm_2024-06.pdf
Sauvegardes (.bak) des fichiers modifies creees avant.
"""
import json, re, sys, shutil, unicodedata
from pathlib import Path

REC = Path("data/records")
pdf_name = sys.argv[1] if len(sys.argv) > 1 else "thesaurus_ansm_2024-06.pdf"

CLASSES = {
 "ADSORBANTS": "acide_acetylsalicylique atenolol ciprofloxacine clindamycine doxycycline levofloxacine",
 "AMINOSIDES": "gentamicine",
 "ANALGÉSIQUES MORPHINIQUES AGONISTES": "paracetamol_codeine tramadol",
 "ANALGÉSIQUES MORPHINIQUES DE PALIER II": "paracetamol_codeine tramadol",
 "ANTABUSE (RÉACTION)": "metronidazole",
 "ANTAGONISTES DES CANAUX CALCIQUES": "amlodipine nifedipine",
 "ANTAGONISTES DES RÉCEPTEURS DE L'ANGIOTENSINE II": "losartan valsartan",
 "ANTI-INFECTIEUX ET HEMOSTASE": "ceftriaxone clindamycine",
 "ANTI-INFLAMMATOIRES NON STÉROÏDIENS": "celecoxib diclofenac ibuprofene ketoprofene meloxicam naproxene piroxicam",
 "ANTIAGRÉGANTS PLAQUETTAIRES": "acide_acetylsalicylique",
 "ANTIHYPERTENSEURS CENTRAUX": "methyldopa",
 "ANTIHYPERTENSEURS SAUF ALPHA-BLOQUANTS": "amlodipine atenolol bisoprolol enalapril hydrochlorothiazide indapamide losartan methyldopa nebivolol nifedipine perindopril ramipril spironolactone valsartan",
 "ANTITUSSIFS MORPHINIQUES VRAIS": "paracetamol_codeine",
 "BRADYCARDISANTS": "atenolol bisoprolol nebivolol",
 "BÊTA-BLOQUANTS (SAUF ESMOLOL ET SOTALOL) (Y COMPRIS COLLYRES": "atenolol bisoprolol nebivolol",
 "BÊTA-BLOQUANTS (SAUF ESMOLOL) (Y COMPRIS COLLYRES)": "atenolol bisoprolol nebivolol",
 "BÊTA-BLOQUANTS DANS L'INSUFFISANCE CARDIAQUE": "bisoprolol nebivolol",
 "CYCLINES": "doxycycline",
 "DIHYDROPYRIDINES": "amlodipine nifedipine",
 "DIURÉTIQUES": "hydrochlorothiazide indapamide spironolactone",
 "DIURÉTIQUES HYPOKALIÉMIANTS": "hydrochlorothiazide indapamide",
 "DIURÉTIQUES THIAZIDIQUES ET APPARENTÉS": "hydrochlorothiazide indapamide",
 "DIURÉTIQUES ÉPARGNEURS DE POTASSIUM (SEULS OU ASSOCIÉS)": "spironolactone",
 "FLUOROQUINOLONES": "ciprofloxacine levofloxacine",
 "HYPERKALIÉMIANTS": "celecoxib cotrimoxazole diclofenac enalapril ibuprofene ketoprofene losartan meloxicam naproxene perindopril piroxicam ramipril spironolactone valsartan",
 "HYPOKALIÉMIANTS": "hydrochlorothiazide indapamide",
 "HYPONATRÉMIANTS": "hydrochlorothiazide indapamide spironolactone",
 "INHIBITEURS DE L'ENZYME DE CONVERSION": "enalapril perindopril ramipril",
 "INHIBITEURS PUISSANTS DU CYP3A4": "clarithromycine",
 "LINCOSANIDES": "clindamycine",
 "MACROLIDES (SAUF SPIRAMYCINE)": "azithromycine clarithromycine",
 "MORPHINIQUES": "paracetamol_codeine tramadol",
 "MÉDICAMENTS ABAISSANT LA PRESSION ARTÉRIELLE": "amlodipine atenolol bisoprolol enalapril hydrochlorothiazide indapamide losartan methyldopa nebivolol nifedipine perindopril ramipril spironolactone valsartan",
 "MÉDICAMENTS ABAISSANT LE SEUIL ÉPILEPTOGÈNE": "ciprofloxacine levofloxacine tramadol",
 "MÉDICAMENTS ATROPINIQUES": "nefopam",
 "MÉDICAMENTS MÉTHÉMOGLOBINISANTS": "cotrimoxazole",
 "MÉDICAMENTS NÉPHROTOXIQUES": "gentamicine",
 "MÉDICAMENTS OTOTOXIQUES": "gentamicine",
 "MÉDICAMENTS SÉDATIFS": "methyldopa nefopam paracetamol_codeine tramadol",
 "MÉDICAMENTS À L'ORIGINE D'UN SYNDROME SÉROTONINERGIQUE": "tramadol",
 "MÉDICAMENTS À L'ORIGINE D'UNE HYPOTENSION ORTHOSTATIQUE": "perindopril",
 "MÉDICAMENTS, BRADYKININE ET ANGIO-ŒDÈME": "enalapril losartan perindopril ramipril valsartan",
 "PÉNICILLINES": "amoxicilline",
 "PÉNICILLINES A": "amoxicilline",
 "SULFAMIDES ANTIBACTÉRIENS": "cotrimoxazole",
}
# fichier EMA qui concerne deux medicaments
SPECIAL = {"valsartan_amlodipine": "valsartan amlodipine"}

def slug(s):
    s = s.replace("Œ", "").replace("œ", "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")

CLASS_SLUGS = {"classe_" + slug(k): v.split() for k, v in CLASSES.items()}

def norm(t):
    return re.sub(r"\s+", " ", t).strip().lower()

def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

def save(p, rows):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def pipe(lst):
    return "|" + "|".join(sorted(set(lst))) + "|"

entries = load(REC / "ansm_entries.jsonl")
pages = [(r["heading"], norm(r["text"])) for r in load(REC / "ansm_records.jsonl")
         if r["chunk_id"].startswith("ansm_thesaurus_p")]

unmatched, no_page = set(), 0
for r in entries:
    d = str(r["drug"])
    if d.startswith("classe_"):
        drugs = []
        if d in CLASS_SLUGS:                      # correspondance exacte
            drugs = list(CLASS_SLUGS[d])
        else:                                     # nom de classe tronque: on cherche le debut
            for s, v in CLASS_SLUGS.items():
                if s.startswith(d):
                    drugs += v
        if not drugs:
            unmatched.add(d)
        r["drugs"] = pipe(drugs) if drugs else ""
    else:
        r["drugs"] = pipe(SPECIAL.get(d, d).split())
    # page: on cherche le debut de l'entree (sans la 1re ligne = titre du bloc)
    body = r["text"].split("\n", 1)[1] if "\n" in r["text"] else r["text"]
    snip = norm(body)[:110]
    r["page"] = None
    for h, t in pages:
        if snip and snip in t:
            r["page"] = int(re.sub(r"\D", "", h)); break
    if r["page"] is None:
        no_page += 1
    r["file"] = pdf_name

foreign = [r for r in load(REC / "foreign_records.jsonl")]
for r in foreign:
    d = str(r["drug"])
    r["drugs"] = pipe(SPECIAL.get(d, d).split())

for p in ("ansm_entries.jsonl", "foreign_records_final.jsonl"):
    if (REC / p).exists():
        shutil.copy(REC / p, REC / (p + ".bak"))
save(REC / "ansm_entries.jsonl", entries)
save(REC / "foreign_records_final.jsonl", foreign + entries)

print("ANSM:", len(entries), "| final:", len(foreign) + len(entries))
print("sans page:", no_page, "| classes sans correspondance:", len(unmatched))
for u in sorted(unmatched):
    print("   ", u)
ib = [r for r in entries if "|ibuprofene|" in r["drugs"]]
print("records ANSM pour ibuprofene:", len(ib))