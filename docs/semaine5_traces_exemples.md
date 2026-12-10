# Semaine 5 — Exemples de Traces d'Exécution & Audit de Complétude

**Date :** 2026-12-08  
**Branche :** `p3-foreign`  
**Module de trace :** [src/trace_exporter.py](file:///D:/RCR_project/src/trace_exporter.py)  
**Mode d'exécution :** Exemples 1 à 5 exécutés réellement sur `src/reasoning_pipeline.py` (`use_llm=False`, graphe réel Pharmeazor, récupération hybride réelle `hybrid_search_v2`) ; Exemple 6 étiqueté **`[SYNTHETIC]`** (injection de panne simulée sur `hybrid_search` pour illustrer l'enregistrement honnête d'une erreur et d'un fallback).

---

## Synthèse de l'audit de complétude sur les 6 exemples (`audit_traces`)

- **Traces vérifiées :** `6` (`5` exécutions réelles + `1` injection de panne `[SYNTHETIC]`)
- **PASS :** `5` (Exemples 1, 2, 3 en `complete_trace` ; Exemples 4, 5 en `valid_empty_result`)
- **FAIL :** `1` (Exemple 6 en `failed_execution_stage`, avec `honest_failure_recorded=True` — la panne d'étape est honnêtement signalée sans être maquillée en succès)
- **Score global :** **`5/6` (`83.33 %`)**

---

## Exemple 1 — Doublon de principe actif (`[REAL EXECUTION]`)

- **Requête :** `"Peut-on prendre Doliprane et Paralgan en même temps ?"` (`use_llm=False`, `k=3`)
- **Entités résolues (`entities_resolved`) :**
  - `DRUG_01_paracetamol` (`dci_fr: paracétamol`, surface: `doliprane`, `match_type: brand`, `status: exact`)
  - `DRUG_01_paracetamol` (`dci_fr: paracétamol`, surface: `paralgan`, `match_type: brand`, `status: exact`)
- **Documents récupérés (`documents_retrieved`) :**
  1. `paracetamol_anpp_1_1_denomination_commerciale_dosage_et_forme_pharmaceutique_001` | source: `ANPP` | version_date: `None` *(non renseigné dans le chunk)* | score: `0.0406`
  2. `miph_non_renouveles_row_00077` | source: `MIPH nomenclature` | version_date: `2026-08-31` | score: `0.0361`
  3. `miph_nomenclature_aout_2026_row_00237` | source: `MIPH nomenclature` | version_date: `2026-08-31` | score: `0.0347`
- **Chemins de graphe (`graph_paths`) :**
  - `[regle_doublon_dci]` `BRAND_doliprane -> CONTIENT -> DRUG_01_paracetamol -> CONTIENT_INV -> BRAND_paralgan` (relations canoniques : `CONTIENT`)
- **Règles déclenchées (`rules_triggered`) :**
  - `regle_doublon_dci` (`niveau_ansm: None`)
- **Outils utilisés (`tools_used`) :**
  - `graph_engine` (`success`), `drug_resolver` (`success`), `hybrid_search_v2` (`success`), `symbolic_rules_adapter` (`success`), `deterministic_synthesizer` (`success`)
- **Conflits (`conflicts`) :** Aucun (`[]`)
- **Étapes d'exécution (`steps`) :** `1. graph_load (success)` -> `2. entity_resolution (success)` -> `3. retrieval (success)` -> `4. graph_reasoning (success)` -> `5. answer_synthesis (success)`
- **Erreurs / Fallbacks :** Aucun
- **Réponse finale ancrée :**
  > `- (regle_doublon_dci) Doublon de principe actif détecté : 'doliprane' et 'paralgan' contiennent tous deux la même DCI (paracétamol / DRUG_01_paracetamol). Risque de surdosage cumulatif. [MIPH nomenclature | miph_nomenclature_aout_2026_row_00237], ...` + notice de sécurité.
- **Audit de complétude :** **`PASS`** (`classification: complete_trace`)

---

## Exemple 2 — Contre-indication de classe / grossesse (`[REAL EXECUTION]`)

- **Requête :** `"Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?"` (`use_llm=False`, `k=3`)
- **Entités résolues (`entities_resolved`) :**
  - `DRUG_02_ibuprofene` (`dci_fr: ibuprofène`, surface: `ibuprofene`, `match_type: dci_fr`, `status: exact`)
- **Documents récupérés (`documents_retrieved`) :**
  1. `ibuprofene_anpp_4_3_contre_indications_001` | source: `ANPP` | version_date: `None` | score: `0.0410`
  2. `ibuprofene_anpp_4_6_fertilite_grossesse_et_allaitement_001_p03` | source: `ANPP` | version_date: `None` | score: `0.0397`
  3. `ibuprofene_anpp_4_1_indications_therapeutiques_001` | source: `ANPP` | version_date: `None` | score: `0.0386`
- **Chemins de graphe (`graph_paths`) :**
  - `[regle_classe_grossesse]` `DRUG_02_ibuprofene -> MEMBRE_DE -> CLS_anti_inflammatoires_non_steroidiens -> CONTRE_INDIQUE_DANS -> CI_grossesse` (relations canoniques : `MEMBRE_DE`, `CONTRE_INDIQUE_DANS`)
- **Règles déclenchées (`rules_triggered`) :**
  - `regle_classe_grossesse` (`niveau_ansm: None`)
- **Outils utilisés (`tools_used`) :**
  - `graph_engine` (`success`), `drug_resolver` (`success`), `hybrid_search_v2` (`success`), `symbolic_rules_adapter` (`success`), `deterministic_synthesizer` (`success`)
- **Conflits (`conflicts`) :** Aucun (`[]`)
- **Étapes d'exécution (`steps`) :** `1. graph_load (success)` -> `2. entity_resolution (success)` -> `3. retrieval (success)` -> `4. graph_reasoning (success)` -> `5. answer_synthesis (success)`
- **Erreurs / Fallbacks :** Aucun
- **Réponse finale ancrée :**
  > `- (regle_classe_grossesse) Contre-indication de classe (AINS) pendant la grossesse : les AINS sont contre-indiqués à partir du 6e mois de grossesse (au-delà de 24 semaines d'aménorrhée). [ANSM | ansm_classe_anti_inflammatoires_non_steroidiens_0001], [ANPP | ibuprofene_anpp_4_3_contre_indications_001]` + notice de sécurité.
- **Audit de complétude :** **`PASS`** (`classification: complete_trace`)

---

## Exemple 3 — Substitution par équivalents enregistrés (`[REAL EXECUTION]`)

- **Requête :** `"Quels équivalents enregistrés pour Amlor ?"` (`use_llm=False`, `k=3`)
- **Entités résolues (`entities_resolved`) :**
  - `DRUG_27_amlodipine` (`dci_fr: amlodipine`, surface: `amlor`, `match_type: brand`, `status: exact`)
- **Documents récupérés (`documents_retrieved`) :**
  1. `miph_nomenclature_aout_2026_row_01040` | source: `MIPH nomenclature` | version_date: `2026-08-31` | score: `0.0371`
  2. `amlodipine_anpp_2_2_formule_centesimale_001` | source: `ANPP` | version_date: `None` | score: `0.0348`
  3. `miph_nomenclature_aout_2026_row_01054` | source: `MIPH nomenclature` | version_date: `2026-08-31` | score: `0.0242`
- **Chemins de graphe (`graph_paths`) :**
  - `[regle_substitution_equivalent]` `BRAND_amlor -> EQUIVALENT_DE -> BRAND_dimlor` (relations canoniques : `EQUIVALENT_DE`)
- **Règles déclenchées (`rules_triggered`) :**
  - `regle_substitution_equivalent`
- **Outils utilisés (`tools_used`) :**
  - `graph_engine` (`success`), `drug_resolver` (`success`), `hybrid_search_v2` (`success`), `symbolic_rules_adapter` (`success`), `deterministic_synthesizer` (`success`)
- **Conflits (`conflicts`) :** Aucun (`[]`)
- **Étapes d'exécution (`steps`) :** `1. graph_load (success)` -> `2. entity_resolution (success)` -> `3. retrieval (success)` -> `4. graph_reasoning (success)` -> `5. answer_synthesis (success)`
- **Erreurs / Fallbacks :** Aucun
- **Réponse finale ancrée :**
  > `- (regle_substitution_equivalent) Équivalents enregistrés pour amlor (DRUG_27_amlodipine) : dimlor, dipicard, humlor, lotense, lowvasc, mibral. [MIPH nomenclature | miph_nomenclature_aout_2026_row_01041], ...` + notice de sécurité.
- **Audit de complétude :** **`PASS`** (`classification: complete_trace`)

---

## Exemple 4 — Interaction ANSM bloquée en Phase A avec chemins de graphe vides légitimes (`[REAL EXECUTION]`)

- **Requête :** `"Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?"` (`use_llm=False`, `k=3`)
- **Entités résolues (`entities_resolved`) :**
  - `DRUG_03_diclofenac` (`surface: voltarene`, `match_type: brand`, `status: exact`)
  - `DRUG_32_losartan` (`surface: cozaar`, `match_type: brand`, `status: exact`)
- **Documents récupérés (`documents_retrieved`) :** `[]` *(les 3 extraits bruts ANSM récupérés ont tous été filtrés par Phase A)*
- **Chemins de graphe (`graph_paths`) :** `[]` *(aucune arête `INTERAGIT_AVEC` n'est activée avant validation clinique)*
- **Règles déclenchées (`rules_triggered`) :** `[]`
- **Outils utilisés (`tools_used`) :**
  - `graph_engine` (`success`), `drug_resolver` (`success`), `hybrid_search_v2` (`success`), `ansm_review_policy` (`success`), `symbolic_rules_adapter` (`success`)
- **Conflits (`conflicts`) :**
  - `unreviewed_ansm_rag_blocked` (**`blocked_phaseA`**) : `3` extrait(s) ANSM bloqué(s) (`ansm_thesaurus_p028_p01`, `ansm_thesaurus_p022_p02`, `ansm_thesaurus_p002`).
- **Étapes d'exécution (`steps`) :** `1. graph_load (success)` -> `2. entity_resolution (success)` -> `3. retrieval (success)` -> `4. graph_reasoning (success)` -> `5. abstention_check (success)`
- **Erreurs / Fallbacks :** Aucun
- **Réponse finale ancrée (`status: no_conclusion`) :**
  > `Aucune relation d'interaction n'a été trouvée dans le graphe de connaissances ni dans les extraits récupérés pour répondre avec certitude à cette question. L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.`
- **Audit de complétude :** **`PASS`** (`classification: valid_empty_result` — abstention Phase A légitime avec filtrage explicite dans `conflicts`)

---

## Exemple 5 — Molécule hors catalogue (`[REAL EXECUTION]`, chemins vides légitimes)

- **Requête :** `"Quelle est la posologie de la warfarine ?"` (`use_llm=False`, `k=3`)
- **Entités résolues (`entities_resolved`) :** `[]` *(warfarine absente des 40 DCI du catalogue)*
- **Documents récupérés (`documents_retrieved`) :** `[]` *(garde-fou précoce avant récupération)*
- **Chemins de graphe (`graph_paths`) :** `[]`
- **Règles déclenchées (`rules_triggered`) :** `[]`
- **Outils utilisés (`tools_used`) :** `graph_engine` (`success`), `drug_resolver` (`success`)
- **Conflits (`conflicts`) :** `[]`
- **Étapes d'exécution (`steps`) :** `1. graph_load (success)` -> `2. entity_resolution (success)` -> `3. scope_guardrail (success)`
- **Erreurs / Fallbacks :** Aucun
- **Réponse finale ancrée (`status: out_of_scope`) :**
  > `Aucun médicament du catalogue des 40 substances Pharmeazor n'a été reconnu dans cette question. Impossible de conclure sans source du périmètre. L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.`
- **Audit de complétude :** **`PASS`** (`classification: valid_empty_result`)

---

## Exemple 6 — Panne de récupération (`TimeoutError`) et repli symbolique sur graphe (`[SYNTHETIC]`)

> [!NOTE]
> **`[SYNTHETIC]` :** Requête réelle exécutée sur `reasoning_pipeline.reason_and_answer` avec simulation d'une panne `hybrid_search` levant `TimeoutError("Chroma/BM25 timeout simulé")`.

- **Requête :** `"Peut-on prendre Doliprane et Paralgan en même temps ?"` (`use_llm=False`, `fallback_on_error=True`)
- **Entités résolues (`entities_resolved`) :** `DRUG_01_paracetamol` (`doliprane`, `paralgan`)
- **Documents récupérés (`documents_retrieved`) :** `[]` *(aucun extrait inventé lors de la panne)*
- **Chemins de graphe (`graph_paths`) :**
  - `[regle_doublon_dci]` `BRAND_doliprane -> CONTIENT -> DRUG_01_paracetamol -> CONTIENT_INV -> BRAND_paralgan`
- **Règles déclenchées (`rules_triggered`) :** `regle_doublon_dci`
- **Outils utilisés (`tools_used`) :**
  - `graph_engine` (`success`), `drug_resolver` (`success`), **`hybrid_search_v2` (`failed`)**, `symbolic_rules_adapter` (`success`), `deterministic_synthesizer` (`success`)
- **Conflits (`conflicts`) :** `[]`
- **Étapes d'exécution (`steps`) :**
  1. `graph_load` — **`success`**
  2. `entity_resolution` — **`success`**
  3. `retrieval` — **`failed`** *(raison : `TimeoutError: Chroma/BM25 timeout simulé`)*
  4. `graph_reasoning` — **`success`**
  5. `answer_synthesis` — **`success`**
- **Erreurs (`errors`) :** `{"stage": "retrieval", "error_type": "TimeoutError", "message": "Chroma/BM25 timeout simulé"}`
- **Fallbacks (`fallbacks`) :** `{"stage": "retrieval", "reason": "Chroma/BM25 timeout simulé", "fallback_mode": "symbolic_graph_only", "recovered": true}`
- **Réponse finale ancrée (`status: answered`) :**
  > `- (regle_doublon_dci) Doublon de principe actif détecté : 'doliprane' et 'paralgan' contiennent tous deux la même DCI (paracétamol / DRUG_01_paracetamol). Risque de surdosage cumulatif. [MIPH nomenclature | miph_nomenclature_aout_2026_row_00237], ...` + notice de sécurité.
- **Audit de complétude :** **`FAIL`** (`classification: failed_execution_stage`, `honest_failure_recorded: true`, `fallback_activated: true` — l'audit signale explicitement la panne de l'étape `retrieval` sans jamais la comptabiliser comme un succès complet).
