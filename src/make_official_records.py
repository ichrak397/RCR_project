
"""Build official-source records and a coverage report.

Sources:
- ANPP cleaned RCP text files.
- Original August 2026 MIPH Excel workbook.

MIPH records preserve every non-empty product row from all three sheets.
Catalogue matching is exact after text normalization; no fuzzy matching
or automatic salt/combination inference is performed.

Usage:
    python src/make_official_records.py
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

OFFICIAL = ROOT / "data" / "clean" / "official"

MIPH_WORKBOOK = (
    ROOT
    / "data"
    / "raw"
    / "official"
    / "nomenclature_miph_2026-08.xlsx"
)

MIPH_VERSION_DATE = "2026-08-31"
MIPH_URL = "https://www.miph.gov.dz/"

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


# ============================================================
# GENERAL HELPERS
# ============================================================

def normalize(value: str) -> str:
    """Normalize text for comparison without accents or punctuation."""

    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode("ascii")

    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def value_to_text(value) -> str:
    """Convert Excel values to readable text without inventing values."""

    if value is None:
        return ""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    return str(value).strip()


def load_catalogue() -> list[dict[str, str]]:
    """Load the project's medicine catalogue."""

    with CATALOGUE.open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        return list(csv.DictReader(handle))


# ============================================================
# ANPP HELPERS
# ============================================================

def catalogue_drug_for_filename(
    filename: str,
    catalogue: list[dict[str, str]],
) -> str | None:
    """Find the catalogue DCI corresponding to an ANPP filename."""

    stem = filename.removesuffix("_anpp_2026.txt")
    wanted = normalize(stem.replace("_", " "))

    for row in catalogue:
        drug = row["DCI (nom de la substance)"]

        if normalize(drug) == wanted:
            return drug

    return None


def provenance_by_drug() -> dict[str, dict[str, str]]:
    """Load ANPP provenance information indexed by normalized DCI."""

    result = {}

    with PROVENANCE.open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        rows = csv.DictReader(handle)

        for row in rows:
            source_name = row.get("source name", "")

            if source_name.startswith("ANPP RCP"):
                result[normalize(row["drug"])] = row

    return result


def split_rcp(text: str) -> list[tuple[str, str]]:
    """Split an ANPP RCP into numbered sections."""

    heading = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")

    sections: list[tuple[str, list[str]]] = []

    current = "Préambule"
    buffer: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if len(line) <= 120 and heading.match(line):
            sections.append((current, buffer))
            current = line
            buffer = []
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


def add_record(
    records: list[dict],
    drug: str,
    text: str,
    source: str,
    tier: int,
    url: str,
    filename: str,
    section: str,
    counter: dict[str, int],
    version_date: str | None = None,
) -> None:
    """Append one ANPP record with a unique generated identifier."""

    if not text.strip():
        return

    key = (
        f"{normalize(drug).replace(' ', '_')}_"
        f"{normalize(source).replace(' ', '_')}_"
        f"{normalize(section).replace(' ', '_')}"
    )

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


# ============================================================
# MIPH EXCEL READER
# ============================================================

def read_miph_records(
    catalogue: list[dict[str, str]],
) -> tuple[list[dict], dict[str, int]]:
    """Read every non-empty product row from the three MIPH sheets."""

    # Sheet indexes and header row numbers were verified
    # against the August 2026 workbook.
    sheet_specs = [
        {"index": 0, "header_row": 16},
        {"index": 1, "header_row": 12},
        {"index": 2, "header_row": 11},
    ]

    # Build an exact normalized DCI lookup.
    catalogue_by_dci = {}

    for item in catalogue:
        dci = item["DCI (nom de la substance)"]
        key = normalize(dci)

        if key in catalogue_by_dci:
            raise ValueError(
                f"Duplicate normalized DCI in catalogue: {dci}"
            )

        catalogue_by_dci[key] = dci

    if not MIPH_WORKBOOK.exists():
        raise FileNotFoundError(
            f"MIPH workbook not found: {MIPH_WORKBOOK}"
        )

    workbook = load_workbook(
        MIPH_WORKBOOK,
        read_only=True,
        data_only=True,
    )

    records: list[dict] = []
    sheet_counts: dict[str, int] = {}

    try:
        if len(workbook.worksheets) < 3:
            raise ValueError(
                "MIPH workbook must contain at least three worksheets."
            )

        for spec in sheet_specs:
            ws = workbook.worksheets[spec["index"]]
            header_row = spec["header_row"]

            # Read the header row.
            raw_headers = next(
                ws.iter_rows(
                    min_row=header_row,
                    max_row=header_row,
                    values_only=True,
                ),
                None,
            )

            if raw_headers is None:
                raise ValueError(
                    f"Missing header row {header_row} in {ws.title!r}"
                )

            headers = [
                str(value).strip() if value is not None else ""
                for value in raw_headers
            ]

            # Required source columns.
            normalized_headers = {
                normalize(header)
                for header in headers
                if header
            }

            required_source_headers = {
                normalize("DENOMINATION COMMUNE INTERNATIONALE"),
                normalize("NOM DE MARQUE"),
            }

            missing_headers = (
                required_source_headers - normalized_headers
            )

            if missing_headers:
                raise ValueError(
                    f"Missing expected columns in {ws.title!r}: "
                    f"{sorted(missing_headers)}"
                )

            sheet_count = 0

            # Read every row after the header.
            for excel_row, values in enumerate(
                ws.iter_rows(
                    min_row=header_row + 1,
                    values_only=True,
                ),
                start=header_row + 1,
            ):
                row = {
                    header: value
                    for header, value in zip(headers, values)
                    if header
                }

                # Skip only completely empty rows.
                if not any(
                    value is not None and str(value).strip()
                    for value in row.values()
                ):
                    continue

                dci = value_to_text(
                    row.get(
                        "DENOMINATION COMMUNE INTERNATIONALE"
                    )
                )

                brand = value_to_text(
                    row.get("NOM DE MARQUE")
                )

                # Exact DCI match only.
                normalized_dci = normalize(dci)
                matched_dci = catalogue_by_dci.get(
                    normalized_dci
                )

                # Preserve the source DCI.
                # If it is empty, use the brand as a fallback.
                drug = matched_dci or dci or brand or "unknown"

                # Structured fields.
                fields = {
                    "miph_number": value_to_text(row.get("N°")),
                    "registration_number": value_to_text(
                        row.get("N°ENREGISTREMENT")
                    ),
                    "code": value_to_text(row.get("CODE")),
                    "dci": dci,
                    "brand": brand,
                    "form": value_to_text(row.get("FORME")),
                    "strength": value_to_text(row.get("DOSAGE")),
                    "packaging": value_to_text(
                        row.get("CONDITIONNEMENT")
                    ),
                    "list": value_to_text(row.get("LISTE")),
                    "p1": value_to_text(row.get("P1")),
                    "p2": value_to_text(row.get("P2")),
                    "observations": value_to_text(row.get("OBS")),
                    "registration_holder": value_to_text(
                        row.get(
                            "LABORATOIRES DETENTEUR DE LA DECISION D'ENREGISTREMENT"
                        )
                    ),
                    "holder_country": value_to_text(
                        row.get(
                            "PAYS DU LABORATOIRE DETENTEUR DE LA DECISION D'ENREGISTREMENT"
                        )
                    ),
                    "initial_registration_date": value_to_text(
                        row.get("DATE D'ENREGISTREMENT INITIAL")
                    ),
                    "final_registration_date": value_to_text(
                        row.get("DATE D'ENREGISTREMENT  FINAL")
                    ),
                    "product_type": value_to_text(
                        row.get("TYPE")
                    ),
                    "registration_status": value_to_text(
                        row.get("STATUT")
                    ),
                    "stability_duration": value_to_text(
                        row.get("DUREE DE STABILITE")
                    ),
                    "withdrawal_date": value_to_text(
                        row.get("DATE DE RETRAIT")
                    ),
                    "withdrawal_reason": value_to_text(
                        row.get("MOTIF DE RETRAIT")
                    ),
                }

                # Preserve every populated Excel column in text.
                text_lines = []

                for header, value in row.items():
                    rendered = value_to_text(value)

                    if rendered:
                        text_lines.append(
                            f"{header}: {rendered}"
                        )

                text = "\n".join(text_lines)

                # Unique ID based on the original worksheet and row.
                sheet_slug = normalize(ws.title).replace(" ", "_")

                chunk_id = (
                    f"miph_{sheet_slug}_row_{excel_row:05d}"
                )

                record = {
                    "chunk_id": chunk_id,
                    "drug": drug,
                    "text": text,
                    "source_name": "MIPH nomenclature",
                    "tier": 2,
                    "url": MIPH_URL,
                    "file": MIPH_WORKBOOK.name,
                    "section": ws.title.strip(),
                    "language": "fr",
                    "version_date": MIPH_VERSION_DATE,
                    "collected": COLLECTED,

                    # Source traceability.
                    "source_sheet": ws.title,
                    "excel_row": excel_row,

                    # Catalogue matching information.
                    "catalogue_dci": matched_dci,
                    "catalogue_match_type": (
                        "exact" if matched_dci else "unmatched"
                    ),

                    **fields,
                }

                records.append(record)
                sheet_count += 1

            sheet_counts[ws.title] = sheet_count

    finally:
        workbook.close()

    return records, sheet_counts


# ============================================================
# BUILD ALL OFFICIAL RECORDS
# ============================================================

def build_records(
    catalogue: list[dict[str, str]],
) -> tuple[list[dict], dict[str, dict]]:
    """Build ANPP and MIPH records and calculate catalogue coverage."""

    records: list[dict] = []
    counter: dict[str, int] = {}

    coverage = {
        row["DCI (nom de la substance)"]: {
            "nomenclature": 0,
            "miph_main": 0,
            "miph_non_renewed": 0,
            "miph_withdrawals": 0,
            "leaflet": "non",
            "leaflet_file": "",
        }
        for row in catalogue
    }

    provenance = provenance_by_drug()

    # --------------------------------------------------------
    # 1. ANPP RCP records
    # --------------------------------------------------------

    for path in sorted(OFFICIAL.glob("*_anpp_2026.txt")):
        drug = catalogue_drug_for_filename(
            path.name,
            catalogue,
        )

        if not drug:
            raise ValueError(
                f"ANPP file does not match the catalogue: {path.name}"
            )

        coverage[drug]["leaflet"] = "oui"
        coverage[drug]["leaflet_file"] = path.name

        source = provenance.get(
            normalize(drug),
            {},
        )

        text = path.read_text(
            encoding="utf-8",
            errors="replace",
        )

        for section, body in split_rcp(text):
            add_record(
                records=records,
                drug=drug,
                text=body,
                source="ANPP",
                tier=1,
                url=source.get("URL", ""),
                filename=path.name,
                section=section,
                counter=counter,
            )

    # --------------------------------------------------------
    # 2. MIPH Excel records
    # --------------------------------------------------------

    miph_records, sheet_counts = read_miph_records(
        catalogue
    )

    # Keep every MIPH record, including unmatched records.
    records.extend(miph_records)

    # Normalize worksheet names to avoid trailing-space issues.
    sheet_coverage_keys = {
        normalize("Nomenclature Aout 2026"): "miph_main",
        normalize("Non Renouvelés"): "miph_non_renewed",
        normalize("Retraits"): "miph_withdrawals",
    }

    # Coverage counts exact catalogue DCI matches only.
    for record in miph_records:
        matched_dci = record["catalogue_dci"]

        if not matched_dci:
            continue

        status = coverage[matched_dci]

        status["nomenclature"] += 1

        normalized_sheet = normalize(
            record["source_sheet"]
        )

        coverage_key = sheet_coverage_keys.get(
            normalized_sheet
        )

        if coverage_key:
            status[coverage_key] += 1

    print("\nMIPH Excel rows:")

    for sheet, count in sheet_counts.items():
        print(f"  {sheet!r}: {count}")

    print(f"  Total: {len(miph_records)}")

    return records, coverage


# ============================================================
# COVERAGE REPORT
# ============================================================

def write_coverage(
    catalogue: list[dict[str, str]],
    coverage: dict[str, dict],
) -> None:
    """Write a coverage report for ANPP and MIPH."""

    lines = [
        "# Official-source coverage",
        "",
        "Generated from the cleaned ANPP RCPs and the August 2026 MIPH Excel workbook.",
        "",
        "ANPP RCPs are tier 1. MIPH nomenclature is tier 2.",
        "",
        "MIPH records are retained from all three workbook sheets:",
        "- Nomenclature Aout 2026",
        "- Non Renouvelés",
        "- Retraits",
        "",
        "The MIPH counts below include exact normalized DCI matches",
        "to the project catalogue only.",
        "Unmatched MIPH rows are still retained in the official records.",
        "These counts describe source records, not current medicine availability.",
        "",
        "| Medicine | Main nomenclature | Non-renewed | Withdrawals | Total exact matches | ANPP RCP | File |",
        "|---|---:|---:|---:|---:|---|---|",
    ]

    for row in catalogue:
        drug = row["DCI (nom de la substance)"]
        status = coverage[drug]

        lines.append(
            f"| {drug} "
            f"| {status['miph_main']} "
            f"| {status['miph_non_renewed']} "
            f"| {status['miph_withdrawals']} "
            f"| {status['nomenclature']} "
            f"| {status['leaflet']} "
            f"| {status['leaflet_file'] or 'not collected'} |"
        )

    lines.extend(
        [
            "",
            "## Interpretation notes",
            "",
            "- A zero count means no exact normalized DCI match was found",
            "  in that sheet. It does not prove that the medicine is absent",
            "  under another salt, combination, spelling, or brand name.",
            "- Registration, non-renewal, and withdrawal records are",
            "  preserved separately.",
            "- Historical records must not be interpreted as proof of",
            "  current market availability.",
            "- Missing values in the source workbook remain missing;",
            "  they are not inferred.",
            "",
            "## Cleaning notes",
            "",
            "- PDF running headers and footers were removed during ANPP cleaning.",
            "- Adverse-effects tables in ANPP PDFs may have lost their original",
            "  visual column layout during extraction. Treat those passages as",
            "  requiring manual verification.",
            "- Each MIPH Excel data row is retained as one record.",
            "- Populated Excel columns are preserved in searchable text",
            "  and structured fields.",
            "- MIPH catalogue coverage uses exact normalized DCI matching only.",
            "  Salt, derivative, combination, and brand relationships require",
            "  separate auditing.",
        ]
    )

    COVERAGE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    COVERAGE.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
        newline="\n",
    )


# ============================================================
# VALIDATION
# ============================================================

def validate_records(records: list[dict]) -> None:
    """Validate required fields and unique record identifiers."""

    missing_fields = []

    for record in records:
        missing = [
            key
            for key in REQUIRED
            if key not in record
        ]

        if missing:
            missing_fields.append(
                (record.get("chunk_id"), missing)
            )

    if missing_fields:
        raise ValueError(
            "Records with missing required fields: "
            f"{missing_fields[:5]}"
        )

    ids = [
        record["chunk_id"]
        for record in records
    ]

    duplicates = [
        chunk_id
        for chunk_id, count in Counter(ids).items()
        if count > 1
    ]

    if duplicates:
        raise ValueError(
            f"Duplicate chunk IDs found: {duplicates[:10]}"
        )

    empty_text = [
        record["chunk_id"]
        for record in records
        if not record["text"].strip()
    ]

    if empty_text:
        raise ValueError(
            f"Records with empty text: {empty_text[:5]}"
        )

    print("\nValidation passed:")
    print(f"  Records: {len(records)}")
    print("  Missing required fields: 0")
    print("  Duplicate chunk IDs: 0")
    print("  Empty text records: 0")


# ============================================================
# MAIN
# ============================================================

def main() -> int:
    catalogue = load_catalogue()

    records, coverage = build_records(catalogue)

    # Validate before overwriting the existing output file.
    validate_records(records)

    # Write official JSONL records.
    RECORDS.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with RECORDS.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as handle:
        for record in records:
            handle.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                )
                + "\n"
            )

    # Write coverage report.
    write_coverage(
        catalogue,
        coverage,
    )

    print(f"\n{len(records)} official records written to:")
    print(RECORDS)

    print("\nCoverage written to:")
    print(COVERAGE)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
