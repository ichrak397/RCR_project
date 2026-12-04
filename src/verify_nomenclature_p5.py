"""
verify_nomenclature_p5.py
Verification script for P5 (Semaine 4) controlling the 4th quarter (last 25%)
of `CONTIENT` and `EQUIVALENT_DE` triples in `data/graph/triples_nomenclature.jsonl`.

Checks:
  1. Required fields & schema (docs/ontology.md v1.2)
  2. DCI coherence with data/entities.csv (DRUG_01..DRUG_40)
  3. Absence of exact duplicate proofs (triple_id)
  4. Full proof & verbatim citation validation via src/graph_engine.py

Generates docs/verif_nomenclature_p5.md when the file is present.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.graph_engine import canonicalize, load_chunks, validate_triple
from src.ids import triple_id

DEFAULT_NOMENCLATURE_PATH = ROOT / "data" / "graph" / "triples_nomenclature.jsonl"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ENTITIES_PATH = ROOT / "data" / "entities.csv"
REPORT_PATH = ROOT / "docs" / "verif_nomenclature_p5.md"


def load_official_drug_ids(entities_path: Path = ENTITIES_PATH) -> set[str]:
    with entities_path.open("r", encoding="utf-8-sig") as f:
        return {row["drug_id"].strip() for row in csv.DictReader(f) if row.get("drug_id")}


def verify_nomenclature_quarter(
    jsonl_path: Path = DEFAULT_NOMENCLATURE_PATH,
    chunks_path: Path = CHUNKS_PATH,
    entities_path: Path = ENTITIES_PATH,
    report_path: Path | None = REPORT_PATH,
) -> dict:
    if not jsonl_path.exists():
        return {
            "status": "missing_input",
            "path": str(jsonl_path),
            "message": f"Fichier en attente de P4 : {jsonl_path} absent sur la branche courante.",
        }

    raw_rows: list[tuple[int, dict | None, str | None]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    raw_rows.append((line_no, None, "JSON non-objet"))
                elif obj.get("predicate") in ("CONTIENT", "EQUIVALENT_DE"):
                    raw_rows.append((line_no, obj, None))
            except json.JSONDecodeError as exc:
                raw_rows.append((line_no, None, f"JSON invalide: {exc}"))

    total_nom = len(raw_rows)
    start_idx = (3 * total_nom) // 4
    quarter_rows = raw_rows[start_idx:]

    official_drug_ids = load_official_drug_ids(entities_path)
    chunks = load_chunks(chunks_path)

    pred_counts = Counter()
    seen_triple_ids: set[str] = set()
    anomalies: list[dict] = []
    valid_count = 0
    dup_count = 0

    for line_no, raw_obj, parse_err in quarter_rows:
        if parse_err or raw_obj is None:
            anomalies.append({"line": line_no, "errors": [parse_err or "ligne invalide"]})
            continue

        t = canonicalize(raw_obj)
        pred_counts[t.get("predicate", "UNKNOWN")] += 1
        errs = validate_triple(t, chunks)

        if t.get("predicate") == "CONTIENT" and t.get("object") not in official_drug_ids:
            errs.append(f"DCI absente de entities.csv : {t.get('object')}")

        if not errs:
            tid = triple_id(t["subject"], t["predicate"], t["object"], t["chunk_id"], t["citation"])
            if tid in seen_triple_ids:
                dup_count += 1
                errs.append(f"doublon exact détecté ({tid})")
            seen_triple_ids.add(tid)

        if errs:
            anomalies.append({"line": line_no, "errors": errs, "chunk_id": t.get("chunk_id")})
        else:
            valid_count += 1

    checked = len(quarter_rows)
    valid_pct = (valid_count / checked * 100.0) if checked else 0.0

    summary = {
        "status": "verified",
        "path": str(jsonl_path),
        "total_nomenclature_triples": total_nom,
        "quarter_start_index": start_idx,
        "checked_count": checked,
        "valid_count": valid_count,
        "anomaly_count": len(anomalies),
        "duplicate_count": dup_count,
        "valid_pct": round(valid_pct, 2),
        "predicates": dict(pred_counts),
        "anomalies": anomalies[:50],
    }

    if report_path is not None:
        lines = [
            "# Vérification P5 — Lot 25 % Nomenclature (`triples_nomenclature.jsonl`)",
            "",
            f"- **Fichier contrôlé :** `{jsonl_path}`",
            f"- **Total triplets `CONTIENT` / `EQUIVALENT_DE` :** {total_nom}",
            f"- **4e quart vérifié (25 % final, index ≥ {start_idx}) :** {checked} triplets",
            f"- **Triplets valides :** **{valid_count} / {checked} ({valid_pct:.2f} %)**",
            f"- **Doublons exacts :** {dup_count}",
            f"- **Anomalies détectées :** {len(anomalies)}",
            f"- **Répartition par prédicat :** {dict(pred_counts)}",
            "",
        ]
        if anomalies:
            lines.extend(["## Détail des anomalies (max 20)", "", "| Ligne | Chunk ID | Erreurs |", "| ---: | :--- | :--- |"])
            for a in anomalies[:20]:
                lines.append(f"| {a['line']} | `{a.get('chunk_id', '')}` | {'; '.join(a['errors'])} |")
        else:
            lines.append("Aucune anomalie détectée sur le 4e quart vérifié.")
        lines.append("")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("\n".join(lines), encoding="utf-8")

    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Contrôle P5 du 4e quart (25%) de triples_nomenclature.jsonl")
    ap.add_argument("--input", type=Path, default=DEFAULT_NOMENCLATURE_PATH)
    ap.add_argument("--chunks", type=Path, default=CHUNKS_PATH)
    ap.add_argument("--entities", type=Path, default=ENTITIES_PATH)
    ap.add_argument("--report", type=Path, default=REPORT_PATH)
    args = ap.parse_args(argv)

    res = verify_nomenclature_quarter(args.input, args.chunks, args.entities, args.report)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
