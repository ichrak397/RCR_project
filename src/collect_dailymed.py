import requests, time, csv, datetime, pathlib

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
OUT = pathlib.Path("data/raw/foreign")
OUT.mkdir(parents=True, exist_ok=True)
today = datetime.date.today().isoformat()

# (nom dans drugs.csv, nom anglais pour DailyMed)
drugs = [("paracetamol", "acetaminophen"),
         ("ibuprofene", "ibuprofen"),
         ("amoxicilline", "amoxicillin")]

rows = []
for slug, en in drugs:
    try:
        r = requests.get(f"{BASE}/spls.json",
                         params={"drug_name": en, "pagesize": 3}, timeout=60)
        r.raise_for_status()
        data = r.json().get("data", [])
        if not data:
            rows.append([slug, "DailyMed", 3, "", today,
                         "AUCUN LABEL TROUVE", "en"])
            print(slug, "-> aucun label")
            continue

        setid = data[0]["setid"]
        print(slug, "->", data[0]["title"])

        pdf = requests.get(
            f"https://dailymed.nlm.nih.gov/dailymed/downloadpdffile.cfm?setId={setid}",
            timeout=120)
        pdf.raise_for_status()
        last_updated = pdf.headers.get("X-DAILYMED-LABEL-LAST-UPDATED", "")

        (OUT / f"{slug}_dailymed_{today[:4]}.pdf").write_bytes(pdf.content)
        rows.append([slug, "DailyMed", 3,
                     f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={setid}",
                     today,
                     f"label_last_updated={last_updated}; voir terms_log.md",
                     "en"])
    except Exception as e:
        print(slug, "-> ERREUR:", e)
        rows.append([slug, "DailyMed", 3, "", today, f"ERREUR: {e}", "en"])
    time.sleep(2)

with open("data/provenance_foreign.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["drug", "source_name", "tier", "url",
                "download_date", "terms_of_use", "language"])
    w.writerows(rows)

print("Fini")