"""Script d'evaluation Precision / Recall / F1 sur le Gold Standard (tests/gold_triples.csv).

Usage :
    python tests/eval_triples_p4.py --gold tests/gold_triples.csv --preds data/graph/triples_llm_antibiotiques_p4.jsonl data/graph/triples_llm_antalgiques.jsonl data/graph/triples_llm_antibiotiques_p2.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from src.ids import normalize_id, norm_text
except ImportError:
    def norm_text(s: str) -> str:
        return " ".join(str(s or "").lower().strip().split())

    def normalize_id(s: str) -> str:
        return norm_text(s).replace(" ", "_")


def canonical_triple(subj: str, pred: str, obj: str) -> tuple[str, str, str]:
    s = normalize_id(subj)
    p = str(pred or "").strip().upper()
    o = normalize_id(obj)
    if p in ("INTERAGIT_AVEC", "EQUIVALENT_DE") and s > o:
        s, o = o, s
    return (s, p, o)


def load_gold(gold_path: Path) -> set[tuple[str, str, str]]:
    gold_set: set[tuple[str, str, str]] = set()
    with open(gold_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            s = row.get("subject") or row.get("drug_id") or row.get("source_id") or ""
            p = row.get("predicate") or row.get("relation") or ""
            o = row.get("object") or row.get("target_id") or ""
            if s and p and o:
                gold_set.add(canonical_triple(s, p, o))
    return gold_set


def load_predictions(pred_paths: list[Path]) -> set[tuple[str, str, str]]:
    pred_set: set[tuple[str, str, str]] = set()
    for p_path in pred_paths:
        if not p_path.exists():
            print(f"[AVERTISSEMENT] Fichier introuvable ignore : {p_path}")
            continue
        with open(p_path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                s = obj.get("subject", "")
                p = obj.get("predicate", "")
                o = obj.get("object", "")
                if s and p and o:
                    pred_set.add(canonical_triple(s, p, o))
    return pred_set


def evaluate(gold_path: Path, pred_paths: list[Path], out_report: Path | None = None) -> dict:
    gold_all = load_gold(gold_path)
    preds_all = load_predictions(pred_paths)

    # Filtrer uniquement sur le perimetre des sujets presents dans le Gold Standard
    gold_subjects = {t[0] for t in gold_all}
    gold_predicates = {t[1] for t in gold_all}

    preds_in_scope = {
        t for t in preds_all
        if t[0] in gold_subjects and t[1] in gold_predicates
    }

    tp_set = gold_all & preds_in_scope
    fp_set = preds_in_scope - gold_all
    fn_set = gold_all - preds_in_scope

    tp = len(tp_set)
    fp = len(fp_set)
    fn = len(fn_set)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    results = {
        "gold_total": len(gold_all),
        "predictions_total_files": len(preds_all),
        "predictions_in_gold_scope": len(preds_in_scope),
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "false_negatives_sample": sorted(list(fn_set))[:10],
        "false_positives_sample": sorted(list(fp_set))[:10],
    }

    print("\n=== RESULTATS D'EVALUATION (PRECISION / RECALL / F1) ===")
    print(f"Gold Standard total        : {results['gold_total']}")
    print(f"Predictions dans perimetre : {results['predictions_in_gold_scope']}")
    print(f"Vrais Positifs (TP)        : {tp}")
    print(f"Faux Positifs (FP)         : {fp}")
    print(f"Faux Negatifs (FN)         : {fn}")
    print(f"Precision                  : {precision:.2%}")
    print(f"Recall (Rappel)            : {recall:.2%}")
    print(f"F1-Score                   : {f1:.2%}")

    if fn_set:
        print("\nExemples de Faux Negatifs (manques par rapport au Gold) :")
        for t in sorted(fn_set)[:5]:
            print("  -", t)

    if out_report:
        out_report.parent.mkdir(parents=True, exist_ok=True)
        out_report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nRapport sauvegarde dans : {out_report}")

    return results


def main():
    ap = argparse.ArgumentParser(description="Evaluation Precision/Recall sur tests/gold_triples.csv")
    ap.add_argument("--gold", default="tests/gold_triples.csv")
    ap.add_argument(
        "--preds",
        nargs="+",
        default=[
            "data/graph/triples_llm_antibiotiques_p4.jsonl",
            "data/graph/triples_llm_antalgiques.jsonl",
            "data/graph/triples_llm_antibiotiques_p2.jsonl",
        ],
    )
    ap.add_argument("--out", default="docs/eval_results_p4.json")
    args = ap.parse_args()

    evaluate(Path(args.gold), [Path(p) for p in args.preds], Path(args.out))


if __name__ == "__main__":
    main()