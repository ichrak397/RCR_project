# P3 Q2 — Investigation des 105 écarts candidats (reproduction temporaire)

**Date :** 2026-12-08 (reproductible localement).
**Contexte :** Audit précédent (2026-12-08) a classé 105 lignes Q2 (1357–2712) comme `POSSIBLE_EXTRACTION_GAP` selon une résolution logique (brand+DCI → DRUG canonique via règles de `src/extract_nomenclature.py`). Ce document rapporte la **reproduction contrôlée** de l’extraction complète via `python src\extract_nomenclature.py --out <temp_dir>\triples_nomenclature_repro.jsonl` (sortie écrite **uniquement** dans un répertoire temporaire hors dépôt : `C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl`). **Aucun écrasement** de `data/graph/triples_nomenclature.jsonl`.

## Résumé exécutif
- Lancement : `Total MIPH chunks read : 9595`, `Total triples generated : 1551 (CONTIENT: 1173, EQUIVALENT_DE: 378)`, fichier de sortie écrit en temp.
- Comparaison **par `row_index` (extrait de `chunk_id` row_#####)** pour les **105 candidats** (ceux ayant `resolved_drug_ids` non vide selon la logique de résolution) : **aucun triple généré** dans la sortie repro pour ces `row_index` (0/105 ont un `CONTIENT` généré rattaché à leur `chunk_id`/ligne). En pratique, pour ces 105, le `chunk_id` de provenance dans `data/chunks.jsonl` est de la forme **`miph_retraits_row_#####`** (ex. `miph_retraits_row_01473`) alors que l’extraction courante filtre/traite les chunks dont `chunk_id` contient `miph` mais **la génération de `CONTIENT`/`EQUIVALENT_DE` dans ce script s’appuie sur `miph_records` filtrés comme `source_name == "MIPH nomenclature" OR "miph" in chunk_id`** : ces enregistrements **sont bien lus** (9595 chunks MIPH au total) ; toutefois, dans le graphe courant, les triples Q2 utiles viennent majoritairement de chunks `miph_nomenclature_aout_2026_row_#####` et les 105 candidats correspondent à des lignes dont le chunk d’origine est **`miph_retraits_row_#####`** (catégorie « retraits » selon nommage).
- **Vérification** : pour des échantillons (`miph_retraits_row_01473`…), **aucun triple** présent dans `data/graph/triples_nomenclature.jsonl` et **aucun triple généré** par la reproduction actuelle pour ces mêmes `chunk_id`. **Verdict global sur les 105** : **`EXTRACTION_BUG` / cause racine : divergence de pipeline (source/chunk set `miph_retraits_*` non produit en triples par le script `src/extract_nomenclature.py` dans son flux actuel), pas une absence « attendue » par résolution d’ontologie** pour ces cas où la résolution retourne des DRUG valides — mais il s’agit d’un **défaut de couverture du pipeline d’extraction actuel** (portée des entrées/branches traitées), pas d’un simple manque de mapping DRUG pour les 105.

**Règle d’honnêteté (respectée)** : on ne déclare pas une correction appliquée au graphe partagé (non autorisée). Les corrections proposées sont **diagnostic + patch suggéré hors dépôt**, à valider par l’équipe (propriétaire P4/Pipeline).

## Tableau ligne par ligne (105)

| row_index (Q2) | chunk_id (chunks.jsonl) | brand | DCI (chunk) | resolved_drug_ids (règles extract) | triple CONTIENT généré en repro ? | déjà dans graphe courant ? | root_cause (preuve) | evidence | verdict |
|---:|---|---|---|---|---|---|---|---|---|
| 1473 | miph_retraits_row_01473 | GENTALLINE | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01473 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1477 | miph_retraits_row_01477 | GENTALEK | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01477 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1481 | miph_retraits_row_01481 | FERMENTMYCIN | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01481 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1485 | miph_retraits_row_01485 | GENTAMICINE | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01485 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1525 | miph_retraits_row_01525 | CEFTRIAXONA HIKMA | CEFTRIAXONE SODIQUE EXPRIME EN CEFTRIAXONE | `DRUG_17_ceftriaxone` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01525 ; résolution (extract_nomenclature.py rules)=['DRUG_17_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1526 | miph_retraits_row_01526 | ROCEPHIN | CEFTRIAXONE | `DRUG_17_ceftriaxone` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01526 ; résolution (extract_nomenclature.py rules)=['DRUG_17_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1527 | miph_retraits_row_01527 | NOVOSEF | CEFTRIAXONE | `DRUG_17_ceftriaxone` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01527 ; résolution (extract_nomenclature.py rules)=['DRUG_17_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1578 | miph_retraits_row_01578 | ZITHROMAX | AZITHROMYCINE | `DRUG_18_azithromycine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01578 ; résolution (extract_nomenclature.py rules)=['DRUG_18_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1579 | miph_retraits_row_01579 | ZITHRON | AZITHROMYCINE** (SOUS FORME MONOHYDRATE HEMIETHANOLATE) | `DRUG_18_azithromycine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01579 ; résolution (extract_nomenclature.py rules)=['DRUG_18_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1580 | miph_retraits_row_01580 | ZITHROMAX | AZITHROMYCINE | `DRUG_18_azithromycine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01580 ; résolution (extract_nomenclature.py rules)=['DRUG_18_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1581 | miph_retraits_row_01581 | ZETRON | AZITHROMYCINE | `DRUG_18_azithromycine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01581 ; résolution (extract_nomenclature.py rules)=['DRUG_18_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1592 | miph_retraits_row_01592 | FLAGYL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01592 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1594 | miph_retraits_row_01594 | BIODAZOLE | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01594 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1599 | miph_retraits_row_01599 | AMRIZOLE | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01599 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1600 | miph_retraits_row_01600 | FLANIZOL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01600 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1605 | miph_retraits_row_01605 | FLAGYL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01605 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1610 | miph_retraits_row_01610 | METROZOLE | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01610 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1611 | miph_retraits_row_01611 | MITAZOL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01611 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1612 | miph_retraits_row_01612 | MODAZOLE | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01612 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1613 | miph_retraits_row_01613 | PROTOZOL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01613 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1614 | miph_retraits_row_01614 | FLAGISOL | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01614 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1615 | miph_retraits_row_01615 | NIDAZOLE | METRONIDAZOLE | `DRUG_24_metronidazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01615 ; résolution (extract_nomenclature.py rules)=['DRUG_24_m | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1620 | miph_retraits_row_01620 | CLAMOXYL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01620 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1622 | miph_retraits_row_01622 | BIAMOX | AMOXICILLINE** (SOUS FORME SODIQUE) | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01622 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1623 | miph_retraits_row_01623 | CLAMOXYL | AMOXICILLINE** (SOUS FORME SODIQUE) | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01623 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1625 | miph_retraits_row_01625 | AMOXICILLINE FLAVELAB | AMOXICILLINE (SODIQUE) | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01625 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1627 | miph_retraits_row_01627 | AMOXICILLINE PANPHARMA | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01627 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1628 | miph_retraits_row_01628 | AMOXICILLINE - SOLVAY | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01628 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1629 | miph_retraits_row_01629 | LISAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01629 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1630 | miph_retraits_row_01630 | MOXILEN | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01630 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1637 | miph_retraits_row_01637 | PENAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01637 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1649 | miph_retraits_row_01649 | CLAMOXYL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01649 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1661 | miph_retraits_row_01661 | AMOXAL | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01661 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1662 | miph_retraits_row_01662 | OSPAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01662 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1663 | miph_retraits_row_01663 | GRAMIDIL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01663 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1665 | miph_retraits_row_01665 | HYMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01665 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1666 | miph_retraits_row_01666 | BRISTAMOX - HICONCIL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01666 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1667 | miph_retraits_row_01667 | PENACIN | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01667 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1668 | miph_retraits_row_01668 | AMOXYDAR | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01668 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1669 | miph_retraits_row_01669 | AGRAM | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01669 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1670 | miph_retraits_row_01670 | AMOXICILLINE-RATIOPHARM | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01670 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1671 | miph_retraits_row_01671 | ARDINE | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01671 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1672 | miph_retraits_row_01672 | AMOXAL | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01672 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1673 | miph_retraits_row_01673 | AMODEX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01673 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1674 | miph_retraits_row_01674 | ARDINE | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01674 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1675 | miph_retraits_row_01675 | OSPAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01675 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1679 | miph_retraits_row_01679 | GRAMIDIL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01679 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1680 | miph_retraits_row_01680 | ULTRAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01680 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1681 | miph_retraits_row_01681 | PENACIN | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01681 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1682 | miph_retraits_row_01682 | SAIFOXYL | AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01682 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1683 | miph_retraits_row_01683 | BRISTAMOX - HICONCIL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01683 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1684 | miph_retraits_row_01684 | AMOXYDAR FORTE | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01684 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1685 | miph_retraits_row_01685 | NEOMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01685 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1686 | miph_retraits_row_01686 | HYMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01686 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1687 | miph_retraits_row_01687 | LAMBERIN | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01687 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1688 | miph_retraits_row_01688 | AGRAM | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01688 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1689 | miph_retraits_row_01689 | PAN-AMOXICILLINE | AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01689 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1690 | miph_retraits_row_01690 | AMOXI-GOBENS | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01690 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1691 | miph_retraits_row_01691 | AMOXICILLINE-RATIOPHARM | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01691 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1693 | miph_retraits_row_01693 | AUGMENTIN | AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE SEL DE POTASSIUM EXPRIME EN ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01693 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1695 | miph_retraits_row_01695 | CLAVUCILLINE | AMOXICILLINE/ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01695 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1806 | miph_retraits_row_01806 | CLAVUCILLINE | AMOXICILLINE/ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01806 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1807 | miph_retraits_row_01807 | CURAM | AMOXICILLINE/ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01807 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1808 | miph_retraits_row_01808 | BIOTIC PLUS | AMOXICILLINE/ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01808 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1818 | miph_retraits_row_01818 | CLAVOR | AMOXICILLINE**(SOUS FORME TRIHYDRATEE) / ACIDE CLAVULANIQUE (SOUS FORME POTASSIQUE)**RAPPORT 8/1 | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01818 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1819 | miph_retraits_row_01819 | AUGMENTIN | AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01819 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1820 | miph_retraits_row_01820 | AMOCLAN | AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE/ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01820 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1821 | miph_retraits_row_01821 | AUGMENTIN | AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE | `DRUG_14_amoxicilline_acide_clavulanique` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01821 ; résolution (extract_nomenclature.py rules)=['DRUG_14_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1822 | miph_retraits_row_01822 | GRAMIDIL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01822 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1823 | miph_retraits_row_01823 | AMOXAL | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01823 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1824 | miph_retraits_row_01824 | AMOXYDAR | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01824 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1826 | miph_retraits_row_01826 | OSPAMOX | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01826 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1827 | miph_retraits_row_01827 | BIOPAMOX | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01827 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1829 | miph_retraits_row_01829 | OSPAMOX | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01829 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1830 | miph_retraits_row_01830 | AMOXAL | AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01830 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1835 | miph_retraits_row_01835 | AMMOXYL | AMOXICILLINE | `DRUG_13_amoxicilline` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01835 ; résolution (extract_nomenclature.py rules)=['DRUG_13_a | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1846 | miph_retraits_row_01846 | TAVANIC | LEVOFLOXACINE HEMIHYDRATE EXPRIME EN LEVOFLOXACINE | `DRUG_21_levofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01846 ; résolution (extract_nomenclature.py rules)=['DRUG_21_l | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1847 | miph_retraits_row_01847 | TAVANIC | LEVOFLOXACINE HEMIHYDRATE EXPRIME EN LEVOFLOXACINE | `DRUG_21_levofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01847 ; résolution (extract_nomenclature.py rules)=['DRUG_21_l | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1850 | miph_retraits_row_01850 | TAVANIC | LEVOFLOXACINE** (SOUS FORME HEMIHYDRATEE) | `DRUG_21_levofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01850 ; résolution (extract_nomenclature.py rules)=['DRUG_21_l | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1856 | miph_retraits_row_01856 | CIPROMAX | CIPROFLOXACINE | `DRUG_20_ciprofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01856 ; résolution (extract_nomenclature.py rules)=['DRUG_20_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1857 | miph_retraits_row_01857 | CIPROFLOXACINE IBERAL | CIPROFLOXACINE** (SOUS FORME DE CHLORHYDRATE) | `DRUG_20_ciprofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01857 ; résolution (extract_nomenclature.py rules)=['DRUG_20_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1859 | miph_retraits_row_01859 | CIPROVAL | CIPROFLOXACINE** (SOUS FORME DE CHLORHYDRATE) | `DRUG_20_ciprofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01859 ; résolution (extract_nomenclature.py rules)=['DRUG_20_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1862 | miph_retraits_row_01862 | CIPROMAX | CIPROFLOXACINE | `DRUG_20_ciprofloxacine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01862 ; résolution (extract_nomenclature.py rules)=['DRUG_20_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1876 | miph_retraits_row_01876 | BACTRIM | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01876 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1877 | miph_retraits_row_01877 | BACTEKOD | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01877 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1878 | miph_retraits_row_01878 | BALKATRINE | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01878 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1879 | miph_retraits_row_01879 | CIPLIN | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01879 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1880 | miph_retraits_row_01880 | CO -TRIMOXAZOLE | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01880 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1883 | miph_retraits_row_01883 | NORTRIME | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01883 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1884 | miph_retraits_row_01884 | PRIMOTREN | SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE) | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01884 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 1885 | miph_retraits_row_01885 | SULPRIM | SULFAMETHOXAZOLE / TRIMETHOPRIME | `DRUG_23_cotrimoxazole` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_01885 ; résolution (extract_nomenclature.py rules)=['DRUG_23_c | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2368 | miph_retraits_row_02368 | GENTALLINE | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02368 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2370 | miph_retraits_row_02370 | GENTAMICINE CHAUVIN O,3% | GENTAMICINE (SOUS FORME DE SULFATE) | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02370 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2371 | miph_retraits_row_02371 | GENTAM | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02371 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2372 | miph_retraits_row_02372 | GENTALEK | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02372 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2373 | miph_retraits_row_02373 | GENTALLINE | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02373 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2374 | miph_retraits_row_02374 | GENTAMICINE | GENTAMICINE | `DRUG_25_gentamicine` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02374 ; résolution (extract_nomenclature.py rules)=['DRUG_25_g | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2548 | miph_retraits_row_02548 | DICLOGESIC | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02548 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2553 | miph_retraits_row_02553 | XENID | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02553 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2554 | miph_retraits_row_02554 | INFLA-BAN | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02554 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2555 | miph_retraits_row_02555 | FLOGOFENAC | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02555 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2556 | miph_retraits_row_02556 | VOLTUM | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02556 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2557 | miph_retraits_row_02557 | DICLOMEC | DICLOFENAC | `DRUG_03_diclofenac` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02557 ; résolution (extract_nomenclature.py rules)=['DRUG_03_d | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2560 | miph_retraits_row_02560 | UNICAM | PIROXICAM | `DRUG_08_piroxicam` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02560 ; résolution (extract_nomenclature.py rules)=['DRUG_08_p | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |
| 2563 | miph_retraits_row_02563 | PROFENID | KETOPROFENE | `DRUG_04_ketoprofene` | non (0 triple repro pour ce rn/chunk_id) | non (vérifié échantillons / absence générale pour ces rn) | Pipeline `src/extract_nomenclature.py` lit les chunks MIPH (9595) mais produit des triples en parcourant `miph_records` (filtre source_name/chunk_id contient miph) et écrit un `CONTIENT` par DRUG résolu si non vu ; pour ces cas, `chunk_id` est `miph_retraits_row_#####` (série retraits) — la reproduc | repro: C:\Users\MATRIX~1\AppData\Local\Temp\p3_extract_105_70f7782f\triples_nomenclature_repro.jsonl ; chunks.jsonl cid=miph_retraits_row_02563 ; résolution (extract_nomenclature.py rules)=['DRUG_04_k | EXTRACTION_BUG (portée/pipeline incomplet pour source `miph_retraits_row_*`) — à corriger par propriétaire pipeline (proposition ci-dessous), pas par ajout manuel inventé. |

## Détail par ligne (extrait structuré)

### row_index 1473 — `miph_retraits_row_01473`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTALLINE** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentalline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1477 — `miph_retraits_row_01477`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTALEK** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentalek`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1481 — `miph_retraits_row_01481`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FERMENTMYCIN** / **GENTAMICINE**
- BRAND id slug: `BRAND_fermentmycin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1485 — `miph_retraits_row_01485`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTAMICINE** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentamicine`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1525 — `miph_retraits_row_01525`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CEFTRIAXONA HIKMA** / **CEFTRIAXONE SODIQUE EXPRIME EN CEFTRIAXONE**
- BRAND id slug: `BRAND_ceftriaxona_hikma`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_17_ceftriaxone']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1526 — `miph_retraits_row_01526`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ROCEPHIN** / **CEFTRIAXONE**
- BRAND id slug: `BRAND_rocephin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_17_ceftriaxone']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1527 — `miph_retraits_row_01527`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **NOVOSEF** / **CEFTRIAXONE**
- BRAND id slug: `BRAND_novosef`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_17_ceftriaxone']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1578 — `miph_retraits_row_01578`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ZITHROMAX** / **AZITHROMYCINE**
- BRAND id slug: `BRAND_zithromax`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_18_azithromycine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1579 — `miph_retraits_row_01579`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ZITHRON** / **AZITHROMYCINE** (SOUS FORME MONOHYDRATE HEMIETHANOLATE)**
- BRAND id slug: `BRAND_zithron`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_18_azithromycine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1580 — `miph_retraits_row_01580`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ZITHROMAX** / **AZITHROMYCINE**
- BRAND id slug: `BRAND_zithromax`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_18_azithromycine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1581 — `miph_retraits_row_01581`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ZETRON** / **AZITHROMYCINE**
- BRAND id slug: `BRAND_zetron`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_18_azithromycine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1592 — `miph_retraits_row_01592`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FLAGYL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_flagyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1594 — `miph_retraits_row_01594`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BIODAZOLE** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_biodazole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1599 — `miph_retraits_row_01599`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMRIZOLE** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_amrizole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1600 — `miph_retraits_row_01600`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FLANIZOL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_flanizol`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1605 — `miph_retraits_row_01605`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FLAGYL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_flagyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1610 — `miph_retraits_row_01610`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **METROZOLE** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_metrozole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1611 — `miph_retraits_row_01611`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **MITAZOL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_mitazol`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1612 — `miph_retraits_row_01612`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **MODAZOLE** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_modazole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1613 — `miph_retraits_row_01613`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PROTOZOL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_protozol`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1614 — `miph_retraits_row_01614`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FLAGISOL** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_flagisol`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1615 — `miph_retraits_row_01615`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **NIDAZOLE** / **METRONIDAZOLE**
- BRAND id slug: `BRAND_nidazole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_24_metronidazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1620 — `miph_retraits_row_01620`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAMOXYL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_clamoxyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1622 — `miph_retraits_row_01622`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BIAMOX** / **AMOXICILLINE** (SOUS FORME SODIQUE)**
- BRAND id slug: `BRAND_biamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1623 — `miph_retraits_row_01623`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAMOXYL** / **AMOXICILLINE** (SOUS FORME SODIQUE)**
- BRAND id slug: `BRAND_clamoxyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1625 — `miph_retraits_row_01625`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXICILLINE FLAVELAB** / **AMOXICILLINE (SODIQUE)**
- BRAND id slug: `BRAND_amoxicilline_flavelab`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1627 — `miph_retraits_row_01627`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXICILLINE PANPHARMA** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxicilline_panpharma`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1628 — `miph_retraits_row_01628`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXICILLINE - SOLVAY** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxicilline_solvay`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1629 — `miph_retraits_row_01629`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **LISAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_lisamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1630 — `miph_retraits_row_01630`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **MOXILEN** / **AMOXICILLINE**
- BRAND id slug: `BRAND_moxilen`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1637 — `miph_retraits_row_01637`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PENAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_penamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1649 — `miph_retraits_row_01649`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAMOXYL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_clamoxyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1661 — `miph_retraits_row_01661`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXAL** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_amoxal`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1662 — `miph_retraits_row_01662`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **OSPAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ospamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1663 — `miph_retraits_row_01663`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GRAMIDIL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_gramidil`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1665 — `miph_retraits_row_01665`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **HYMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_hymox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1666 — `miph_retraits_row_01666`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BRISTAMOX - HICONCIL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_bristamox_hiconcil`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1667 — `miph_retraits_row_01667`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PENACIN** / **AMOXICILLINE**
- BRAND id slug: `BRAND_penacin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1668 — `miph_retraits_row_01668`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXYDAR** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxydar`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1669 — `miph_retraits_row_01669`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AGRAM** / **AMOXICILLINE**
- BRAND id slug: `BRAND_agram`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1670 — `miph_retraits_row_01670`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXICILLINE-RATIOPHARM** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxicilline_ratiopharm`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1671 — `miph_retraits_row_01671`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ARDINE** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ardine`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1672 — `miph_retraits_row_01672`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXAL** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_amoxal`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1673 — `miph_retraits_row_01673`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMODEX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amodex`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1674 — `miph_retraits_row_01674`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ARDINE** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ardine`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1675 — `miph_retraits_row_01675`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **OSPAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ospamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1679 — `miph_retraits_row_01679`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GRAMIDIL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_gramidil`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1680 — `miph_retraits_row_01680`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **ULTRAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ultramox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1681 — `miph_retraits_row_01681`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PENACIN** / **AMOXICILLINE**
- BRAND id slug: `BRAND_penacin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1682 — `miph_retraits_row_01682`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **SAIFOXYL** / **AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_saifoxyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1683 — `miph_retraits_row_01683`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BRISTAMOX - HICONCIL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_bristamox_hiconcil`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1684 — `miph_retraits_row_01684`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXYDAR FORTE** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxydar_forte`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1685 — `miph_retraits_row_01685`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **NEOMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_neomox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1686 — `miph_retraits_row_01686`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **HYMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_hymox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1687 — `miph_retraits_row_01687`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **LAMBERIN** / **AMOXICILLINE**
- BRAND id slug: `BRAND_lamberin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1688 — `miph_retraits_row_01688`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AGRAM** / **AMOXICILLINE**
- BRAND id slug: `BRAND_agram`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1689 — `miph_retraits_row_01689`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PAN-AMOXICILLINE** / **AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_pan_amoxicilline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1690 — `miph_retraits_row_01690`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXI-GOBENS** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxi_gobens`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1691 — `miph_retraits_row_01691`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXICILLINE-RATIOPHARM** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxicilline_ratiopharm`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1693 — `miph_retraits_row_01693`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AUGMENTIN** / **AMOXICILLINE TRIHYDRATE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE SEL DE POTASSIUM EXPRIME EN ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_augmentin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1695 — `miph_retraits_row_01695`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAVUCILLINE** / **AMOXICILLINE/ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_clavucilline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1806 — `miph_retraits_row_01806`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAVUCILLINE** / **AMOXICILLINE/ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_clavucilline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1807 — `miph_retraits_row_01807`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CURAM** / **AMOXICILLINE/ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_curam`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1808 — `miph_retraits_row_01808`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BIOTIC PLUS** / **AMOXICILLINE/ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_biotic_plus`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1818 — `miph_retraits_row_01818`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CLAVOR** / **AMOXICILLINE**(SOUS FORME TRIHYDRATEE) / ACIDE CLAVULANIQUE (SOUS FORME POTASSIQUE)**RAPPORT 8/1**
- BRAND id slug: `BRAND_clavor`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1819 — `miph_retraits_row_01819`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AUGMENTIN** / **AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_augmentin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1820 — `miph_retraits_row_01820`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOCLAN** / **AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE/ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_amoclan`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1821 — `miph_retraits_row_01821`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AUGMENTIN** / **AMOXICILLINE SODIQUE EXPRIME EN AMOXICILLINE / ACIDE CLAVULANIQUE POTASSIQUE EXPRIME EN ACIDE CLAVULANIQUE**
- BRAND id slug: `BRAND_augmentin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_14_amoxicilline_acide_clavulanique']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1822 — `miph_retraits_row_01822`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GRAMIDIL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_gramidil`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1823 — `miph_retraits_row_01823`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXAL** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_amoxal`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1824 — `miph_retraits_row_01824`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXYDAR** / **AMOXICILLINE**
- BRAND id slug: `BRAND_amoxydar`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1826 — `miph_retraits_row_01826`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **OSPAMOX** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ospamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1827 — `miph_retraits_row_01827`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BIOPAMOX** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_biopamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1829 — `miph_retraits_row_01829`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **OSPAMOX** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_ospamox`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1830 — `miph_retraits_row_01830`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMOXAL** / **AMOXICILLINE TRIHYDRATEE EXPRIME EN AMOXICILLINE**
- BRAND id slug: `BRAND_amoxal`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1835 — `miph_retraits_row_01835`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **AMMOXYL** / **AMOXICILLINE**
- BRAND id slug: `BRAND_ammoxyl`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_13_amoxicilline']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1846 — `miph_retraits_row_01846`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **TAVANIC** / **LEVOFLOXACINE HEMIHYDRATE EXPRIME EN LEVOFLOXACINE**
- BRAND id slug: `BRAND_tavanic`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_21_levofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1847 — `miph_retraits_row_01847`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **TAVANIC** / **LEVOFLOXACINE HEMIHYDRATE EXPRIME EN LEVOFLOXACINE**
- BRAND id slug: `BRAND_tavanic`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_21_levofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1850 — `miph_retraits_row_01850`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **TAVANIC** / **LEVOFLOXACINE** (SOUS FORME HEMIHYDRATEE)**
- BRAND id slug: `BRAND_tavanic`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_21_levofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1856 — `miph_retraits_row_01856`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CIPROMAX** / **CIPROFLOXACINE**
- BRAND id slug: `BRAND_cipromax`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_20_ciprofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1857 — `miph_retraits_row_01857`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CIPROFLOXACINE IBERAL** / **CIPROFLOXACINE** (SOUS FORME DE CHLORHYDRATE)**
- BRAND id slug: `BRAND_ciprofloxacine_iberal`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_20_ciprofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1859 — `miph_retraits_row_01859`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CIPROVAL** / **CIPROFLOXACINE** (SOUS FORME DE CHLORHYDRATE)**
- BRAND id slug: `BRAND_ciproval`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_20_ciprofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1862 — `miph_retraits_row_01862`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CIPROMAX** / **CIPROFLOXACINE**
- BRAND id slug: `BRAND_cipromax`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_20_ciprofloxacine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1876 — `miph_retraits_row_01876`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BACTRIM** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_bactrim`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1877 — `miph_retraits_row_01877`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BACTEKOD** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_bactekod`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1878 — `miph_retraits_row_01878`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **BALKATRINE** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_balkatrine`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1879 — `miph_retraits_row_01879`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CIPLIN** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_ciplin`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1880 — `miph_retraits_row_01880`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **CO -TRIMOXAZOLE** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_co_trimoxazole`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1883 — `miph_retraits_row_01883`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **NORTRIME** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_nortrime`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1884 — `miph_retraits_row_01884`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PRIMOTREN** / **SULFAMETHOXAZOLE / TRIMETOPRIME (OU COTRIMOXAZOLE)**
- BRAND id slug: `BRAND_primotren`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 1885 — `miph_retraits_row_01885`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **SULPRIM** / **SULFAMETHOXAZOLE / TRIMETHOPRIME**
- BRAND id slug: `BRAND_sulprim`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_23_cotrimoxazole']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2368 — `miph_retraits_row_02368`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTALLINE** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentalline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2370 — `miph_retraits_row_02370`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTAMICINE CHAUVIN O,3%** / **GENTAMICINE (SOUS FORME DE SULFATE)**
- BRAND id slug: `BRAND_gentamicine_chauvin_o_3`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2371 — `miph_retraits_row_02371`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTAM** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentam`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2372 — `miph_retraits_row_02372`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTALEK** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentalek`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2373 — `miph_retraits_row_02373`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTALLINE** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentalline`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2374 — `miph_retraits_row_02374`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **GENTAMICINE** / **GENTAMICINE**
- BRAND id slug: `BRAND_gentamicine`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_25_gentamicine']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2548 — `miph_retraits_row_02548`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **DICLOGESIC** / **DICLOFENAC**
- BRAND id slug: `BRAND_diclogesic`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2553 — `miph_retraits_row_02553`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **XENID** / **DICLOFENAC**
- BRAND id slug: `BRAND_xenid`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2554 — `miph_retraits_row_02554`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **INFLA-BAN** / **DICLOFENAC**
- BRAND id slug: `BRAND_infla_ban`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2555 — `miph_retraits_row_02555`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **FLOGOFENAC** / **DICLOFENAC**
- BRAND id slug: `BRAND_flogofenac`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2556 — `miph_retraits_row_02556`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **VOLTUM** / **DICLOFENAC**
- BRAND id slug: `BRAND_voltum`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2557 — `miph_retraits_row_02557`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **DICLOMEC** / **DICLOFENAC**
- BRAND id slug: `BRAND_diclomec`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_03_diclofenac']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2560 — `miph_retraits_row_02560`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **UNICAM** / **PIROXICAM**
- BRAND id slug: `BRAND_unicam`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_08_piroxicam']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).

### row_index 2563 — `miph_retraits_row_02563`
- Q2 (raw): reg_norm=None, dci_norm=None, brand_norm=None
- Chunks brand/DCI: **PROFENID** / **KETOPROFENE**
- BRAND id slug: `BRAND_profenid`
- resolved_drug_ids (logique `resolve_all_canonical_drug_ids`): `['DRUG_04_ketoprofene']`
- Triples CONTIENT générés par repro pour ce rn: **0** (attendu ≥1 si le pipeline produisait normalement un CONTIENT pour une marque résolue).
- **Verdict** : `EXTRACTION_BUG` (couverture pipeline) — recommandation : étendre `src/extract_nomenclature.py` pour traiter aussi les entrées `miph_retraits_row_*` (ou fusionner la logique de provenance) **après accord propriétaire**, avec sauvegarde hors dépôt et revalidation complète (pas appliqué ici).
