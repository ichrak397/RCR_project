# P3 final report (evidence-based)

**Repo:** `D:\RCR_project`
**Branch:** `p3-foreign` (confirmed).
**Scope:** P3 responsibilities (Rules Engine + tests, ANSM validation, nomenclature Q2 raw + graph audit + 105-gap documentation/reconciliation). Four-medicine LLM extraction is **P4/P5-attributed** in repo docs (`docs/evaluation_reasoning_semaine4.md`) and is **not** claimed as P3. No staging/commit/push/reset/clean performed.

---

## Addendum 2026-12-08 (final close-out, corrected)

### Raw Q2 (revalidated)
- File: `data/clean/official/nomenclature_miph_p3_25.jsonl` (untracked in worktree). **SHA256:** `1e7a02a7d1413dafa5743227387fbe90af963ffaab692da59b9c20962f7d6dbd`.
- **1356** valid JSON records; indices **1357–2712** continuous, no dups; `p3_quarter="Q2_25pct"` for all; provenance `source_file data/clean/official/nomenclature_miph_2026-08.txt`, `source_version 2026-08-31 (Nomenclature Aout 2026)`.

### Q2 graph coverage (current `data/graph/triples_nomenclature.jsonl`)
- As previously recorded in this report’s earlier draft context: Q2-linked triple counts were summarized (see git history of this file). The **latest row-level reconciliation** (2026-12-08) supersedes conflicting narratives about the 105 Retraits candidates described below.

### 105 candidate gaps — latest verified reconciliation (supersedes earlier “not emitted in repro => pipeline gap only” framing in that narrow sense)
- Entry point referenced: `src/extract_nomenclature.py` (resolver/logic). Any temporary extraction outputs referenced earlier were written outside repo and not applied to the shared graph.
- **Reconciliation (read-only, 2026-12-08):** the **105 unique `miph_retraits_row_*` IDs** listed in `docs/p3_q2_105_gap_investigation.md` were checked against `data/chunks.jsonl`, the current `src.extract_nomenclature.resolve_all_canonical_drug_ids` rules (with `data/entities.csv`), and `data/graph/triples_nomenclature.jsonl`. Result: **all 105 are resolvable** to ≥1 canonical `DRUG_*` and **each has the corresponding semantic `CONTIENT` key `(BRAND_*, CONTIENT, DRUG_*)` already present** in the shared graph. **No P3-owned triples were added** to the shared graph; the supplemental file `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` remains **empty** (see `docs/p3_q2_retraits_supplemental_report.md`).
- **Important:** semantic presence in the shared graph does **not** by itself prove independent per-row provenance linkage for every listed chunk beyond existing graph records. The investigation report remains the detailed trace artifact.

### Separate group (not part of those 105) — 8 ampicillin-related chunks
`miph_retraits_row_01698, 01699, 01703, 01705, 01732, 01734, 01736, 01737` are **not** in the 105 set of `docs/p3_q2_105_gap_investigation.md`. Under current resolver rules they are **unresolved** (no canonical `DRUG_*` mapping). They are documented separately in `docs/p3_q2_retraits_supplemental_report.md`. No triples invented.

### Classification summary (historical note)
Earlier drafts used phrases such as “EXPECTED_NO_RELATION / POSSIBLE_EXTRACTION_GAP” for Q2 missing-row analyses. Those summaries are **not fully aligned** with the 2026-12-08 reconciliation above for the 105 Retraits list; **treat the reconciliation and `docs/p3_q2_retraits_supplemental_report.md` as authoritative** for that set.

### Rules Engine & ANSM
- `src/rules_engine.py`, `tests/test_rules_engine_p3.py`, `docs/p3_rules_engine.md`. Four families: Inheritance, Duplicate DCI, Class/Pregnancy, Substitution.
- `python -m unittest discover -s tests -p "test_rules_engine_p3.py" -v` → **Ran 26 tests, OK** (recorded previously).
- `python validate_triples.py` → **181/181 valid, 0 invalid** (`MEMBRE_DE` 119, `INTERAGIT_AVEC` 62) (recorded previously).

### Full test suite (recorded previously)
- `python -m unittest discover -s tests -v` → **Ran 41 tests in 92.041s, OK** (as recorded in earlier close-out notes).

### Documentation reconciled (this correction)
- `docs/p3_rules_engine.md` — P3 rules doc (local modifications may exist; not rewritten here except prior edit).
- `docs/p3_final_report.md` — this file (corrected addendum).
- `docs/p3_remaining_scope_audit.md` — corrected to match reconciliation.
- `docs/p3_q2_retraits_supplemental_report.md` — corrected to distinguish Group A (105) vs Group B (8).
- `README.md` — P3 section corrected (see file).

### Integrity
- Branch **p3-foreign**. No shared graph/medicine files modified by this documentation correction; no staging/commit/push performed in this step. Temp/repro artifacts remain outside repo unless already tracked/untracked as before.
