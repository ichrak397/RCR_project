# Pharmeazor — Medication Knowledge Base

Project 2 of the RCR module — M1-AI.

## Overview

Pharmeazor is a document-based assistant project intended primarily for pharmacists and
healthcare students. It is designed to retrieve reliable information about medicines marketed
or registered in Algeria, compare multiple sources, and provide answers with verifiable citations.

The project covers:

- medicine identification, including brand name, INN and ATC code;
- indications, contraindications, dosages, adverse effects and interactions;
- finding Algerian equivalents with the same INN, dosage and pharmaceutical form;
- detecting disagreements between sources and presenting their provenance.

The project is currently at the stage of building its document base and defining its baseline.
The data, mission and test questions are available; document ingestion, RAG search and answer
generation still need to be implemented in `src/`.

## Sources and Data

Documents are organized by authority level and origin:

- `data/raw/official/`: Algerian official documents, including ANPP and the national formulary;
- `data/raw/foreign/`: foreign institutional references, such as ANSM, DailyMed and EMA;
- `data/raw/portals/`: Algerian professional portals, including Pharm'Net, MEDAlgérie and
  dzair-pharma;
- `data/clean/`: cleaned text versions intended for extraction and search.

The current catalogue describes 40 medicines across analgesics and anti-inflammatory drugs,
antibiotics and antihypertensives. Provenance metadata, URLs, source levels and terms of use
are stored in `docs/Provenance.csv`. Official-source records are generated in the shared
JSONL format by `src/make_official_records.py`; their coverage is reported in
`docs/official_coverage.md`.

The repository contains 14 cleaned ANPP RCPs and the August 2026 MIPH nomenclature export.
Coverage is partial: the coverage note distinguishes medicines present in the nomenclature
from medicines with a collected tier-1 ANPP RCP. Extracted adverse-effects tables are flagged
for manual verification because PDF text extraction may lose their original column layout.

## Planned Workflow

The target system should:

1. load and clean documents;
2. extract relevant passages and their metadata;
3. search for passages relevant to a question;
4. compare information from multiple sources;
5. flag contradictions and prioritize official sources;
6. generate a concise answer with precise references.

The planned model is `openai/gpt-oss-120b` through Groq. The Week 1 baseline uses Gemini alone,
without documents, to measure errors before adding the RAG system.

## Repository Structure

```text
data/
├── raw/       # Collected documents organized by origin
└── clean/     # Cleaned documents
docs/
├── mission.md          # Objectives, limitations and response rules
├── drugs.csv           # Catalogue of 40 medicines
├── Provenance.csv      # Sources and terms of use
├── official_coverage.md # Official-source coverage and extraction notes
└── test_questions.md   # Baseline questions and expected answers
src/                    # Collection, extraction, search and generation (to be developed)
tests/                  # Automated tests and saved answers (to be developed)
```

## Safety and Limitations

Pharmeazor is a documentation research aid, not a diagnostic or prescribing tool. It must not
recommend personalized treatment, invent a dosage, or present medical information without a
verifiable source. When information is missing or contradictory, the system must state this
clearly and avoid unsupported conclusions.

Answers must remain grounded in the retrieved documents. Official sources take priority; forums
and blogs are excluded. API keys must never be committed to the repository and must be provided
through a local `.env` file.

## Documentation

- [Mission and detailed rules](docs/mission.md)
- [Medicine catalogue](docs/drugs.csv)
- [Source provenance](docs/Provenance.csv)
- [Test questions](docs/test_questions.md)

## Team

| Role | Name |
|------|-----|
| Leader | ... |
| Official sources | ... |
| Foreign sources | ... |
| Catalogue, portals and questions | ... |
| Baseline LLM | ... |

## P3 (this repository: branch p3-foreign)

P3 deliverables present in the working tree (some files may be **untracked** in Git and **not committed/merged** unless staged/committed; do not assume they are in `main`).

- Rules engine (deterministic, explainable): `src/rules_engine.py`
- P3 rules tests: `tests/test_rules_engine_p3.py` (run locally, e.g. `python -m unittest discover -s tests -p "test_rules_engine_p3.py" -v`)
- P3 rules documentation: `docs/p3_rules_engine.md`
- ANSM evidence report (Week 3): `docs/rapport_preuve_ansm_week3.md`

Q2 nomenclature (MIPH, P3 allocation context, working tree artifacts where present):

- Raw Q2 JSONL (may be untracked): `data/clean/official/nomenclature_miph_p3_25.jsonl`
- Reports/investigations: `docs/p3_final_report.md`, `docs/p3_remaining_scope_audit.md`, `docs/p3_q2_105_gap_investigation.md`
- Supplemental (P3-owned, separate from shared graph): `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` and `docs/p3_q2_retraits_supplemental_report.md` (may be untracked)

### Q2 Retraits — verified reconciliation (latest, supersedes earlier conflicting counts in some reports)

From the latest read-only reconciliation (2026-12-08) against `docs/p3_q2_105_gap_investigation.md`, `data/chunks.jsonl`, `src.extract_nomenclature` resolver rules, and `data/graph/triples_nomenclature.jsonl`:

- **Group A (105 unique `miph_retraits_row_*` IDs listed in `docs/p3_q2_105_gap_investigation.md`):** each is resolvable by the current resolver to ≥1 canonical `DRUG_*`; for each, the corresponding semantic key `(BRAND_*, CONTIENT, DRUG_*)` is **already represented in the shared graph** (`triples_nomenclature.jsonl`) at the time of that check. **No triple was added** in the P3 supplemental file for Group A. Semantic presence in the shared graph does **not** by itself prove independent per-row provenance linkage beyond what the graph records.
- **Group B (separate, not in those 105):** `miph_retraits_row_01698, 01699, 01703, 01705, 01732, 01734, 01736, 01737` (ampicillin-related forms in chunks). These are **not** part of the 105 in the investigation report. With current resolver rules they map to **no canonical `DRUG_*`** (unresolved) and are **not** represented by added supplemental triples. They require an explicit ontology/mapping or business decision if coverage is desired.
- **Supplemental artifact:** `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` currently contains **zero triples**. This is intentional given the above; it does **not** mean all nomenclature gaps are closed.
- **Shared graph integration:** any change to `data/graph/triples_nomenclature.jsonl` or to extraction/merge behavior in `src/extract_nomenclature.py` **requires approval from the shared-graph/pipeline owner**. P3 has not performed that integration.

### Completed vs pending (accurate)

- **Completed (documented):** P3 Rules Engine and tests present in repo context; ANSM evidence report present; Q2 raw and reconciliation/investigation/supplemental documentation exist where listed; the 105-row investigation and the latest reconciliation are documented (including correction of earlier conflicting numeric narratives in P3 reports/README text as revised).
- **Pending / external:** owner-approved integration of any missing shared-graph relations remains pending; Group B (8 ampicillin chunks) unresolved without a mapping decision; broader P4/P5/nomenclature pipeline work is out of P3 scope unless explicitly authorized.

> Note: paths marked untracked in this branch are local working-tree artifacts until committed; this section reflects working-tree/documented status, not a guarantee they are merged into another branch.