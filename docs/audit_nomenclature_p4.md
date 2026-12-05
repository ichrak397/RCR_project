# Preuve d'Audit — Nomenclature MIPH (P4 : Lot 3, 50%–75%)

## 1. Vérification Exhaustive Automatisée (100% du Lot 3)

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

## 2. Résumé de l'Audit Manuel (Échantillon Aléatoire de 20 Triplets)

| Catégorie | Nombre | Pourcentage |
| :--- | :---: | :---: |
| **Conforme (Exact match MIPH)** | **20** | **100.0%** |
| **Incorrect / Hallucination** | **0** | **0.0%** |

## 3. Tableau Détaillé de l'Audit Manuel (20 Triplets)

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