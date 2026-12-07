"""
evaluate_heldout.py
Blind evaluation on 10 held-out questions (outside tuning benchmarks of 13 & 25)
+ 3 out-of-corpus refusal tests + exact 40-drug coverage report.

Outputs:
    docs/semaine2_evaluation_couverture.md (section HELDOUT)
"""

import csv
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import bm25_v4, similarity_search, hybrid_search_v2, rag_pipeline

HELDOUT_PATH = ROOT / "tests" / "benchmark_heldout_10.csv"
ENTITIES_PATH = ROOT / "data" / "entities.csv"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
REPORT_PATH = ROOT / "docs" / "semaine2_evaluation_couverture.md"

REFUSAL_MARKERS = [
    "ne figure", "ne contient", "pas d'information", "aucune information",
    "n'est pas mentionn", "ne sont pas mentionn", "ne précise pas",
    "ne permet pas", "absent", "hors", "indisponible", "non disponible",
    "extraits fournis ne", "sources fournies ne", "je ne dispose pas",
    "impossible de répondre", "pas disponible", "non trouvé",
]


def _norm(s: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFKD", str(s).lower())
        if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _eval_retriever(search_fn, query: str, expected_id: str, k: int = 5) -> tuple[int, float, int | None]:
    results = search_fn(query, k=k)
    ids = [r.get("chunk_id") for r in results]
    if expected_id in ids:
        rank = ids.index(expected_id) + 1
        return 1, 1.0 / rank, rank
    return 0, 0.0, None


def _is_refusal(answer: str) -> bool:
    low = answer.lower()
    return any(m in low for m in REFUSAL_MARKERS)


def compute_coverage() -> dict:
    entities = []
    with ENTITIES_PATH.open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            dci_fr = r["dci_fr"]
            base = _norm(re.sub(r"\(.*?\)", "", dci_fr))
            entities.append((dci_fr, base))

    sources_by_drug = defaultdict(set)
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            d = _norm(c.get("drug", ""))
            src = _norm(c.get("source_name", ""))
            sec = _norm(c.get("section", ""))
            tag = (
                "NOMENCLATURE" if ("nomenclature" in sec or "nomenclature" in src) else
                "ANPP" if "anpp" in src else
                "DAILYMED" if "dailymed" in src else
                "EMA" if "ema" in src else
                "ANSM" if "ansm" in src else src.upper()
            )
            for dci_fr, base in entities:
                if d == base or d.startswith(base + " ") or base in d:
                    sources_by_drug[dci_fr].add(tag)

    anpp_ok, foreign_only, nom_only, absent = [], [], [], []
    rows = []
    for dci_fr, _ in entities:
        srcs = sorted(sources_by_drug.get(dci_fr, set()))
        if "ANPP" in srcs:
            status = "Notice officielle ANPP"
            anpp_ok.append(dci_fr)
        elif any(s in srcs for s in ("DAILYMED", "EMA", "ANSM")):
            status = "Source étrangère uniquement"
            foreign_only.append(dci_fr)
        elif srcs:
            status = "Source clinique absente (Nomenclature seule)"
            nom_only.append(dci_fr)
        else:
            status = "Source totalement absente"
            absent.append(dci_fr)
        rows.append((dci_fr, ", ".join(srcs) if srcs else "Aucune", status))

    return {
        "total": len(entities),
        "anpp": anpp_ok,
        "foreign_only": foreign_only,
        "nom_only": nom_only,
        "absent": absent,
        "rows": rows,
    }


def main():
    with HELDOUT_PATH.open("r", encoding="utf-8-sig") as f:
        items = list(csv.DictReader(f))

    in_corpus = [x for x in items if x["type"] == "in_corpus"]
    out_corpus = [x for x in items if x["type"] == "out_of_corpus"]

    # 1. Evaluate BM25, Semantic, Hybrid per question
    per_q = []
    totals = {
        "bm25": {"r": 0, "mrr": 0.0},
        "sem": {"r": 0, "mrr": 0.0},
        "hyb": {"r": 0, "mrr": 0.0},
    }

    print("=== ÉVALUATION HORS RÉGLAGE (10 QUESTIONS INÉDITES) ===")
    for item in in_corpus:
        qid = item["id"]
        q = item["question"]
        exp = item["expected_chunk_id"].strip()

        b_r, b_mrr, b_rk = _eval_retriever(bm25_v4.search, q, exp, k=5)
        s_r, s_mrr, s_rk = _eval_retriever(similarity_search.search, q, exp, k=5)
        h_r, h_mrr, h_rk = _eval_retriever(hybrid_search_v2.search, q, exp, k=5)

        totals["bm25"]["r"] += b_r
        totals["bm25"]["mrr"] += b_mrr
        totals["sem"]["r"] += s_r
        totals["sem"]["mrr"] += s_mrr
        totals["hyb"]["r"] += h_r
        totals["hyb"]["mrr"] += h_mrr

        per_q.append({
            "id": qid,
            "section": item["section_cible"],
            "question": q,
            "expected": exp,
            "bm25": (b_r, b_mrr, b_rk),
            "sem": (s_r, s_mrr, s_rk),
            "hyb": (h_r, h_mrr, h_rk),
        })
        print(
            f"{qid} | BM25: R={b_r} MRR={b_mrr:.2f} | "
            f"SEM: R={s_r} MRR={s_mrr:.2f} | "
            f"HYB: R={h_r} MRR={h_mrr:.2f}"
        )

    n = len(in_corpus)
    print("\n--- MOYENNES (10 QUESTIONS HORS RÉGLAGE) ---")
    for name, key in [("BM25", "bm25"), ("Sémantique", "sem"), ("Hybride RRF", "hyb")]:
        print(f"{name:12s} | Recall@5: {totals[key]['r']/n:.2%} ({totals[key]['r']}/{n}) | MRR: {totals[key]['mrr']/n:.4f}")

    # 2. Evaluate out-of-corpus refusal on full RAG pipeline
    print("\n=== TEST HORS CORPUS (REFUS / ZÉRO HALLUCINATION) ===")
    ooc_results = []
    refused_count = 0
    for item in out_corpus:
        qid = item["id"]
        q = item["question"]
        res = rag_pipeline.answer_question(q, k=5)
        ans = res.get("answer", "")
        refused = _is_refusal(ans)
        if refused:
            refused_count += 1
        snippet = ans.replace("\n", " ")[:220]
        ooc_results.append((qid, item["section_cible"], q, refused, snippet))
        print(f"{qid} | Refus détecté: {'OUI' if refused else 'NON'} | {snippet}...")

    # 3. Compute 40-drug coverage
    cov = compute_coverage()

    # 4. Write Markdown report
    lines = [
        "# Évaluation Semaine 2 — Test hors réglage (10 questions), Refus hors corpus & Couverture des 40 médicaments",
        "",
        "## 1. Évaluation comparative hors réglage (10 questions inédites)",
        "",
        "Les 10 questions ci-dessous ont été rédigées sur des médicaments et chunks **absents des benchmarks de réglage (13 et 25 questions)**, sans aucune modification des paramètres ou boosts de `bm25_v4.py`, `similarity_search.py` et `hybrid_search_v2.py`.",
        "",
        "| ID | Section | Question | BM25 R@5 | BM25 MRR | Sémantique R@5 | Sémantique MRR | Hybride R@5 | Hybride MRR |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in per_q:
        lines.append(
            f"| {r['id']} | {r['section']} | {r['question']} "
            f"| {r['bm25'][0]} | {r['bm25'][1]:.2f} "
            f"| {r['sem'][0]} | {r['sem'][1]:.2f} "
            f"| {r['hyb'][0]} | {r['hyb'][1]:.2f} |"
        )

    lines.extend([
        f"| **Moyenne** | **10 questions** | **Score global hors réglage** "
        f"| **{totals['bm25']['r']/n:.0%} ({totals['bm25']['r']}/{n})** | **{totals['bm25']['mrr']/n:.4f}** "
        f"| **{totals['sem']['r']/n:.0%} ({totals['sem']['r']}/{n})** | **{totals['sem']['mrr']/n:.4f}** "
        f"| **{totals['hyb']['r']/n:.0%} ({totals['hyb']['r']}/{n})** | **{totals['hyb']['mrr']/n:.4f}** |",
        "",
        "## 2. Questions hors corpus (évaluation du refus / zéro hallucination)",
        "",
        f"Taux de refus correct : **{refused_count}/{len(out_corpus)} ({refused_count/len(out_corpus):.0%})**.",
        "",
        "| ID | Cas testé | Question | Refus propre | Extrait de la réponse RAG |",
        "| :--- | :--- | :--- | :---: | :--- |",
    ])
    for qid, cat, q, refused, snippet in ooc_results:
        safe_snip = snippet.replace("|", "/")
        lines.append(f"| {qid} | {cat} | {q} | **{'OUI' if refused else 'NON'}** | {safe_snip}... |")

    lines.extend([
        "",
        "## 3. Couverture chiffrée des 40 médicaments (`data/entities.csv`)",
        "",
        "| Catégorie de couverture | Nombre | Pourcentage | Médicaments concernés |",
        "| :--- | :---: | :---: | :--- |",
        f"| **Notice officielle algérienne (ANPP)** | **{len(cov['anpp'])} / {cov['total']}** | {len(cov['anpp'])/cov['total']:.1%} | {', '.join(cov['anpp'])} |",
        f"| **Source étrangère uniquement (DailyMed / EMA)** | **{len(cov['foreign_only'])} / {cov['total']}** | {len(cov['foreign_only'])/cov['total']:.1%} | {', '.join(cov['foreign_only'])} |",
        f"| **Source clinique absente (Nomenclature MIPH seule)** | **{len(cov['nom_only'])} / {cov['total']}** | {len(cov['nom_only'])/cov['total']:.1%} | {', '.join(cov['nom_only']) if cov['nom_only'] else '—'} |",
        f"| **Source totalement absente** | **{len(cov['absent'])} / {cov['total']}** | {len(cov['absent'])/cov['total']:.1%} | {', '.join(cov['absent']) if cov['absent'] else '—'} |",
        "",
    ])

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    section_text = "\n".join(lines).strip()
    start_tag, end_tag = "<!-- SECTION:HELDOUT_START -->", "<!-- SECTION:HELDOUT_END -->"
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
            return
    REPORT_PATH.write_text(f"{start_tag}\n{section_text}\n{end_tag}\n", encoding="utf-8")
    print(f"\nRapport généré avec succès : {REPORT_PATH}")


if __name__ == "__main__":
    main()