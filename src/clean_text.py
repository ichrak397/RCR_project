#!/usr/bin/env python3
"""Extract and clean the text of collected documents.

Reads every PDF, XLSX and plain-text file from an input directory and writes
one UTF-8 ``.txt`` file per document to the output directory, plus a
``_cleaning_report.csv`` summarising the result.

Usage:
    pip install pypdf openpyxl
    python src/clean_text.py data/raw/official data/clean/official
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

SUPPORTED_SUFFIXES = {".pdf", ".xlsx", ".xlsm", ".txt", ".md", ".html", ".htm"}
REPORT_NAME = "_cleaning_report.csv"
SCANNED_CHARS_PER_PAGE = 50


def clean_text(text: str) -> str:
    """Normalise whitespace while keeping the document's line structure."""
    text = text.replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def pdf_to_text(path: Path) -> tuple[str, int, str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        pages.append(f"--- Page {number} ---\n{page_text.strip()}")

    text = clean_text("\n\n".join(pages))
    page_count = len(reader.pages)
    note = ""
    if page_count and len(text) / page_count < SCANNED_CHARS_PER_PAGE:
        note = "SCAN? needs OCR"
    return text, page_count, note


def xlsx_to_text(path: Path) -> tuple[str, int, str]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    blocks = []
    sheet_count = 0
    for sheet in workbook.worksheets:
        sheet_count += 1
        rows = []
        for row in sheet.iter_rows(values_only=True):
            values = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
            if values:
                rows.append("\t".join(values))
        if rows:
            blocks.append(f"### FEUILLE: {sheet.title}\n" + "\n".join(rows))
    workbook.close()
    return clean_text("\n\n".join(blocks)), sheet_count, ""


def plain_to_text(path: Path) -> tuple[str, int, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return clean_text(text), 1, ""


def convert(path: Path) -> tuple[str, int, str, str]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text, units, note = pdf_to_text(path)
        return text, units, note, "pdf"
    if suffix in {".xlsx", ".xlsm"}:
        text, units, note = xlsx_to_text(path)
        return text, units, note, "xlsx"
    if suffix in {".txt", ".md", ".html", ".htm"}:
        text, units, note = plain_to_text(path)
        return text, units, note, suffix.lstrip(".")
    raise ValueError(f"unsupported file type: {path.suffix}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="directory containing raw documents")
    parser.add_argument("output_dir", type=Path, help="directory for cleaned .txt files")
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help=f"CSV report path (default: OUTPUT_DIR/{REPORT_NAME})",
    )
    args = parser.parse_args()

    if not args.input_dir.is_dir():
        print(f"error: input directory not found: {args.input_dir}", file=sys.stderr)
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.report or args.output_dir / REPORT_NAME

    files = sorted(
        path
        for path in args.input_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )
    if not files:
        print(f"error: no supported documents in {args.input_dir}", file=sys.stderr)
        return 1

    rows = []
    used_names: set[str] = set()
    for path in files:
        relative = path.relative_to(args.input_dir)
        output_name = f"{path.stem}.txt"
        if output_name in used_names:
            output_name = f"{path.stem}_{len(used_names)}.txt"
        used_names.add(output_name)
        output_path = args.output_dir / output_name

        try:
            text, units, note, kind = convert(path)
        except Exception as exc:  # keep going even if one document is broken
            rows.append(
                {
                    "source_file": str(relative),
                    "output_file": "",
                    "format": path.suffix.lstrip("."),
                    "units": 0,
                    "characters": 0,
                    "status": "ERROR",
                    "note": str(exc),
                }
            )
            print(f"ERROR {relative}: {exc}", file=sys.stderr)
            continue

        output_path.write_text(text + "\n", encoding="utf-8")
        status = note if note else "OK"
        rows.append(
            {
                "source_file": str(relative),
                "output_file": output_path.name,
                "format": kind,
                "units": units,
                "characters": len(text),
                "status": status,
                "note": "",
            }
        )
        print(f"{status:<14} {relative} -> {output_path.name} ({len(text)} chars, {units} units)")

    with report_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["source_file", "output_file", "format", "units", "characters", "status", "note"],
        )
        writer.writeheader()
        writer.writerows(rows)

    errors = sum(1 for row in rows if row["status"] == "ERROR")
    scanned = sum(1 for row in rows if row["status"].startswith("SCAN"))
    print(
        f"\n{len(rows) - errors} document(s) cleaned, {errors} error(s), "
        f"{scanned} probable scan(s). Report: {report_path}"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
