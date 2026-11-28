
"""Validate Pharmeazor JSONL chunks and report source coverage."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from collections import Counter

REQUIRED_FIELDS = (
    "chunk_id",
    "drug",
    "text",
    "source_name",
    "tier",
    "url",
    "file",
    "section",
    "language",
    "collected",
)

MIPH_REQUIRED_FIELDS = (
    "source_sheet",
    "excel_row",
    "registration_number",
    "dci",
)

VALID_TIERS = {1, 2, 3, 4}
VALID_LANGUAGES = {"fr", "en"}
MIN_WORDS = 3
MAX_WORDS = 450


def validate_jsonl(file_path: Path):
    errors = []
    warnings = []

    seen_ids = set()
    source_counts = Counter()
    miph_sheet_counts = Counter()

    total_chunks = 0
    empty_texts = 0
    missing_metadata = 0
    miph_total = 0

    with file_path.open(encoding="utf-8") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()

            if not line:
                continue

            total_chunks += 1

            try:
                chunk = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(
                    f"Line {line_num}: Invalid JSON ({exc})"
                )
                continue

            if not isinstance(chunk, dict):
                errors.append(
                    f"Line {line_num}: Record is not a JSON object"
                )
                continue

            chunk_id = str(chunk.get("chunk_id", "")).strip()

            # Required fields
            missing = [
                field for field in REQUIRED_FIELDS
                if field not in chunk
                or chunk[field] is None
                or str(chunk[field]).strip() == ""
            ]

            if missing:
                errors.append(
                    f"Line {line_num}: Missing required fields: "
                    f"{', '.join(missing)}"
                )

            # Unique IDs
            if chunk_id:
                if chunk_id in seen_ids:
                    errors.append(
                        f"Line {line_num}: Duplicate chunk_id: {chunk_id}"
                    )
                seen_ids.add(chunk_id)

            # Source statistics
            source = chunk.get("source_name") or "UNKNOWN"
            source_counts[source] += 1

            # Tier validation
            try:
                tier = int(chunk.get("tier"))
                if tier not in VALID_TIERS:
                    errors.append(
                        f"Line {line_num} ({chunk_id}): "
                        f"Invalid tier: {tier}"
                    )
            except (TypeError, ValueError):
                errors.append(
                    f"Line {line_num} ({chunk_id}): "
                    f"Non-integer tier"
                )

            # Language validation
            language = chunk.get("language")

            if language not in VALID_LANGUAGES:
                errors.append(
                    f"Line {line_num} ({chunk_id}): "
                    f"Invalid language: {language}"
                )

            # Text validation
            text = chunk.get("text")

            if not isinstance(text, str):
                errors.append(
                    f"Line {line_num} ({chunk_id}): "
                    f"Text is not a string"
                )
            else:
                words = len(text.split())

                if words == 0:
                    empty_texts += 1
                    errors.append(
                        f"Line {line_num} ({chunk_id}): Empty text"
                    )
                elif words < MIN_WORDS:
                    warnings.append(
                        f"Line {line_num} ({chunk_id}): "
                        f"Very short text ({words} words)"
                    )
                elif words > MAX_WORDS:
                    warnings.append(
                        f"Line {line_num} ({chunk_id}): "
                        f"Long text ({words} words)"
                    )

            # MIPH-specific validation
            if source == "MIPH nomenclature":
                miph_total += 1

                sheet = chunk.get("source_sheet")

                if sheet:
                    miph_sheet_counts[sheet] += 1
                else:
                    errors.append(
                        f"Line {line_num} ({chunk_id}): "
                        "Missing MIPH source_sheet"
                    )

                missing_miph = [
                    field for field in MIPH_REQUIRED_FIELDS
                    if field not in chunk
                    or chunk[field] is None
                    or str(chunk[field]).strip() == ""
                ]

                if missing_miph:
                    errors.append(
                        f"Line {line_num} ({chunk_id}): "
                        "Missing MIPH fields: "
                        + ", ".join(missing_miph)
                    )

            # Metadata check: this project stores metadata at top level.
            metadata_fields = (
                "source_name",
                "tier",
                "url",
                "file",
                "section",
                "language",
            )

            if not all(
                chunk.get(field) is not None
                and str(chunk.get(field)).strip() != ""
                for field in metadata_fields
            ):
                missing_metadata += 1

    return {
        "total": total_chunks,
        "unique_ids": len(seen_ids),
        "duplicates": total_chunks - len(seen_ids),
        "empty_texts": empty_texts,
        "missing_metadata": missing_metadata,
        "miph_total": miph_total,
        "source_counts": source_counts,
        "miph_sheet_counts": miph_sheet_counts,
        "errors": errors,
        "warnings": warnings,
    }


def print_report(file_path: Path, report: dict):
    print("\n" + "=" * 65)
    print("CHUNK VALIDATION")
    print("=" * 65)

    print(f"File: {file_path}")
    print(f"Total chunks: {report['total']}")
    print(f"Unique chunk IDs: {report['unique_ids']}")
    print(f"Duplicate chunk IDs: {report['duplicates']}")
    print(f"Empty texts: {report['empty_texts']}")
    print(f"Missing metadata: {report['missing_metadata']}")

    print("\nCHUNKS BY SOURCE")
    for source, count in report["source_counts"].most_common():
        print(f"{source}: {count}")

    print("\nMIPH CHUNKS BY SHEET")
    if report["miph_sheet_counts"]:
        for sheet, count in report["miph_sheet_counts"].items():
            print(f"{sheet}: {count}")
    else:
        print("No MIPH chunks found.")

    print("\nWARNINGS:", len(report["warnings"]))
    for warning in report["warnings"][:10]:
        print("WARNING:", warning)

    print("\nERRORS:", len(report["errors"]))
    for error in report["errors"][:20]:
        print("ERROR:", error)

    if len(report["errors"]) > 20:
        print(f"... and {len(report['errors']) - 20} more errors")

    if report["errors"]:
        print("\nVALIDATION: FAILED")
    else:
        print("\nVALIDATION: PASSED")


def main() -> int:
    if len(sys.argv) < 2:
        print(
            "Usage: python src/validate_chunks.py "
            "<chunks.jsonl or directory>"
        )
        return 1

    target = Path(sys.argv[1])

    if not target.exists():
        print(f"Path not found: {target}")
        return 1

    files = (
        [target]
        if target.is_file()
        else sorted(target.glob("*.jsonl"))
    )

    if not files:
        print(f"No JSONL files found in: {target}")
        return 1

    failed = False

    for file_path in files:
        report = validate_jsonl(file_path)
        print_report(file_path, report)

        if report["errors"]:
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
