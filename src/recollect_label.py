"""Re-télécharge le label DailyMed d'UN médicament en choisissant un label dont le texte
contient bien les titres de rubriques (INDICATIONS AND USAGE).
Usage:  python src/recollect_label.py celecoxib celecoxib
        (arguments: nom_slug  nom_anglais_DailyMed)
Met à jour data/raw/foreign/<slug>_dailymed_2026.pdf et la ligne de data/provenance_foreign.csv.
Ensuite: python src/clean_foreign.py ; python src/make_sample.py all"""
import re, sys, time, datetime, pathlib
import pandas as pd
import requests
try:
    import pymupdf as fitz
except ImportError:
    import fitz

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
OUT = pathlib.Path("data/raw/foreign")
PROV = pathlib.Path("data/provenance_foreign.csv")
HEAD = re.compile(r"^\s*(?:\d{1,2}\s+)?INDICATIONS(?: AND| &) USAGE\s*:?\s*$", re.I | re.M)
EXCL = re.compile(r"\b(kit|gel|cream|ointment|ophthalmic|lotion|foam|topical|shampoo)\b")


def has_headings(pdf_bytes):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = "\n".join(p.get_text() for p in doc)
    return bool(HEAD.search(text)), len(doc)


def update_provenance(slug, setid, title, last_updated):
    p = pd.read_csv(PROV)
    m = (p["drug"] == slug) & (p["source_name"] == "DailyMed")
    p.loc[m, "url"] = f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={setid}"
    p.loc[m, "download_date"] = datetime.date.today().isoformat()
    p.loc[m, "terms_of_use"] = f"label_last_updated={last_updated}; voir terms_log.md"
    p.loc[m, "title"] = title
    p.to_csv(PROV, index=False, encoding="utf-8")


def main():
    slug, en = sys.argv[1], sys.argv[2].lower()
    r = requests.get(f"{BASE}/spls.json", params={"drug_name": en, "pagesize": 40}, timeout=60)
    r.raise_for_status()
    cands = [d for d in r.json().get("data", [])
             if d["title"].lower().startswith(en) and " and " not in d["title"].lower()
             and not EXCL.search(d["title"].lower())]
    print(len(cands), "labels candidats pour", en)
    for d in cands[:12]:
        pdf = requests.get("https://dailymed.nlm.nih.gov/dailymed/downloadpdffile.cfm",
                           params={"setId": d["setid"]}, timeout=120)
        pdf.raise_for_status()
        ok, n_pages = has_headings(pdf.content)
        print(("OK  " if ok else "NON "), n_pages, "pages |", d["title"][:90])
        if ok:
            (OUT / f"{slug}_dailymed_2026.pdf").write_bytes(pdf.content)
            update_provenance(slug, d["setid"], d["title"],
                              pdf.headers.get("X-DAILYMED-LABEL-LAST-UPDATED", ""))
            print("-> choisi:", d["title"])
            return
        time.sleep(2)
    print("Aucun label avec titres de rubriques trouvé parmi les candidats.")


if __name__ == "__main__":
    main()