
import csv
import re
import sys
from pathlib import Path

NUM = r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?"

PATTERNS = {
    "indications": [
        r"indications?\s*(?:and|&)\s*usage",
        r"therapeutic\s+indications",
        r"^indications?\b",
    ],
    "contre_indications": [
        r"contra-?indications?",
    ],
    "posologie": [
        r"dosage\s*(?:and|&)\s*administration",
        r"posology(?:\s+and\s+method\s+of\s+administration)?",
    ],
    "interactions": [
        r"drug\s+interactions?",
        r"interaction\s+with\s+other\s+medicinal\s+products",
        r"^interactions?\b",
    ],
    "effets_indesirables": [
        r"adverse\s+reactions?",
        r"undesirable\s+effects?",
    ],
}

OTC_PATTERNS = {
    "uses": r"^uses?$",
    "warnings": r"^warnings?$",
    "directions": r"^directions?$",
    "do_not_use": r"^do\s+not\s+use$",
    "ask_doctor": r"^ask\s+a\s+doctor\s+before\s+use\s+if$",
    "ask_doctor_pharmacist": r"^ask\s+a\s+doctor\s+or\s+pharmacist\s+before\s+use\s+if$",
    "stop_use": r"^stop\s+use\s+and\s+ask\s+a\s+doctor\s+if$",
    "allergy_alert": r"^allergy\s+alert$",
    "purpose": r"^purpose$",
}

CORE = ["indications", "contre_indications", "posologie", "interactions"]
MAX_TITLE_LEN = 90


def lines_of(text):
    for raw in text.splitlines():
        line = raw.strip()
        if line and len(line) <= MAX_TITLE_LEN:
            yield line


def find(patterns, lines):
    for line in lines:
        low = line.lower()
        for p in patterns:
            if re.search(NUM + p, low, re.IGNORECASE):
                return line
    return ""


def analyse(path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    name = path.name.lower()

    if "thesaurus" in name or name.startswith("index_"):
        return {"statut": "NA"}, "NA"

    lines = list(lines_of(text))
    found = {k: find(v, lines) for k, v in PATTERNS.items()}

    otc = {
        k: find([p], lines)
        for k, p in OTC_PATTERNS.items()
    }

    otc_count = sum(bool(v) for v in otc.values())
    n_core = sum(bool(found[k]) for k in CORE)

    if otc_count >= 3:
        statut = "OTC"
        found.update({"otc_" + k: v for k, v in otc.items()})
    elif n_core >= 3:
        statut = "OK"
    else:
        statut = "A_VERIFIER"

    found["statut"] = statut
    return found, statut


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/clean")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("sections_report.csv")

    cols = (
        ["fichier"]
        + list(PATTERNS)
        + ["otc_" + k for k in OTC_PATTERNS]
        + ["statut"]
    )

    rows = []

    for p in sorted(src.glob("*.txt")):
        res, _ = analyse(p)
        row = {"fichier": p.name}

        for k in cols[1:]:
            v = res.get(k, "")
            row[k] = "oui" if v and k != "statut" else (
                "" if k != "statut" else v
            )

        rows.append(row)

    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    bad = [r["fichier"] for r in rows if r["statut"] == "A_VERIFIER"]

    print(f"{len(rows)} fichiers analyses -> {out}")
    print(
        f"OK: {sum(r['statut'] == 'OK' for r in rows)} | "
        f"OTC: {sum(r['statut'] == 'OTC' for r in rows)} | "
        f"NA: {sum(r['statut'] == 'NA' for r in rows)} | "
        f"A_VERIFIER: {len(bad)}"
    )

    for b in bad:
        print("  a verifier:", b)


if __name__ == "__main__":
    main()
