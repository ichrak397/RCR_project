import pandas as pd

XLSX = "data/raw/foreign/ema_medicines_report_2026-11.xlsx"

df = pd.read_excel(XLSX, header=8)   # le tableau commence à la 9e ligne
df.columns = [str(c).replace("\n", " ").strip() for c in df.columns]
df = df[df["Category"] == "Human"].copy()
INN = "International non-proprietary name (INN) / common name"
df["els"] = df[INN].fillna("").str.lower().apply(
    lambda s: [x.strip() for x in s.split(";") if x.strip()])

DRUGS = [
    ("paracetamol", ["paracetamol"]), ("ibuprofene", ["ibuprofen"]),
    ("diclofenac", ["diclofenac"]), ("ketoprofene", ["ketoprofen"]),
    ("naproxene", ["naproxen"]), ("acide_acetylsalicylique", ["acetylsalicylic"]),
    ("meloxicam", ["meloxicam"]), ("piroxicam", ["piroxicam"]),
    ("celecoxib", ["celecoxib"]), ("tramadol", ["tramadol"]),
    ("paracetamol_codeine", ["paracetamol", "codeine"]), ("nefopam", ["nefopam"]),
    ("amoxicilline", ["amoxicillin"]),
    ("amoxicilline_acide_clavulanique", ["amoxicillin", "clavulan"]),
    ("cefixime", ["cefixime"]), ("cefuroxime", ["cefuroxime"]),
    ("ceftriaxone", ["ceftriaxone"]), ("azithromycine", ["azithromycin"]),
    ("clarithromycine", ["clarithromycin"]), ("ciprofloxacine", ["ciprofloxacin"]),
    ("levofloxacine", ["levofloxacin"]), ("doxycycline", ["doxycycline"]),
    ("cotrimoxazole", ["sulfamethoxazole", "trimethoprim"]),
    ("metronidazole", ["metronidazole"]), ("gentamicine", ["gentamicin"]),
    ("clindamycine", ["clindamycin"]), ("amlodipine", ["amlodipine"]),
    ("nifedipine", ["nifedipine"]), ("perindopril", ["perindopril"]),
    ("ramipril", ["ramipril"]), ("enalapril", ["enalapril"]),
    ("losartan", ["losartan"]), ("valsartan", ["valsartan"]),
    ("bisoprolol", ["bisoprolol"]), ("atenolol", ["atenolol"]),
    ("nebivolol", ["nebivolol"]), ("hydrochlorothiazide", ["hydrochlorothiazide"]),
    ("indapamide", ["indapamide"]), ("spironolactone", ["spironolactone"]),
    ("methyldopa", ["methyldopa"]),
]

rows = []
for slug, words in DRUGS:
    found = False
    for _, r in df.iterrows():
        els = r["els"]
        if all(any(e.startswith(w) for e in els) for w in words):
            found = True
            rows.append(dict(
                drug=slug, ema_trouve="oui",
                type="substance seule" if len(els) == len(words) else "association",
                medicine=r["Name of medicine"], status=r["Medicine status"],
                inn=r[INN], atc=r["ATC code (human)"],
                last_updated=r["Last updated date"], url=r["Medicine URL"]))
    if not found:
        rows.append(dict(drug=slug, ema_trouve="non", type="", medicine="",
                         status="", inn="", atc="", last_updated="", url=""))

res = pd.DataFrame(rows)
res.to_csv("data/ema_matches.csv", index=False, encoding="utf-8-sig")
print(res.groupby("drug")["ema_trouve"].first().value_counts())