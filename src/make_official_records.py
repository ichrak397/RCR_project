"""Build official-source records and a coverage note.

The input documents are the cleaned ANPP RCPs and MIPH nomenclature export
under ``data/clean/official``.  ANPP documents are split at numbered RCP
headings.  Nomenclature records retain one complete tab-separated row per
medicine entry.

Usage:
    python src/make_official_records.py
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = ROOT / "data" / "clean" / "official"
CATALOGUE = ROOT / "docs" / "drugs.csv"
PROVENANCE = ROOT / "docs" / "Provenance.csv"
RECORDS = ROOT / "data" / "records" / "official_records.jsonl"
COVERAGE = ROOT / "docs" / "official_coverage.md"
COLLECTED = "2026-11-13"

REQUIRED = (
    "chunk_id",
    "drug",
    "text",
    "source_name",
    "tier",
    "url",
    "file",
    "section",
    "language",
    "version_date",
    "collected",
)


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def load_catalogue() -> list[dict[str, str]]:
    with CATALOGUE.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def target_terms(drug: str) -> list[str]:
    drug = re.sub(r"\([^)]*\)", "", drug)
    parts = re.split(r"\s*\+\s*|\s*/\s*", drug)
    return [normalize(part) for part in parts if normalize(part)]


def row_matches(row: str, drug: str) -> bool:
    normalized = f" {normalize(row)} "
    return all(f" {term} " in normalized for term in target_terms(drug))


def catalogue_drug_for_filename(filename: str, catalogue: list[dict[str, str]]) -> str | None:
    stem = filename.removesuffix("_anpp_2026.txt")
    wanted = normalize(stem.replace("_", " "))
    for row in catalogue:
        drug = row["DCI (nom de la substance)"]
        if normalize(drug) == wanted:
            return drug
    return None


def provenance_by_drug() -> dict[str, dict[str, str]]:
    with PROVENANCE.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        result = {}
        for row in rows:
            if row["source name"].startswith("ANPP RCP"):
                result[normalize(row["drug"])] = row
        return result


def split_rcp(text: str) -> list[tuple[str, str]]:
    heading = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")
    sections: list[tuple[str, list[str]]] = []
    current = "Préambule"
    buffer: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if len(line) <= 120 and heading.match(line):
            sections.append((current, buffer))
            current, buffer = line, []
        else:
            buffer.append(raw_line)
    sections.append((current, buffer))

    result = []
    seen: set[str] = set()
    for name, lines in sections:
        body = "\n".join(lines).strip()
        if len(body.split()) < 3:
            continue
        key = re.sub(r"\s+", " ", body).casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append((name, body))
    return result


def add_record(records: list[dict], drug: str, text: str, source: str, tier: int,
               url: str, filename: str, section: str, counter: dict[str, int],
               version_date: str | None = None) -> None:
    if not text.strip():
        return
    key = f"{normalize(drug).replace(' ', '_')}_{normalize(source).replace(' ', '_')}_{normalize(section).replace(' ', '_')}"
    counter[key] = counter.get(key, 0) + 1
    records.append(
        {
            "chunk_id": f"{key}_{counter[key]:03d}",
            "drug": drug,
            "text": text.strip(),
            "source_name": source,
            "tier": tier,
            "url": url,
            "file": filename,
            "section": section,
            "language": "fr",
            "version_date": version_date,
            "collected": COLLECTED,
        }
    )


def build_records(catalogue: list[dict[str, str]]) -> tuple[list[dict], dict[str, dict]]:
    records: list[dict] = []
    counter: dict[str, int] = {}
    coverage = {
        row["DCI (nom de la substance)"]: {
            "nomenclature": 0,
            "leaflet": "non",
            "leaflet_file": "",
        }
        for row in catalogue
    }
    provenance = provenance_by_drug()

    for path in sorted(OFFICIAL.glob("*_anpp_2026.txt")):
        drug = catalogue_drug_for_filename(path.name, catalogue)
        if not drug:
            raise ValueError(f"ANPP file does not match the catalogue: {path.name}")
        coverage[drug]["leaflet"] = "oui"
        coverage[drug]["leaflet_file"] = path.name
        source = provenance.get(normalize(drug), {})
        for section, body in split_rcp(path.read_text(encoding="utf-8", errors="replace")):
            add_record(
                records,
                drug,
                body,
                "ANPP",
                1,
                source.get("URL", ""),
                path.name,
                section,
                counter,
            )

    nomenclature = OFFICIAL / "nomenclature_miph_2026-08.txt"
    for line in nomenclature.read_text(encoding="utf-8", errors="replace").splitlines():
        if not re.match(r"^\d+\s+", line.strip()):
            continue
        for drug in coverage:
            if row_matches(line, drug):
                coverage[drug]["nomenclature"] += 1
                add_record(
                    records,
                    drug,
                    line,
                    "MIPH nomenclature",
                    2,
                    "https://www.miph.gov.dz/",
                    nomenclature.name,
                    "Nomenclature",
                    counter,
                )

    return records, coverage


def write_coverage(catalogue: list[dict[str, str]], coverage: dict[str, dict]) -> None:
    lines = [
        "# Official-source coverage",
        "",
        "Generated from the cleaned ANPP RCPs and the August 2026 MIPH nomenclature export.",
        "ANPP RCPs are tier 1; the nomenclature is tier 2. A missing ANPP file means that",
        "the project has no collected tier-1 RCP for that medicine, not that the medicine is",
        "unregistered.",
        "",
        "| Medicine | In MIPH nomenclature | ANPP RCP | File |",
        "|---|---:|---|---|",
    ]
    for row in catalogue:
        status = coverage[row["DCI (nom de la substance)"]]
        lines.append(
            f"| {row['DCI (nom de la substance)']} | "
            f"{'yes' if status['nomenclature'] else 'no'} "
            f"({status['nomenclature']} records) | {status['leaflet']} | "
            f"{status['leaflet_file'] or 'not collected'} |"
        )
    lines.extend(
        [
            "",
            "## Cleaning notes",
            "",
            "- PDF running headers and footers were removed by `src/clean_text.py`.",
            "- The adverse-effects tables in the ANPP PDFs may have lost their original",
            "  visual column layout during PDF extraction; treat those passages as flagged",
            "  for manual verification rather than silently reconstructing them.",
            "- The nomenclature is preserved as one complete record per matching medicine row.",
        ]
    )
    COVERAGE.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    catalogue = load_catalogue()
    records, coverage = build_records(catalogue)
    RECORDS.parent.mkdir(parents=True, exist_ok=True)
    with RECORDS.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    write_coverage(catalogue, coverage)
    missing = [key for record in records for key in REQUIRED if key not in record]
    if missing:
        raise ValueError(f"missing required fields: {missing[:3]}")
    print(f"{len(records)} official records written to {RECORDS}")
    print(f"Coverage written to {COVERAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
