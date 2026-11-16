import pandas as pd, pathlib

RAW = pathlib.Path("data/raw/foreign")
p = pd.read_csv("data/provenance_foreign.csv")

# تاريخ "Last updated" في صفحة EMA (من ema_matches.csv وصفحة CoAprovel)
EMA_DATES = {
    "hydrochlorothiazide": "25/09/2025",
    "amlodipine": "19/11/2025",
    "valsartan": "19/11/2025",
    "spironolactone": "14/07/2026",
    "enalapril": "21/10/2025",
}
EMA_FILES = {
    "hydrochlorothiazide": "hydrochlorothiazide_ema_2026.pdf",
    "amlodipine": "valsartan_amlodipine_ema_2026.pdf",
    "valsartan": "valsartan_amlodipine_ema_2026.pdf",
    "spironolactone": "spironolactone_ema_2026.pdf",
    "enalapril": "enalapril_ema_2026.pdf",
}

def fichier(r):
    s = r["source_name"]
    if s == "DailyMed":
        return "" if str(r["terms_of_use"]).startswith("AUCUN") else f"{r['drug']}_dailymed_2026.pdf"
    if s == "EMA":
        return EMA_FILES[r["drug"]]
    return "thesaurus_ansm_2024-06.pdf"

p["fichier"] = p.apply(fichier, axis=1)
m = p.source_name == "EMA"
p.loc[m, "terms_of_use"] = p[m]["drug"].map(
    lambda d: f"ema_page_last_updated={EMA_DATES[d]}; voir terms_log.md")
p["fichier_present"] = p["fichier"].apply(
    lambda f: "" if f == "" else ("oui" if (RAW / f).exists() else "NON"))

p.to_csv("data/provenance_foreign.csv", index=False, encoding="utf-8")
print(p["fichier_present"].value_counts())
print(p[p.fichier_present == "NON"][["drug", "source_name", "fichier"]])