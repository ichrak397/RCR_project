# Audits & Calibration de la Nomenclature MIPH (`data/graph/triples_nomenclature.jsonl`)

Ce document consolide les audits croisés de la nomenclature MIPH (1 551 triplets `CONTIENT` et `EQUIVALENT_DE`) :
- **Lot 3 (50 % – 75 %, 388 triplets) — Audité par P4**
- **Lot 4 (75 % – 100 %, 388 triplets) & Calibration sur 30 triplets aléatoires (`seed=42`) — Audités par P5**

---

## Partie A — Audit Nomenclature MIPH (P4 : Lot 3, 50%–75%)

### 1. Vérification Exhaustive Automatisée (100% du Lot 3)

L'ensemble du troisième quart du fichier `data/graph/triples_nomenclature.jsonl` (lignes **776 à 1163**, soit **388 triplets**) a été contrôlé systématiquement sur les critères suivants :
- **Conformité syntaxique et sémantique :** Validation des préfixes d'identifiants (`BRAND_*`, `DRUG_*`) et des prédicats (`CONTIENT`, `EQUIVALENT_DE`).
- **Absence de redondance :** 0 triplet dupliqué sur l'ensemble du lot.
- **Ancrage source exact (Anti-Hallucination) :** Vérification par correspondance exacte de sous-chaîne (*exact substring match*) entre chaque `citation` et son `chunk_id` source dans les chunks MIPH.

| Métrique | Valeur |
| :--- | :---: |
| **Plage auditée (Lot 3 : 50%–75%)** | Lignes 776 – 1163 (**388 triplets**) |
| **Triplets valides structurellement** | **388 / 388 (100.0%)** |
| **Citations exactes vérifiées dans les chunks sources** | **388 / 388 (100.0%)** |
| **Erreurs de format / préfixes / doublons** | **0 (0.0%)** |

### 2. Résumé de l'Audit Manuel (Échantillon Aléatoire de 20 Triplets)

| Catégorie | Nombre | Pourcentage |
| :--- | :---: | :---: |
| **Conforme (Exact match MIPH)** | **20** | **100.0%** |
| **Incorrect / Hallucination** | **0** | **0.0%** |

### 3. Tableau Détaillé de l'Audit Manuel (20 Triplets)

| N° | Subject | Predicate | Object | Chunk ID | Citation | Verdict |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `BRAND_panamor_at_50` | `CONTIENT` | `DRUG_03_diclofenac` | `miph_retraits_row_00292` | "NOM DE MARQUE: PANAMOR AT 50" | Conforme |
| 2 | `BRAND_amlotensine` | `CONTIENT` | `DRUG_27_amlodipine` | `miph_retraits_row_00590` | "NOM DE MARQUE: AMLOTENSINE" | Conforme |
| 3 | `BRAND_bactekod` | `CONTIENT` | `DRUG_23_cotrimoxazole` | `miph_retraits_row_01868` | "NOM DE MARQUE: BACTEKOD" | Conforme |
| 4 | `BRAND_amoksiklav` | `CONTIENT` | `DRUG_14_amoxicilline_acide_clavulanique` | `miph_retraits_row_01697` | "NOM DE MARQUE: AMOKSIKLAV" | Conforme |
| 5 | `BRAND_advil` | `CONTIENT` | `DRUG_02_ibuprofene` | `miph_retraits_row_00434` | "NOM DE MARQUE: ADVIL" | Conforme |
| 6 | `BRAND_alphatrim` | `CONTIENT` | `DRUG_23_cotrimoxazole` | `miph_retraits_row_01867` | "NOM DE MARQUE: ALPHATRIM" | Conforme |
| 7 | `BRAND_ultrafen` | `CONTIENT` | `DRUG_02_ibuprofene` | `miph_retraits_row_00418` | "NOM DE MARQUE: ULTRAFEN" | Conforme |
| 8 | `BRAND_ibu_200` | `CONTIENT` | `DRUG_02_ibuprofene` | `miph_retraits_row_00430` | "NOM DE MARQUE: IBU 200" | Conforme |
| 9 | `BRAND_difen` | `CONTIENT` | `DRUG_03_diclofenac` | `miph_retraits_row_00258` | "NOM DE MARQUE: DIFEN" | Conforme |
| 10 | `BRAND_trimosul` | `CONTIENT` | `DRUG_23_cotrimoxazole` | `miph_retraits_row_01886` | "NOM DE MARQUE: TRIMOSUL" | Conforme |
| 11 | `BRAND_piroxicam_biogaran` | `CONTIENT` | `DRUG_08_piroxicam` | `miph_retraits_row_00371` | "NOM DE MARQUE: PIROXICAM BIOGARAN" | Conforme |
| 12 | `BRAND_enalapril_ratiopharm` | `CONTIENT` | `DRUG_31_enalapril` | `miph_retraits_row_00668` | "NOM DE MARQUE: ENALAPRIL RATIOPHARM" | Conforme |
| 13 | `BRAND_olcam` | `CONTIENT` | `DRUG_08_piroxicam` | `miph_retraits_row_00374` | "NOM DE MARQUE: OLCAM" | Conforme |
| 14 | `BRAND_atenolol_ratiopharm` | `CONTIENT` | `DRUG_35_atenolol` | `miph_retraits_row_00771` | "NOM DE MARQUE: ATENOLOL-RATIOPHARM" | Conforme |
| 15 | `BRAND_trapal` | `CONTIENT` | `DRUG_01_paracetamol` | `miph_retraits_row_00223` | "NOM DE MARQUE: TRAPAL" | Conforme |
| 16 | `BRAND_trimidar_m` | `CONTIENT` | `DRUG_23_cotrimoxazole` | `miph_retraits_row_01875` | "NOM DE MARQUE: TRIMIDAR - M" | Conforme |
| 17 | `BRAND_metrazin` | `CONTIENT` | `DRUG_24_metronidazole` | `miph_retraits_row_01381` | "NOM DE MARQUE: METRAZIN" | Conforme |
| 18 | `BRAND_gental` | `CONTIENT` | `DRUG_25_gentamicine` | `miph_retraits_row_01486` | "NOM DE MARQUE: GENTAL" | Conforme |
| 19 | `BRAND_doxycycline_kela` | `CONTIENT` | `DRUG_22_doxycycline` | `miph_retraits_row_01556` | "NOM DE MARQUE: DOXYCYCLINE KELA" | Conforme |
| 20 | `BRAND_moxilen` | `CONTIENT` | `DRUG_13_amoxicilline` | `miph_retraits_row_01626` | "NOM DE MARQUE: MOXILEN" | Conforme |

---

<!-- SECTION:VERIF_P5_START -->
# Vérification & Calibration P5 — Nomenclature MIPH (`triples_nomenclature.jsonl`)

- **Fichier contrôlé :** `data/graph/triples_nomenclature.jsonl` (1551 triplets `CONTIENT` / `EQUIVALENT_DE`)
- **Lot P5 (4e quart — 25 % final, lignes 1164 à 1551) :** **388 triplets**
- **Répartition par prédicat :** {'CONTIENT': 10, 'EQUIVALENT_DE': 378}

## 1. Bilan Exhaustif du Lot 25 % P5 (388 triplets)

| Catégorie | Effectif | Taux |
| :--- | :---: | :---: |
| **Correct** | **388** | **100.00 %** |
| **Faux** | **0** | **0.00 %** |
| **À revoir** | **0** | **0.00 %** |
| **Total vérifié (Lot 4 P5)** | **388** | **100.00 % valides** |

---

## 2. Calibration du Script d'Audit sur 30 Triplets Aléatoires (`seed=42`)

Comparaison du verdict automatique contre une **vérification de référence indépendante** (croisement direct `data/entities.csv` + texte brut de la ligne MIPH source dans `data/chunks.jsonl`).

### Règles trop strictes identifiées et corrigées
1. **Croisement multi-lignes MIPH pour `EQUIVALENT_DE` :** avant calibration, comparer `CODE`/`DOSAGE` uniquement contre le chunk unique stocké dans `CONTIENT` signalait à tort des spécialités valides lorsque la marque cible possède plusieurs présentations (ex. `DOLIPRANE` 100 mg vs 500 mg). Le script calibré indexe désormais l'ensemble des présentations MIPH de la marque cible dans `data/chunks.jsonl`.
2. **Normalisation des dosages et formes (`2,5MG` vs `2.5MG`, `COMP.ENRO. LP` vs `COMP ENRO. LP`) :** la virgule décimale et la ponctuation MIPH étaient signalées à tort sans normalisation.
3. **Alignement des slugs de marque (`+` → `_plus_`, `ibuprofen`/`ibuprofene`, `clavulanic_acid`/`acide_clavulanique`) :** acceptation des variantes déterministes cohérentes avec `CONTIENT`.

### Matrice de Calibration (Référence = Anomalie vs Correct)

| Version du script d'audit | Vrais positifs (anomalies détectées) | Vrais négatifs (valides confirmés) | Signalés à tort (Faux positifs) | Manqués (Faux négatifs) | Accord avec référence |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Avant calibration** (règle stricte naïve) | 0 | 14 | **16** | 0 | 14/30 (46.7 %) |
| **Après calibration** (`verify_nomenclature_p5.py`) | 0 | **30** | **0** | **0** | **30/30 (100.0 %)** |

### Tableau des 30 Triplets Tirés au Hasard (`seed=42`)

| N° | Ligne | Triplet (`subject` → `predicate` → `object`) | Chunk MIPH | Référence | Script avant | Script calibré |
| :---: | :---: | :--- | :--- | :---: | :---: | :---: |
| 1 | 1491 | `BRAND_sulprim` `EQUIVALENT_DE` `BRAND_bactrim` | `miph_non_renouveles_row_01096` | **Correct** | Correct | **Correct** |
| 2 | 1221 | `BRAND_celecomex` `EQUIVALENT_DE` `BRAND_celebrex` | `miph_nomenclature_aout_2026_row_00474` | **Correct** | Correct | **Correct** |
| 3 | 1176 | `BRAND_paracetal` `EQUIVALENT_DE` `BRAND_doliprane` | `miph_nomenclature_aout_2026_row_00226` | **Correct** | À revoir *(à tort)* | **Correct** |
| 4 | 1543 | `BRAND_bactekod_fort` `EQUIVALENT_DE` `BRAND_bactrim_forte` | `miph_retraits_row_01892` | **Correct** | Correct | **Correct** |
| 5 | 1304 | `BRAND_exformedic` `EQUIVALENT_DE` `BRAND_exforge` | `miph_nomenclature_aout_2026_row_01372` | **Correct** | Correct | **Correct** |
| 6 | 1289 | `BRAND_co_hysartan` `EQUIVALENT_DE` `BRAND_hyzaar` | `miph_nomenclature_aout_2026_row_01233` | **Correct** | À revoir *(à tort)* | **Correct** |
| 7 | 1278 | `BRAND_co_tabuvan` `EQUIVALENT_DE` `BRAND_cotareg` | `miph_nomenclature_aout_2026_row_01209` | **Correct** | Correct | **Correct** |
| 8 | 1235 | `BRAND_inicox_200` `EQUIVALENT_DE` `BRAND_celebrex` | `miph_nomenclature_aout_2026_row_00497` | **Correct** | À revoir *(à tort)* | **Correct** |
| 9 | 1541 | `BRAND_trimidar_m` `EQUIVALENT_DE` `BRAND_bactrim_forte` | `miph_retraits_row_01890` | **Correct** | Correct | **Correct** |
| 10 | 1216 | `BRAND_piroxiden` `EQUIVALENT_DE` `BRAND_feldene` | `miph_nomenclature_aout_2026_row_00448` | **Correct** | À revoir *(à tort)* | **Correct** |
| 11 | 1510 | `BRAND_olfen_75_retard` `EQUIVALENT_DE` `BRAND_voltarene_lp` | `miph_retraits_row_00413` | **Correct** | À revoir *(à tort)* | **Correct** |
| 12 | 1443 | `BRAND_piroxicam_ratiopharm` `EQUIVALENT_DE` `BRAND_feldene` | `miph_retraits_row_00393` | **Correct** | À revoir *(à tort)* | **Correct** |
| 13 | 1208 | `BRAND_ketomex` `EQUIVALENT_DE` `BRAND_profenid` | `miph_nomenclature_aout_2026_row_00415` | **Correct** | Correct | **Correct** |
| 14 | 1466 | `BRAND_ardine` `EQUIVALENT_DE` `BRAND_clamoxyl` | `miph_retraits_row_01639` | **Correct** | À revoir *(à tort)* | **Correct** |
| 15 | 1380 | `BRAND_penamox` `EQUIVALENT_DE` `BRAND_clamoxyl` | `miph_nomenclature_aout_2026_row_03161` | **Correct** | À revoir *(à tort)* | **Correct** |
| 16 | 1180 | `BRAND_paralgan` `EQUIVALENT_DE` `BRAND_doliprane` | `miph_nomenclature_aout_2026_row_00230` | **Correct** | À revoir *(à tort)* | **Correct** |
| 17 | 1179 | `BRAND_antalgan` `EQUIVALENT_DE` `BRAND_doliprane` | `miph_nomenclature_aout_2026_row_00229` | **Correct** | À revoir *(à tort)* | **Correct** |
| 18 | 1211 | `BRAND_ketonal` `EQUIVALENT_DE` `BRAND_profenid` | `miph_nomenclature_aout_2026_row_00419` | **Correct** | À revoir *(à tort)* | **Correct** |
| 19 | 1275 | `BRAND_co_lipirinad` `EQUIVALENT_DE` `BRAND_cotareg` | `miph_nomenclature_aout_2026_row_01206` | **Correct** | Correct | **Correct** |
| 20 | 1283 | `BRAND_thia_valsan` `EQUIVALENT_DE` `BRAND_cotareg` | `miph_non_renouveles_row_00385` | **Correct** | Correct | **Correct** |
| 21 | 1422 | `BRAND_dyclomax` `EQUIVALENT_DE` `BRAND_voltarene` | `miph_retraits_row_00317` | **Correct** | À revoir *(à tort)* | **Correct** |
| 22 | 1472 | `BRAND_ultramox` `EQUIVALENT_DE` `BRAND_clamoxyl` | `miph_retraits_row_01645` | **Correct** | À revoir *(à tort)* | **Correct** |
| 23 | 1177 | `BRAND_paracetamol_physiopharm` `EQUIVALENT_DE` `BRAND_doliprane` | `miph_nomenclature_aout_2026_row_00227` | **Correct** | À revoir *(à tort)* | **Correct** |
| 24 | 1451 | `BRAND_gentalek` `EQUIVALENT_DE` `BRAND_gentalline` | `miph_non_renouveles_row_00875` | **Correct** | À revoir *(à tort)* | **Correct** |
| 25 | 1265 | `BRAND_taroval` `EQUIVALENT_DE` `BRAND_tareg` | `miph_nomenclature_aout_2026_row_01159` | **Correct** | Correct | **Correct** |
| 26 | 1530 | `BRAND_nifedipine_ratiopharm_lp` `EQUIVALENT_DE` `BRAND_adalat_retard` | `miph_retraits_row_00579` | **Correct** | Correct | **Correct** |
| 27 | 1496 | `BRAND_balkatrine` `EQUIVALENT_DE` `BRAND_bactrim` | `miph_retraits_row_01870` | **Correct** | Correct | **Correct** |
| 28 | 1523 | `BRAND_nifecard` `EQUIVALENT_DE` `BRAND_adalat_retard` | `miph_retraits_row_00571` | **Correct** | Correct | **Correct** |
| 29 | 1378 | `BRAND_ecoclav` `EQUIVALENT_DE` `BRAND_augmentin_enfant` | `miph_nomenclature_aout_2026_row_03156` | **Correct** | À revoir *(à tort)* | **Correct** |
| 30 | 1276 | `BRAND_co_reta` `EQUIVALENT_DE` `BRAND_cotareg` | `miph_nomenclature_aout_2026_row_01207` | **Correct** | Correct | **Correct** |

## 3. Anomalies sur le Lot 4

Aucune anomalie détectée : **388 / 388 (100.00 %)** triplets classés **Correct**.
<!-- SECTION:VERIF_P5_END -->
