# ANSM Five `A_REVOIR` Cases — Recorded Technical Decisions

**Date:** 2026-12-08
**Repository:** `D:\RCR_project` (branch `p3-foreign`, HEAD `27f12e3`)
**Decision Authority:** Technical decisions recorded by the **Project Reviewer** (technical review and documentation delegated by the professor), grounded in [ansm_five_cases_technical_decisions_proposal.md](file:///D:/RCR_project/docs/ansm_five_cases_technical_decisions_proposal.md).

> [!IMPORTANT]
> **RUNTIME SAFETY & CLINICAL APPROVAL BOUNDARY:**
> These recorded entries are **technical extraction/ontology decisions only**, strictly separate from clinical authorization (`CLINICAL_REVIEW_REQUIRED`).
> - All five triples remain **`legacy_unreviewed` / blocked** from active clinical reasoning under `src/ansm_review_policy.py` (`is_blocked_for_active_reasoning(...) == True`).
> - All five rows in `data/graph/ansm_manual_review_30.jsonl` remain **`A_REVOIR`** unchanged.
> - **Zero** `approved_active`, **zero** `approval_ref`, and **zero** production `applicability` objects have been written or invented.

---

## 1. Summary of Recorded Technical Decisions

| Case | Triple ID (`Line`) | Subject ↔ Object (`Level`) | Chunk ID (`PDF Page`) | Recorded Technical Decision | Linked Sibling(s) | Runtime / Clinical Status |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| **#2** | `t:b59fee7a8301` (`L8`) | `CLS_antagonistes_des_canaux_calciques` ↔ `CLS_inhibiteurs_puissants_du_cyp3a4` (`precaution_emploi`) | `ansm_classe_antagonistes_des_canaux_calciques_0004` (PDF p.18 / printed p.17) | **`PROPOSED_CORRECT`** | `L57` (`t:1ce473929210`, CYP3A4 mirror) | **Blocked (`legacy_unreviewed`)**; `CLINICAL_REVIEW_REQUIRED` |
| **#10** | `t:7ab5a819d87c` (`L7`) | `CLS_antagonistes_des_canaux_calciques` ↔ `CLS_inhibiteurs_puissants_du_cyp3a4` (`association_deconseillee`) | `ansm_classe_antagonistes_des_canaux_calciques_0004` (PDF p.18 / printed p.17) | **`PROPOSED_REJECT`** | **`#21`** (`L56`, `t:b2ad1fd23857`) | **Blocked (`legacy_unreviewed`)**; `CLINICAL_REVIEW_REQUIRED` |
| **#21** | `t:b2ad1fd23857` (`L56`) | `CLS_antagonistes_des_canaux_calciques` ↔ `CLS_inhibiteurs_puissants_du_cyp3a4` (`association_deconseillee`) | `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` (PDF **p.138** / printed p.137) | **`PROPOSED_REJECT`** | **`#10`** (`L7`, `t:7ab5a819d87c`) | **Blocked (`legacy_unreviewed`)**; `CLINICAL_REVIEW_REQUIRED` |
| **#24** | `t:44f5bf7b7cef` (`L45`) | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` ↔ `CLS_inhibiteurs_de_l_enzyme_de_conversion` (`precaution_emploi`) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` (PDF p.83 / printed p.82) | **`PROPOSED_CORRECT`** | `L53` (`t:302730055a7d`), `L55`/`L62` (`DRUG_39_spironolactone`), `ASDEC` `L44`/`L52` | **Blocked (`legacy_unreviewed`)**; `CLINICAL_REVIEW_REQUIRED` |
| **#29** | `t:31dc2d3aa1c7` (`L42`) | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` ↔ `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` (`precaution_emploi`) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` (PDF p.83 / printed p.82; mirrored p.18) | **`PROPOSED_CORRECT`** | `L12` (`t:c9d656db6cf5`), `ASDEC` `L41`/`L11` *(no substance fallback)* | **Blocked (`legacy_unreviewed`)**; `CLINICAL_REVIEW_REQUIRED` |

---

## 2. Case-by-Case Technical Rationale & Documented Evidence

### Case #2 — `t:b59fee7a8301` → **`PROPOSED_CORRECT`**
- **Verified Evidence:** `triples_ansm_interactions.jsonl` line `8`; chunk `ansm_classe_antagonistes_des_canaux_calciques_0004` (`ansm_entries.jsonl` L43); `thesaurus_ansm_2026.pdf` **p.18** (printed p.17): *"Précaution d'emploi: - avec les autres antagonistes des canaux calciques."* (`ansm_manual_review_30.jsonl` `review_number=2`).
- **Technical Rationale:** Within the 40-drug `data/entities.csv` catalogue (`triples_ansm.jsonl` `L5`, `L6`, `L77`), `CLS_antagonistes_des_canaux_calciques` contains **only** `DRUG_27_amlodipine` (`C08CA01`) and `DRUG_28_nifedipine` (`C08CA05`), and `CLS_inhibiteurs_puissants_du_cyp3a4` contains **only** `DRUG_19_clarithromycine` (`J01FA09`). Because excluded `lercanidipine` is not in the catalogue, `precaution_emploi` accurately governs the catalogued dihydropyridines (`amlodipine`, `nifedipine`), subject to technical enrichment in Phase B with an explicit `class_with_exclusions` constraint (synchronized identically with mirror edge `L57`, `t:1ce473929210`).
- **Remaining Gate:** Remains blocked (`legacy_unreviewed`, `A_REVOIR`) until clinical review documents approval and `approval_ref` (`CLINICAL_REVIEW_REQUIRED`).

### Cases #10 (`t:7ab5a819d87c`) & #21 (`t:b2ad1fd23857`) — Linked Disposition → **`PROPOSED_REJECT`**
- **Verified Evidence:**
  - **Case #10:** `triples_ansm_interactions.jsonl` line `7`; chunk `ansm_classe_antagonistes_des_canaux_calciques_0004` (`ansm_entries.jsonl` L43); `thesaurus_ansm_2026.pdf` **p.18** (printed p.17); `ansm_manual_review_30.jsonl` `review_number=10`.
  - **Case #21:** `triples_ansm_interactions.jsonl` line `56`; chunk `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` (`ansm_entries.jsonl` L305); `thesaurus_ansm_2026.pdf` **p.138** (printed p.137, entire sub-block appears at bottom of p.138; p.139 begins `+ ANTISPASMODIQUES URINAIRES`); `ansm_manual_review_30.jsonl` `review_number=21`.
  - **Shared Source Text:** *"Association déconseillée: - avec la lercanidipine."*
- **Linked Disposition Explanation:** Cases `#10` and `#21` are **symmetric reciprocal extractions of the exact same ANSM interaction** and resolve to the **exact same canonical edge** (`CLS_antagonistes_des_canaux_calciques` ↔ `CLS_inhibiteurs_puissants_du_cyp3a4`, `association_deconseillee`). Under `src/ansm_review_policy.py` (`applicability_scope_conflict`), both evidence items on a gated edge must share an identical scope/disposition or runtime fails closed with a scope conflict.
- **Technical Rationale for `PROPOSED_REJECT`:** In both source monographs, `association_deconseillee` applies **exclusively** to `lercanidipine`, which is absent from `data/entities.csv`. Promoting this single-substance rule into an unqualified class-to-class edge creates an over-generalization defect (`PORTEE_DE_LA_RELATION`) that would falsely trigger `association_deconseillee` for `DRUG_27_amlodipine` and `DRUG_28_nifedipine` (`triples_ansm.jsonl` `L5`, `L6`), contradicting Case `#2` (`precaution_emploi`). Both `#10` and `#21` are therefore technically marked **`PROPOSED_REJECT`** (recommended target Phase B status: `quarantined` at class level, preserving source evidence without firing on `amlodipine`/`nifedipine`).
- **Remaining Gate:** Both remain blocked (`legacy_unreviewed`, `A_REVOIR`) pending clinical/ontology confirmation of quarantine (vs `substance_reference_text` or future catalogue expansion) (`CLINICAL_REVIEW_REQUIRED`).

### Case #24 — `t:44f5bf7b7cef` → **`PROPOSED_CORRECT`**
- **Verified Evidence:** `triples_ansm_interactions.jsonl` line `45`; chunk `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` (`ansm_entries.jsonl` L251); `thesaurus_ansm_2026.pdf` **p.83** (printed p.82): *"Précaution d'emploi : - pour la spironolactone à des doses comprises entre 12,5 mg et 50 mg/jour, et pour l’éplérénone utilisées dans le traitement de l'insuffisance cardiaque, ainsi qu'en cas d'hypokaliémie..."* (`ansm_manual_review_30.jsonl` `review_number=24`).
- **Technical Rationale:** Text matches PDF p.83 verbatim, and `DRUG_39_spironolactone` (`L49`, `C03DA01`) is the sole catalogued member of `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` (`éplérénone` is out of catalogue) interacting with catalogued IECs (`DRUG_29_perindopril`, `DRUG_30_ramipril`, `DRUG_31_enalapril`; `L74–L76`). Technically sound as an extraction requiring structured Phase B `conditional_class_interaction` qualification (`spironolactone`, dose + clinical context) aligned identically with reciprocal class edge `L53` (`t:302730055a7d`).
- **Remaining Gate:** Remains blocked (`legacy_unreviewed`, `A_REVOIR`); clinical reviewer must verify allowable `clinical_contexts`, reconcile relationship to co-occurring `ASDEC` (`L44`/`L52`) and stricter NYHA III/IV substance-level triples (`L55` `t:ec96addfe0b4`, `L62` `t:2cddbe820e0c`), and issue clinical approval (`CLINICAL_REVIEW_REQUIRED`).

### Case #29 — `t:31dc2d3aa1c7` → **`PROPOSED_CORRECT`**
- **Verified Evidence:** `triples_ansm_interactions.jsonl` line `42`; chunk `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` (`ansm_entries.jsonl` L248); `thesaurus_ansm_2026.pdf` **p.83** (printed p.82; mirrored on p.18 under `ARA II`), `ansm_manual_review_30.jsonl` `review_number=29`.
- **Technical Rationale:** Text matches PDF p.83 verbatim. `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` maps to `DRUG_32_losartan` (`L7`) and `DRUG_33_valsartan` (`L8`), and `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` maps solely to `DRUG_39_spironolactone` (`L49`). Crucially, **`triples_ansm_interactions.jsonl` has no substance-level `ARA II ↔ DRUG_39_spironolactone` fallback triple**, so qualifying this class edge (aligned with mirror `L12`, `t:c9d656db6cf5`) via structured `conditional_class_interaction` criteria is technically necessary to preserve dose- and context-restricted `PE` coverage.
- **Remaining Gate:** Remains blocked (`legacy_unreviewed`, `A_REVOIR`); clinical reviewer must define/approve exact clinical context rules, coordinate co-occurring `ASDEC` (`L41`/`L11`), and provide clinical `approval_ref` (`CLINICAL_REVIEW_REQUIRED`).

---

## 3. Technical vs Clinical Governance Separation

| Layer | Responsibility | Current State (2026-12-08) |
| --- | --- | --- |
| **Technical Extraction & Mapping Review (This Document)** | Verify PDF verbatim fidelity, entity/class membership in `entities.csv` / `triples_ansm.jsonl`, mirror pairs, and Phase A schema compatibility (`PROPOSED_CORRECT` for `#2, #24, #29`; `PROPOSED_REJECT` for `#10, #21`). | **Recorded by Project Reviewer** (non-mutating documentation) |
| **Clinical Authorization & Activation (`CLINICAL_REVIEW_REQUIRED`)** | Clinically validate interaction levels, confirm allowable context/dose rules, transition `review_status` (`approved_active` / `quarantined`), supply `approval_ref`, and build verified `applicability` objects. | **Pending — Not Started**; all 5 cases remain **`A_REVOIR`** & **`legacy_unreviewed` (blocked)** |
