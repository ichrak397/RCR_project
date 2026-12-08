# Q2 Nomenclature — Ampicillin Group B (8 Chunks) Mapping Decision

**Date:** 2026-12-08
**Branch / HEAD:** `p3-foreign` / `27f12e3`
**Status:** **ONTOLOGY OWNER DECISION RECORDED (2026-12-08) — KEPT OUT OF CATALOGUE (`0` TRIPLES)**
**Verified Sources:**
- `data/chunks.jsonl` (`miph_retraits_row_01698`, `01699`, `01703`, `01705`, `01732`, `01734`, `01736`, `01737`)
- `data/entities.csv` (40 canonical substances `DRUG_01`..`DRUG_40`)
- `src/extract_nomenclature.py` (`resolve_all_canonical_drug_ids`)
- `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` (`0` triples — unchanged)
- `docs/ontology.md` (§1: 40-drug fixed ontology)

---

## 1. Current Evidence Summary

1. **Catalogue status (`data/entities.csv`):** Ampicillin / Ampicilline (ATC `J01CA01`) is **absent** from the 40-drug catalogue. Only `DRUG_13_amoxicilline` (`J01CA04`) and `DRUG_14_amoxicilline_acide_clavulanique` (`J01CR02`) are catalogued aminopenicillins.
2. **Clinical / ontological separation:** Ampicillin (`J01CA01`) and Amoxicillin (`J01CA04`) are **distinct active substances** (different INN, oral bioavailability, dosing regimens, and official registration identities) and **must never be merged or mapped to one another**.
3. **Chunk status (`data/chunks.jsonl`):** All 8 records belong to `section="Retraits"`, carry `catalogue_dci=null` and `catalogue_match_type="unmatched"`, and represent withdrawn/abrogated Algerian registrations (`1996`–`2014`).
4. **Resolver behavior (`src/extract_nomenclature.py`):** `resolve_all_canonical_drug_ids()` returns `[]` for all 8 chunks, and `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` intentionally contains **0** triples.

---

## 2. Verified Chunk Table & Proposed Disposition

| Chunk ID | Brand (`brand`) | DCI (`dci`) | ATC Code (`chunk.atc` / Reference WHO) | Strength / Form (`strength` / `form`) | Registration (`registration_number`) | Withdrawal Status (`withdrawal_date` / `withdrawal_reason`) | Current Mapping | Proposed Disposition | Uncertainty / Governance Note |
| :--- | :--- | :--- | :---: | :--- | :---: | :--- | :---: | :--- | :--- |
| `miph_retraits_row_01698` | `GOBEMICINA` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `500MG` / `PDRE. ET SOLV. P. SOL. INJ.` | `154/13 G 053/99` | `2009-03-07T00:00:00` — *RETRAIT PAR LE DETENTEUR POUR MOTIF COMMERCIAL* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope (`docs/ontology.md` §1); never map to `DRUG_13_amoxicilline`. |
| `miph_retraits_row_01699` | `AMIPAC` | `AMPICILLINE (SOUS FORME SODIQUE)` | `null` (WHO: `J01CA01`) | `500MG/FL. DE PDRE` / `PDRE. ET SOLV. SOL. INJ. IM/IV` | `352/13 G 053/06` | `2011-05-08T00:00:00` — *RETRAIT PAR LE MSPRH POUR INTERDICTION D'IMPORTATION* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Sodium salt form (`SOUS FORME SODIQUE`); would require salt-normalization rule only if catalogue expands. |
| `miph_retraits_row_01703` | `ULTRACILLIN` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `500MG/FL. DE PDRE` / `PDRE.SOL.INJ.` | `118/13 G 053/98` | `2011-05-08T00:00:00` — *RETRAIT PAR LE MSPRH POUR INTERDICTION D'IMPORTATION* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope. |
| `miph_retraits_row_01705` | `TOTAPEN` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `500MG/FL. DE PDRE` / `PDRE.SOL.INJ.` | `017/13 G 053/96` | `2014-12-21T00:00:00` — *RETRAIT PAR LE DETENTEUR POUR MOTIF COMMERCIAL* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope. |
| `miph_retraits_row_01732` | `STOPAN` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `250MG/5ML` / `SUSP.BUV.` | `160/13 G 056/99` | `ABROGATION` — *PRODUIT NON COMMERCIALISE ET DECISION NON RENOUVELEE* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope; non-ISO `withdrawal_date` string (`"ABROGATION"`). |
| `miph_retraits_row_01734` | `ANTIBIOPENE` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `250MG/5ML` / `SUSP.BUV.` | `076/13 G 056/97` | `RETRAIT` — *RETRAIT PAR LE DETENTEUR POUR MOTIF COMMERCIAL* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope; non-ISO `"RETRAIT"`. |
| `miph_retraits_row_01736` | `PAMECIL` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `250MG` / `GLES.` | `178/13 G 057/99` | `2007-06-12T00:00:00` — *RETRAIT PAR LE DETENTEUR POUR MOTIF COMMERCIAL* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope. |
| `miph_retraits_row_01737` | `ANTIBIOPENE` | `AMPICILLINE` | `null` (WHO: `J01CA01`) | `250MG` / `GLES.` | `076/13 G 057/97` | `RETRAIT` — *RETRAIT PAR LE DETENTEUR POUR MOTIF COMMERCIAL* | Unresolved (`[]`) | **Keep excluded as out-of-catalogue withdrawn product** (`0` triples added) | Out of fixed 40-drug scope; distinct capsule strength (`250MG GLES.`) with non-ISO `"RETRAIT"`. |

---

## 3. Recorded Ontology Owner Decision (2026-12-08)

The Ontology Owner has explicitly approved and recorded the following formal disposition:

1. **Keep Ampicillin out of the catalogue:** `AMPICILLINE` (WHO ATC `J01CA01`) remains excluded from `data/entities.csv` (`40` fixed canonical drugs `DRUG_01`..`DRUG_40`; no `DRUG_41_ampicilline` created).
2. **Preserve all 8 Ampicillin chunks unchanged in the `Retraits` section:** `miph_retraits_row_01698`, `miph_retraits_row_01699`, `miph_retraits_row_01703`, `miph_retraits_row_01705`, `miph_retraits_row_01732`, `miph_retraits_row_01734`, `miph_retraits_row_01736`, and `miph_retraits_row_01737` remain unmodified in `data/chunks.jsonl` (`section="Retraits"`, `catalogue_dci=null`, `catalogue_match_type="unmatched"`).
3. **Do not create any nomenclature triples for Ampicillin:** `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` remains empty (`0` triples).
4. **Do not map Ampicillin to Amoxicillin:** Ampicillin (`J01CA01`) must never be mapped or merged to `DRUG_13_amoxicilline` (`J01CA04`) or `DRUG_14_amoxicilline_acide_clavulanique` (`J01CR02`).
5. **Reconsideration condition:** Integration of Ampicillin may be reconsidered **only** after an official reference and an approved ontology mapping are available.
