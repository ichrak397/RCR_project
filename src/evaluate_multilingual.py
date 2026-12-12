"""
evaluate_multilingual.py
Evaluates BM25, Semantic, and Hybrid RRF retrieval across French, English, and Arabic
on tests/benchmark_multilingual_30.csv (24 in-corpus + 6 out-of-corpus refusal tests),
verifies ground-truth chunk IDs against data/chunks.jsonl, and writes
docs/semaine2_evaluation_couverture.md (section MULTILINGUAL).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import bm25_v4, hybrid_search_v2, rag_pipeline, similarity_search

BENCHMARK_PATH = ROOT / "tests" / "benchmark_multilingual_30.csv"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
REPORT_PATH = ROOT / "docs" / "semaine2_evaluation_couverture.md"


def _load_corpus_ids() -> set[str]:
    ids = set()
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                ids.add(json.loads(line)["chunk_id"])
    return ids


def _eval_retriever(search_fn, query: str, expected_id: str, k: int = 5) -> tuple[int, float, int | None]:
    results = search_fn(query, k=k)
    ids = [r.get("chunk_id") for r in results]
    if expected_id in ids:
        rank = ids.index(expected_id) + 1
        return 1, 1.0 / rank, rank
    return 0, 0.0, None


def main() -> int:
    with BENCHMARK_PATH.open("r", encoding="utf-8-sig") as f:
        items = list(csv.DictReader(f))

    in_corpus = [x for x in items if x["type"] == "in_corpus"]
    out_corpus = [x for x in items if x["type"] == "out_of_corpus"]

    corpus_ids = _load_corpus_ids()
    missing_ids = [x["expected_chunk_id"] for x in in_corpus if x["expected_chunk_id"].strip() not in corpus_ids]
    if missing_ids:
        raise ValueError(f"Expected chunk_ids missing from corpus: {missing_ids}")

    retrievers = [
        ("bm25", "BM25 (`bm25_v4`)", bm25_v4.search),
        ("sem", "Sémantique (`similarity_search`)", similarity_search.search),
        ("hyb", "Hybride RRF (`hybrid_search_v2`)", hybrid_search_v2.search),
    ]

    by_lang = defaultdict(lambda: {"n": 0, "bm25": [0, 0.0], "sem": [0, 0.0], "hyb": [0, 0.0]})
    overall = {"n": 0, "bm25": [0, 0.0], "sem": [0, 0.0], "hyb": [0, 0.0]}
    per_q = []

    print(f"=== ÉVALUATION MULTILINGUE FR / EN / AR ({len(in_corpus)} IN-CORPUS + {len(out_corpus)} OOC) ===")
    for item in in_corpus:
        qid = item["id"]
        lang = item["language"]
        q = item["question"]
        exp = item["expected_chunk_id"].strip()

        row_res = {"id": qid, "lang": lang, "section": item["section_cible"], "question": q, "expected": exp}
        by_lang[lang]["n"] += 1
        overall["n"] += 1

        for key, _, fn in retrievers:
            hit, rr, rk = _eval_retriever(fn, q, exp, k=5)
            by_lang[lang][key][0] += hit
            by_lang[lang][key][1] += rr
            overall[key][0] += hit
            overall[key][1] += rr
            row_res[key] = (hit, rr, rk)

        per_q.append(row_res)
        print(
            f"{qid} [{lang.upper()}] | "
            f"BM25: R={row_res['bm25'][0]} MRR={row_res['bm25'][1]:.2f} | "
            f"SEM: R={row_res['sem'][0]} MRR={row_res['sem'][1]:.2f} | "
            f"HYB: R={row_res['hyb'][0]} MRR={row_res['hyb'][1]:.2f}"
        )

    print("\n--- RÉSUMÉ PAR LANGUE ---")
    for lang in ("fr", "en", "ar"):
        d = by_lang[lang]
        n = d["n"]
        print(
            f"  {lang.upper()} (N={n}) | "
            f"BM25: {d['bm25'][0]/n:.0%} (MRR {d['bm25'][1]/n:.4f}) | "
            f"SEM: {d['sem'][0]/n:.0%} (MRR {d['sem'][1]/n:.4f}) | "
            f"HYB: {d['hyb'][0]/n:.0%} (MRR {d['hyb'][1]/n:.4f})"
        )
    n_tot = overall["n"]
    print(
        f"  TOTAL (N={n_tot}) | "
        f"BM25: {overall['bm25'][0]/n_tot:.0%} (MRR {overall['bm25'][1]/n_tot:.4f}) | "
        f"SEM: {overall['sem'][0]/n_tot:.0%} (MRR {overall['sem'][1]/n_tot:.4f}) | "
        f"HYB: {overall['hyb'][0]/n_tot:.0%} (MRR {overall['hyb'][1]/n_tot:.4f})"
    )

    print("\n--- TEST HORS CORPUS (FR / EN / AR) ---")
    ooc_rows = []
    ooc_refused = 0
    for item in out_corpus:
        qid = item["id"]
        lang = item["language"]
        q = item["question"]
        res = rag_pipeline.answer_question(q, k=5)
        refused = bool(res.get("refused"))
        reason = res.get("refusal_reason") or ""
        if refused:
            ooc_refused += 1
        snip = str(res.get("answer", "")).replace("\n", " ").replace("|", "/")[:160]
        ooc_rows.append((qid, lang, item["section_cible"], q, refused, reason, snip))
        print(f"{qid} [{lang.upper()}] | Refus: {'OUI' if refused else 'NON'} ({reason}) | {snip}")

    # Generate Markdown Report
    lines = [
        "# Évaluation Multilingue Pharmeazor (FR / EN / AR — 30 questions)",
        "",
        "Jeu de test : [`tests/benchmark_multilingual_30.csv`](../tests/benchmark_multilingual_30.csv) "
        f"({len(in_corpus)} questions in-corpus : 8 FR, 8 EN, 8 AR + {len(out_corpus)} questions hors corpus : 2 FR, 2 EN, 2 AR).",
        "",
        "## 1. Synthèse par langue (Recall@5 & MRR)",
        "",
        "| Langue | Questions | BM25 R@5 | BM25 MRR | Sémantique R@5 | Sémantique MRR | Hybride R@5 | Hybride MRR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for lang, label in (("fr", "Français (FR)"), ("en", "Anglais (EN)"), ("ar", "Arabe (AR)")):
        d = by_lang[lang]
        n = d["n"]
        lines.append(
            f"| {label} | {n} "
            f"| {d['bm25'][0]/n:.1%} ({d['bm25'][0]}/{n}) | {d['bm25'][1]/n:.4f} "
            f"| {d['sem'][0]/n:.1%} ({d['sem'][0]}/{n}) | {d['sem'][1]/n:.4f} "
            f"| {d['hyb'][0]/n:.1%} ({d['hyb'][0]}/{n}) | {d['hyb'][1]/n:.4f} |"
        )
    lines.append(
        f"| **Total global** | **{n_tot}** "
        f"| **{overall['bm25'][0]/n_tot:.1%} ({overall['bm25'][0]}/{n_tot})** | **{overall['bm25'][1]/n_tot:.4f}** "
        f"| **{overall['sem'][0]/n_tot:.1%} ({overall['sem'][0]}/{n_tot})** | **{overall['sem'][1]/n_tot:.4f}** "
        f"| **{overall['hyb'][0]/n_tot:.1%} ({overall['hyb'][0]}/{n_tot})** | **{overall['hyb'][1]/n_tot:.4f}** |"
    )

    lines.extend([
        "",
        "## 2. Détail par question in-corpus",
        "",
        "| ID | Langue | Section | Question | BM25 R@5 (MRR) | Sémantique R@5 (MRR) | Hybride R@5 (MRR) |",
        "| :--- | :---: | :--- | :--- | :---: | :---: | :---: |",
    ])
    for r in per_q:
        safe_q = r["question"].replace("|", "/")
        lines.append(
            f"| {r['id']} | {r['lang'].upper()} | {r['section']} | {safe_q} "
            f"| {r['bm25'][0]} ({r['bm25'][1]:.2f}) "
            f"| {r['sem'][0]} ({r['sem'][1]:.2f}) "
            f"| {r['hyb'][0]} ({r['hyb'][1]:.2f}) |"
        )

    lines.extend([
        "",
        "## 3. Refus hors corpus & Zéro Hallucination (FR / EN / AR)",
        "",
        f"Taux de refus déterministe correct : **{ooc_refused} / {len(out_corpus)} ({ooc_refused/len(out_corpus):.0%})**.",
        "",
        "| ID | Langue | Cas | Question | Refus | Motif | Extrait réponse |",
        "| :--- | :---: | :--- | :--- | :---: | :--- | :--- |",
    ])
    for qid, lang, cat, q, refused, reason, snip in ooc_rows:
        safe_q = q.replace("|", "/")
        lines.append(
            f"| {qid} | {lang.upper()} | {cat} | {safe_q} | **{'OUI' if refused else 'NON'}** | `{reason}` | {snip} |"
        )
    lines.append("")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    section_text = "\n".join(lines).strip()
    start_tag, end_tag = "<!-- SECTION:MULTILINGUAL_START -->", "<!-- SECTION:MULTILINGUAL_END -->"
    if REPORT_PATH.exists():
        existing = REPORT_PATH.read_text(encoding="utf-8")
        if start_tag in existing and end_tag in existing:
            updated = re.sub(
                re.escape(start_tag) + r".*?" + re.escape(end_tag),
                lambda _: f"{start_tag}\n{section_text}\n{end_tag}",
                existing,
                flags=re.S,
            )
            REPORT_PATH.write_text(updated, encoding="utf-8")
            print(f"\nRapport mis à jour : {REPORT_PATH}")
            return 0
    REPORT_PATH.write_text(f"{start_tag}\n{section_text}\n{end_tag}\n", encoding="utf-8")
    print(f"\nRapport écrit : {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
