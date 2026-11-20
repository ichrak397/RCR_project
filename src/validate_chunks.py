"""Validate JSONL chunk files against the Pharmeazor Week 2 shared contract."""

from __future__ import annotations

import json
import sys
from pathlib import Path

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
    "version_date",
    "collected",
)
VALID_TIERS = {1, 2, 3, 4}
VALID_LANGUAGES = {"fr", "en"}
MIN_WORDS = 3
MAX_WORDS = 450  # Keeps chunks safely under the 512-token limit for E5


def validate_jsonl(file_path: Path) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()
    total_chunks = 0

    with file_path.open(encoding="utf-8") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue

            total_chunks += 1
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"Line {line_num}: Invalid JSON format ({exc})")
                continue

            if not isinstance(chunk, dict):
                errors.append(f"Line {line_num}: Record is not a JSON object (dict)")
                continue

            # 1. Check that all required fields exist and are non-empty
            missing = [
                field
                for field in REQUIRED_FIELDS
                if field not in chunk or chunk[field] is None or str(chunk[field]).strip() == ""
            ]
            if missing:
                errors.append(
                    f"Line {line_num}: Missing or empty required fields -> {', '.join(missing)}"
                )

            # 2. Check that chunk_id is unique
            chunk_id = str(chunk.get("chunk_id", "")).strip()
            if chunk_id:
                if chunk_id in seen_ids:
                    errors.append(f"Line {line_num}: Duplicate chunk_id -> '{chunk_id}'")
                seen_ids.add(chunk_id)

            # 3. Check that tier is an integer between 1 and 4
            tier = chunk.get("tier")
            try:
                tier_int = int(tier)
                if tier_int not in VALID_TIERS:
                    errors.append(
                        f"Line {line_num} ({chunk_id}): tier out of range 1..4 -> {tier}"
                    )
            except (TypeError, ValueError):
                errors.append(
                    f"Line {line_num} ({chunk_id}): non-integer tier value -> {tier}"
                )

            # 4. Check that language is either 'fr' or 'en'
            lang = chunk.get("language")
            if lang not in VALID_LANGUAGES:
                errors.append(
                    f"Line {line_num} ({chunk_id}): Invalid language -> '{lang}' (expected: 'fr' or 'en')"
                )

            # 5. Check that text length is reasonable
            text = chunk.get("text")
            if isinstance(text, str):
                words = len(text.split())
                if words == 0:
                    errors.append(f"Line {line_num} ({chunk_id}): Text is completely empty")
                elif words < MIN_WORDS:
                    warnings.append(
                        f"Line {line_num} ({chunk_id}): Text is very short ({words} words)"
                    )
                elif words > MAX_WORDS:
                    warnings.append(
                        f"Line {line_num} ({chunk_id}): Text is too long ({words} words) and may be truncated by E5"
                    )
            else:
                errors.append(f"Line {line_num} ({chunk_id}): 'text' field is not a string")

    return total_chunks, errors, warnings


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python src/validate_chunks.py <path/to/chunks.jsonl_or_dir>")
        return 1

    target = Path(sys.argv[1])
    if not target.exists():
        print(f"Error: Path not found -> {target}")
        return 1

    files = [target] if target.is_file() else sorted(target.glob("*.jsonl"))
    if not files:
        print(f"Error: No .jsonl files found in {target}")
        return 1

    has_errors = False
    for file_path in files:
        total, errors, warnings = validate_jsonl(file_path)
        print(f"\n=== Validating: {file_path} (Total chunks: {total}) ===")

        for w in warnings:
            print(f"  [WARNING] {w}")
        for e in errors:
            print(f"  [ERROR]   {e}")

        if errors:
            has_errors = True
            print(f"--> Result: FAILED ({len(errors)} error(s) found).")
        else:
            print("--> Result: PASSED (100% valid and ready for vector DB ingestion).")

    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())