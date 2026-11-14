
from pathlib import Path
import csv
import shutil
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = ROOT / "data" / "raw" / "foreign"
TEXT_DIR = ROOT / "data" / "text" / "foreign"
CSV_FILE = ROOT / "docs" / "provenance.csv"

# Read existing provenance without deleting any rows
with CSV_FILE.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fieldnames = list(reader.fieldnames or [])
    rows = list(reader)

# Keep the original columns and add the new ones
new_columns = ["language", "raw_file", "cleaned_file"]

for column in new_columns:
    if column not in fieldnames:
        fieldnames.append(column)

# Prevent adding the same cleaned document twice
already_added = {
    row.get("cleaned_file", "").strip()
    for row in rows
}

added = 0
unmatched = []

for txt_file in sorted(TEXT_DIR.glob("*.txt")):

    if txt_file.name == "_cleaning_report.csv":
        continue

    stem = txt_file.stem
    raw_file = next(
        (p for p in RAW_DIR.glob(stem + ".*") if p.is_file()),
        None
    )

    if raw_file is None:
        unmatched.append(txt_file.name)
        continue

    # Identify the institution
    if "dailymed" in stem:
        source = "FDA DailyMed"
        language = "English (to verify)"

    elif "ansm" in stem or "thesaurus" in stem:
        source = "ANSM Thesaurus"
        language = "French (to verify)"

    elif "ema" in stem:
        source = "EMA"
        language = "To verify"

    else:
        source = "Foreign source - to verify"
        language = "To verify"

    # Identify the drug or document
    if stem.startswith("ema_medicines_report"):
        drug = "EMA medicines report"
    elif stem.startswith("index_classes"):
        drug = "ANSM index of classes"
    elif stem.startswith("index_substances"):
        drug = "ANSM index of substances"
    elif stem.startswith("thesaurus"):
        drug = "Multiple substances - interactions"
    else:
        drug = stem.split("_dailymed_")[0]
        drug = drug.split("_ema_")[0]

    relative_raw = raw_file.relative_to(ROOT).as_posix()
    relative_txt = txt_file.relative_to(ROOT).as_posix()

    if relative_txt in already_added:
        continue

    download_date = datetime.fromtimestamp(
        raw_file.stat().st_mtime
    ).strftime("%Y-%m-%d")

    rows.append({
        "drug": drug,
        "source name": source,
        "tier": "3",
        "URL": "To complete",
        "download date": download_date,
        "terms of use": "To verify",
        "language": language,
        "raw_file": relative_raw,
        "cleaned_file": relative_txt
    })

    already_added.add(relative_txt)
    added += 1

# Create a backup before updating the CSV
backup = CSV_FILE.with_name("provenance_backup_before_p3.csv")
shutil.copy2(CSV_FILE, backup)

# Save all old and new rows
with CSV_FILE.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=fieldnames,
        extrasaction="ignore"
    )
    writer.writeheader()
    writer.writerows(rows)

print(f"Added {added} foreign document(s).")
print(f"Unmatched cleaned files: {len(unmatched)}")

for name in unmatched:
    print("Missing original file:", name)

print("Updated:", CSV_FILE)
print("Backup:", backup)
