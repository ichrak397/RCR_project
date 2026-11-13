#!/usr/bin/env python3
"""Extract and clean the text of collected documents.

Reads every PDF, XLSX and plain-text file from an input directory and writes
one UTF-8 ``.txt`` file per document to the output directory, plus a
``_cleaning_report.csv`` summarising the result.

PDF cleaning removes page markers and repeated running headers/footers, keeps
the reading order, and fixes common PDF ligatures. XLSX workbooks are exported
as tab-separated rows, one block per sheet.

Usage:
    pip install pypdf openpyxl
    python src/clean_text.py data/raw/official data/clean/official
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

SUPPORTED_SUFFIXES = {".pdf", ".xlsx", ".xlsm", ".txt", ".md", ".html", ".htm"}
REPORT_NAME = "_cleaning_report.csv"
SCANNED_CHARS_PER_PAGE = 50

# Ligatures produced by some PDF fonts; mapped to plain letters for search.
LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "ft",
    "\ufb06": "st",
}

PAGE_NUMBER_RE = re.compile(r"^(?:page\s*)?[-\u2013\u2014]?\s*\d{1,3}\s*[-\u2013\u2014]?$", re.I)


def clean_text(text: str) -> str:
    """Normalise Unicode and whitespace while keeping the line structure."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\x00", " ").replace("\u00ad", "")  # NUL and soft hyphen
    for ligature, replacement in LIGATURES.items():
        text = text.replace(ligature, replacement)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0\u2007\u202f]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_running_lines(pages: list[list[str]]) -> tuple[list[list[str]], int]:
    """Drop page numbers and lines repeated at the top/bottom of most pages."""
    if len(pages) < 3:
        return pages, 0

    edge_counts: Counter[str] = Counter()
    for lines in pages:
        edge_counts.update(set(lines[:2] + lines[-2:]))

    threshold = max(2, math.ceil(len(pages) * 0.6))
    running = {
        line
        for line, count in edge_counts.items()
        if count >= threshold and len(line) <= 90
    }

    cleaned: list[list[str]] = []
    removed = 0
    for lines in pages:
        kept = []
        for index, line in enumerate(lines):
            at_edge = index < 2 or index >= len(lines) - 2
            if at_edge and (line in running or PAGE_NUMBER_RE.match(line)):
                removed += 1
                continue
            kept.append(line)

        # A page number can become the first/last line once headers are gone.
        while kept and PAGE_NUMBER_RE.match(kept[0]):
            kept.pop(0)
            removed += 1
        while kept and PAGE_NUMBER_RE.match(kept[-1]):
            kept.pop()
            removed += 1

        cleaned.append(kept)
    return cleaned, removed


def pdf_to_text(path: Path) -> tuple[str, int, str, str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages: list[list[str]] = []
    for page in reader.pages:
        try:
            raw = page.extract_text() or ""
        except Exception:
            raw = ""
        lines = [line.strip() for line in raw.splitlines()]
        pages.append([line for line in lines if line])

    pages, removed = strip_running_lines(pages)
    text = clean_text("\n\n".join("\n".join(lines) for lines in pages))
    page_count = len(reader.pages)

    status = "OK"
    if page_count and len(text) / page_count < SCANNED_CHARS_PER_PAGE:
        status = "SCAN? needs OCR"
    note = f"{removed} running header/footer line(s) removed" if removed else ""
    return text, page_count, status, note


def xlsx_to_text(path: Path) -> tuple[str, int, str, str]:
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
    return clean_text("\n\n".join(blocks)), sheet_count, "OK", ""


def plain_to_text(path: Path) -> tuple[str, int, str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return clean_text(text), 1, "OK", ""


def convert(path: Path) -> tuple[str, int, str, str, str]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text, units, status, note = pdf_to_text(path)
        return text, units, status, note, "pdf"
    if suffix in {".xlsx", ".xlsm"}:
        text, units, status, note = xlsx_to_text(path)
        return text, units, status, note, "xlsx"
    if suffix in {".txt", ".md", ".html", ".htm"}:
        text, units, status, note = plain_to_text(path)
        return text, units, status, note, suffix.lstrip(".")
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
            text, units, status, note, kind = convert(path)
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

        output_path.write_text(text + "\n", encoding="utf-8", newline="\n")
        rows.append(
            {
                "source_file": str(relative),
                "output_file": output_path.name,
                "format": kind,
                "units": units,
                "characters": len(text),
                "status": status,
                "note": note,
            }
        )
        extra = f" ({note})" if note else ""
        print(f"{status:<14} {relative} -> {output_path.name} ({len(text)} chars, {units} units){extra}")

    with report_path.open("w", encoding="utf-8", newline="\n") as handle:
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
