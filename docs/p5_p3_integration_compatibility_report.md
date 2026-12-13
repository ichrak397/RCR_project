# Rapport d'Intégration et de Compatibilité P3 / P5 — Branche isolée `test-merge-p3`

- **Date de génération :** 2026-12-13 (mise à jour finale de l'intégration `p3-foreign @ 35c13cb` + `origin/main @ 59a6ee8`)
- **Worktree isolé :** `D:\RCR_project_test_merge_p3` (branche `test-merge-p3`, `HEAD` pré-fusion `35c13cbf8b2eddb097bac068190f993e53843681`)
- **Références fusionnées :** `p3-foreign @ 93f8212` (via les commits d'intégration `4eb65ad` puis `35c13cb`) + `origin/main @ 59a6ee8abcf3d584d545a214287028e952a8851a` (fusion locale `--no-ff` unique, non poussée)
- **Politique clinique ANSM appliquée :** **Option A — Fail-closed** (validée collectivement par l'équipe, non négociable)

---

## 1. Résumé exécutif

L'intégration de la branche P3 (`p3-foreign @ 93f8212`, déjà intégrée localement jusqu'à `35c13cb`) et de la branche distante P5/P1/P4 (`origin/main @ 59a6ee8`) a été exécutée dans un worktree Git séparé (`D:\RCR_project_test_merge_p3` sur la branche `test-merge-p3`), sans modifier `D:\RCR_project` (`p3-foreign`), `main`, ni `D:\RCR_project_main`, et sans aucun push.

- **Résolution de fusion :** **5 conflits explicites** (`.gitignore`, `README.md`, `src/rag_pipeline.py`, `src/reasoning_pipeline.py`, `src/week5_adapters.py`) résolus manuellement en conservant les garde-fous Option A et en intégrant les apports `origin/main` (classes thérapeutiques, `app.py`, `drug_resolver.py`, nouvelle suite de tests).
- **Validation des triplets et du graphe :**
  - `validate_triples.py` : **181 / 181** triplets valides, **0 erreur** (`MEMBRE_DE`: 119, `INTERAGIT_AVEC`: 62, exit `0`).
  - Empreintes protégées inchangées : `src/ansm_review_policy.py` = `95192d0635b011463e2cae55741fef009007afaf`, `data/graph/triples_ansm_interactions.jsonl` = `c69906f28bedcdd9bfa11e1b754ee4c1870bb28a` (**62** lignes).
- **Suite unittest complète (`python -B -m unittest discover -s tests`) :** **165 tests exécutés — 165 PASS, 0 FAIL, 0 ERROR** (exit `0`, `~54 s`), contre `89/89` sur `main` et `148/148` avant cette seconde fusion.
- **Suite pytest complète (`python -B -m pytest -q`) :** **185 passed, 10 subtests passed** (exit `0`, `~56 s`).
- **Évaluation Semaine 5 (`evaluate_week5.py`, mode déterministe hors-ligne `use_llm=False`, sans cache) :**
  - **KPI 1 (Citations ancrées)** : **89 / 89 (100.0 %)**.
  - **KPI 2 (Conflits & versions)** : **2 / 3 (66.7 %)** (`W5_03` et `W5_05` PASS ; `W5_04` bloqué par Option A — voir §8/§9).
  - **KPI 3 (Traces 6 champs + audit P3)** : **12 / 12 (100.0 %)**.
  - **KPI 4 (Outils P4 réels)** : **3 / 3 (100.0 %)** (`W5_06` `max_daily_dose_checker`, `W5_07` `cockcroft_gault_calculator`, `W5_08` `openfda_drug_label`).
- **Stress-test 15 questions (`docs/semaine5_tests_generalisation_et_stress.md`) :** **9 `answered`, 4 `no_conclusion`, 2 `out_of_scope`** ; les **3** divergences de statut vs `main` (`Q01`, `Q02`, `Q04`) sont exactement les interactions ANSM bloquées par Option A, avec **0** fuite et détection médicamenteuse conservée (détail §12).
- **Exécutions LLM en direct & Interface Web :** `evaluate_week5.py` (avec LLM), `evaluate_reasoning_ablation.py` (Systèmes A/B/C Groq) et `rag_pipeline.answer_question()` sur requêtes non refusées sont **`NOT VERIFIED`** (`GROQ_API_KEY` absente et `.env` inexistant) ; `app.py` / Streamlit est **`NOT VERIFIED`** (`streamlit` non installé et installation globale interdite ; `data/chroma_db/` absent).
- **Audit clinique ANSM (62 / 62) :** **62 / 62** triplets ANSM `INTERAGIT_AVEC` demeurent `legacy_unreviewed` et **bloqués** à deux niveaux (`load_reasoning_graph` et `graph_engine` multi-hop), avec **0 fuite** dans le graphe actif, le RAG filtré (**581 / 581** chunks retirés), les citations, les découvertes symboliques ou les traces actives.

**Recommandation finale (PR vers `main`) :** **`GO (sous réserve des 2 contrôles environnementaux LLM + Streamlit)` / `NO-GO pour merge sans exécution finale sur poste doté de GROQ_API_KEY et streamlit`**. Sur le plan logiciel, tests et sécurité clinique Option A, **tous les feux sont au vert (`165 / 165` unittest PASS, `185` pytest PASS, `181 / 181` triplets PASS, `KPI 3 = 12 / 12`, `KPI 4 = 3 / 3`, `0` fuite ANSM)**. Les seuls éléments encore `NOT VERIFIED` sont liés à l'absence de `GROQ_API_KEY` et du paquet `streamlit` dans l'environnement local. La fusion reste **locale** : aucun push, aucune PR, aucun merge vers `main`.

---

## 2. État initial Git (audit lecture seule avant création du worktree)

Inspection initiale réalisée sur `D:\RCR_project` sans aucune mutation :

- **Branche active (`D:\RCR_project_test_merge_p3`) :** `test-merge-p3`
- **`HEAD` pré-fusion (`test-merge-p3`) :** `35c13cbf8b2eddb097bac068190f993e53843681` (*Finalize Option A test alignment and integration validation report*)
- **`origin/p3-foreign` :** `93f8212e5f21f5c0c7e4c2eaaf1c1f0b699f694a` (base P3 d'origine)
- **`main` local (`D:/RCR_project_main`, non modifié) :** `52f458eb6fbe961402d6c3f9ebfb2414817a5f76` (en retard, **non utilisé**)
- **`origin/main` fusionné :** `59a6ee8abcf3d584d545a214287028e952a8851a`
- **Ancêtre commun (`git merge-base HEAD origin/main`) :** `6d87ae22243f61c4a947cdb5d64181c939378506` (l'ancienne tête de `origin/main` déjà intégrée)
- **Divergence (`HEAD...origin/main`) :** `23` commits uniquement sur `HEAD`, `23` commits uniquement sur `origin/main`
- **État du worktree principal `D:\RCR_project` :** aucun fichier suivi modifié par cette session ; dépôt d'origine strictement inchangé.

---

## 3. Création de branche isolée et détails de fusion

### 3.0 Seconde fusion incrémentale (2026-12-13) — `origin/main @ 59a6ee8`

La branche `test-merge-p3` avait déjà intégré `origin/main @ 6d87ae2` (première fusion, cf. §3.1). Une **seconde fusion incrémentale** a intégré le delta `6d87ae2..59a6ee8` (nouvelles fonctionnalités P5 : `app.py`, `drug_resolver.py`, classes thérapeutiques, `DEMO_CARDS`, nouvelles suites de tests) sur le même worktree isolé :

1. Fusion contrôlée sans commit automatique :
   - `git -C D:\RCR_project_test_merge_p3 merge --no-ff --no-commit origin/main` (`origin/main = 59a6ee8abcf3d584d545a214287028e952a8851a`)
   - Code de sortie : `1` (**5** fichiers en conflit explicite : `.gitignore`, `README.md`, `src/rag_pipeline.py`, `src/reasoning_pipeline.py`, `src/week5_adapters.py`).
2. Vérification post-résolution :
   - `git diff --name-only --diff-filter=U` : **vide** (0 conflit restant).
   - `git grep` de marqueurs de conflit : **aucun** résultat.
   - `git diff --check` : **exit 0**.
   - `MERGE_HEAD = 59a6ee8abcf3d584d545a214287028e952a8851a` conservé jusqu'au commit de fin de fusion.

### 3.1 Première fusion (historique, 2026-12-12) — `origin/main @ 6d87ae2`

Pour préserver l'intégrité de `D:\RCR_project` et éviter la collision sur le fichier non suivi `data/test_chroma/chroma.sqlite3` (188 416 octets), un worktree séparé a été créé hors du dépôt :

1. Création du worktree et de la branche isolée `test-merge-p3` depuis `p3-foreign @ 93f8212` :
   - `git -C D:\RCR_project worktree add -b test-merge-p3 D:\RCR_project_test_merge_p3 93f8212e5f21f5c0c7e4c2eaaf1c1f0b699f694a`
2. Fusion contrôlée de `origin/main` **dans** `test-merge-p3` sans commit automatique :
   - `git -C D:\RCR_project_test_merge_p3 merge --no-commit --no-ff 6d87ae22243f61c4a947cdb5d64181c939378506`
   - Code de sortie initial : `1` (7 fichiers en conflit explicite).
3. Vérification post-résolution :
   - `git -C D:\RCR_project_test_merge_p3 diff --name-only --diff-filter=U` : **vide** (0 conflit restant).
   - `git -C D:\RCR_project_test_merge_p3 diff --check` : **exit 0** (aucune erreur d'espacement ni marqueur de conflit).
   - Aucun `git commit`, `git push`, `git reset --hard` ni `git clean` n'a été exécuté ; les modifications restent indexées localement dans `test-merge-p3` avec `MERGE_HEAD = 6d87ae22243f61c4a947cdb5d64181c939378506`.

---

## 4. Empreintes et commits clés

| Référence | Hash SHA-1 complet | Rôle dans l'audit |
|---|---|---|
| `test-merge-p3` (`HEAD` pré-seconde-fusion) | `35c13cbf8b2eddb097bac068190f993e53843681` | Branche intégrée après première fusion + alignement Option A |
| `p3-foreign` (base P3 d'origine) | `93f8212e5f21f5c0c7e4c2eaaf1c1f0b699f694a` | Base P3 Option A fail-closed & compatibilité S5 |
| `origin/main` (`MERGE_HEAD` seconde fusion) | `59a6ee8abcf3d584d545a214287028e952a8851a` | État distant P1/P4/P5 le plus récent (`app.py`, `drug_resolver.py`, classes) |
| `origin/main` (première fusion) | `6d87ae22243f61c4a947cdb5d64181c939378506` | Ancienne tête distante déjà intégrée à `35c13cb` |
| `merge-base` (`HEAD` / `origin/main`) | `6d87ae22243f61c4a947cdb5d64181c939378506` | Ancêtre commun (delta seconde fusion uniquement) |
| `checkpoint/pre-merge-35c13cb` | `35c13cbf8b2eddb097bac068190f993e53843681` | Branche de sauvegarde créée avant la seconde fusion |
| `main` local (ignoré) | `52f458eb6fbe961402d6c3f9ebfb2414817a5f76` | Obsolète (non utilisé ; `origin/main` sert de référence) |

---

## 5. Fichiers modifiés, ajoutés et supprimés par l'intégration

### 5.0 Seconde fusion (delta `6d87ae2..59a6ee8`) — 13 fichiers indexés

`git diff --cached --name-status` recense **13 fichiers** (`+3 101` / `-406` lignes) :

- **Ajoutés (`A`, 6) :** `.env.example`, `.streamlit/config.toml`, `docs/journal.md`, `docs/semaine5_evaluation_complete.md`, `docs/semaine5_tests_generalisation_et_stress.md`, `tests/test_cahier_des_charges_checklist.py`, `tests/test_conversational_and_classes.py`.
- **Modifiés (`M`, 7) :** `.gitignore`, `README.md`, `app.py`, `src/drug_resolver.py`, `src/rag_pipeline.py`, `src/reasoning_pipeline.py`.
- **Fichiers protégés inchangés :** `src/ansm_review_policy.py` (`95192d0…`) et `data/graph/triples_ansm_interactions.jsonl` (`c69906f…`, **62** lignes) — aucune donnée clinique modifiée.

### 5.1 Première fusion (historique) — 52 fichiers indexés

`git -C D:\RCR_project_test_merge_p3 diff --cached --stat` recense **52 fichiers indexés** (`+113 564` / `-9 338` lignes) résultant de la fusion `origin/main` -> `test-merge-p3`, plus un fichier non suivi généré lors de la suite de tests (`data/openfda_cache.json`, ignoré par `.gitignore`) :

- **Modifiés (`M`, 14 fichiers après Phase 1) :** `README.md`, `data/chunks.jsonl`, `src/evaluate_heldout.py`, `src/evaluate_multilingual.py`, `src/evaluate_name_resolution.py`, `src/graph_engine.py`, `src/ids.py`, `src/reasoning_pipeline.py`, `src/tools_clinical.py` *(correctif `W5_07`/`W5_08` Phase 1)*, `src/verify_nomenclature_p5.py`, `src/week5_adapters.py` *(correctif `test_5` + helper `_normalize_p4_item` Phase 1)*, `tests/sample_data.py`, `tests/test_week5_integration.py` (NB : `src/rag_pipeline.py`, `.gitignore` et `tests/test_trace_integration.py` restent alignés sur `93f8212`, delta nul contre `93f8212`).
- **Ajoutés (`A`, 26 fichiers) :** `app.py`, `requirements-dev.txt`, `data/eval_reasoning_hard.json`, `data/eval_week5.json`, `data/graph/triples_llm_antihypertenseurs_b.jsonl`, `data/graph/triples_week3_merged.jsonl`, `data/graph/out/{edges.csv,graph.graphml,graph.json,nodes.csv,stats.json,triples.jsonl}`, `docs/{nomenclature_P1_review.csv,rapport_nomenclature_P1.md,semaine2_evaluation_couverture.md,semaine3_extraction_resolution.md,semaine4_raisonnement_ablation.md,semaine5_eval_outils_p4.md,semaine5_evaluation_complete.md,verif_nomenclature_miph.md}`, `src/{demo_queries.py,evaluate_reasoning_ablation.py,evaluate_week5.py}`.
- **Renommé / vidé par fusion (`R`, 1 fichier) :** `src/evaluate_p4.py -> data/graph/out/rejected_triples.jsonl` (0 ligne, hérité du nettoyage `origin/main`).
- **Supprimés par fusion depuis `origin/main` (`D`, 14 fichiers obsolètes P5/audit) :** `pharmeazor_code_audit.txt`, `src/bm25.py`, `src/bm25_v2.py`, `src/bm25_v3.py`, `src/check_ema.py`, `src/check_paracetamol.py`, `src/diag_ansm.py`, `src/hybrid_search.py`, `docs/{anti_hallucination_proof_p4.md,baseline_errors.md,evaluation_heldout_semaine2.md,evaluation_multilingual_report.md,evaluation_name_resolution.md,evaluation_p4.txt,evaluation_reasoning_semaine4.md,evaluation_summary.md,retrieval_validation.md}`.
- **Note sur les datasets :** `data/chunks.jsonl` dans `test-merge-p3` provient de `origin/main` (**13 695** chunks, vs **13 600** historiques sur `p3-foreign`) et inclut les 8 chunks `Ampicillin` dans `Retraits` sans mapping Amoxicilline ; `data/records/ansm_entries.jsonl` conserve **460** entrées et `data/graph/triples_ansm_interactions.jsonl` conserve **62** triplets.

---

## 6. Conflits de fusion et résolutions

### 6.0 Seconde fusion (`origin/main @ 59a6ee8`) — 5 conflits explicites résolus

| Fichier | Nature du conflit | Stratégie retenue | Justification technique vérifiée |
|---|---|---|---|
| `.gitignore` | Ajouts d'entrées des deux côtés | Union des deux jeux d'entrées | Conserve les exclusions P3 (`data/openfda_cache.json`, caches) et celles de `origin/main` |
| `README.md` | Documentation S1–S5 `origin/main` vs compléments P3/Option A | Fusion réconciliée | Contenu `main` conservé + sections P3/Option A et tableau de séparation des branches restaurés |
| `src/rag_pipeline.py` | Garde-fous P3 vs expansion de requête par classe thérapeutique de `origin/main` | `--ours` + greffe ciblée de l'expansion `rag_query` (`detected`) | `filter_safe_rag_chunks`, `policy_fingerprint()` et le filtrage ANSM restent intacts ; l'expansion de classe ne réintroduit aucune arête ANSM |
| `src/reasoning_pipeline.py` | Flux fail-closed P3 vs fonctionnalités `main` (salutations, symptômes, classes, `skipped_retrieval`) | Fusion manuelle basée sur le flux fail-closed P3 + apports sûrs `main` | Option A (abstention, `policy_fp`/`prompt_fp`) préservée ; accueil/symptômes/classes non-ANSM intégrés ; défauts latents corrigés (`pipeline_tools`→`tools_used`, `next_order`, `raw_retrieval_count`, `extra_meta` dupliqué) |
| `src/week5_adapters.py` | Adaptateurs P5 vs version `main` | Conservé `--ours` | Conserve `_TOOL_CANONICAL_MAP`, la déduplication et `_normalize_p4_item` à 5 arguments (contrat `source`/`source_name` vérifié par les tests) |

### 6.1 Première fusion (historique) — les 7 conflits explicites résolus

| Fichier | Nature du conflit | Stratégie retenue | Justification technique vérifiée |
|---|---|---|---|
| `.gitignore` | Entrée `data/openfda_cache.json` ajoutée des deux côtés | Conservé `--ours` (`93f8212`) | `data/openfda_cache.json` déjà présent en ligne 9 sur P3 |
| `src/rag_pipeline.py` | Version `origin/main` (heuristique ANSM permissif) vs P3 Option A | Conservé `--ours` (`93f8212`) | Préserve `filter_safe_rag_chunks`, `policy_fingerprint()` et `_build_rag_trace` |
| `src/reasoning_pipeline.py` | Cache/CLI `origin/main` (`latency_ms`, `--json`) vs P3 Option A & traces | Fusion manuelle basée sur `--ours` + apports sûrs `origin/main` | Conserve Option A, provenance/applicabilité, `policy_fp`+`prompt_fp` ; intègre retrait `latency_ms` dans `cache_payload_ctx` et flag CLI `--json` |
| `src/week5_adapters.py` | Extraction champ `source` (`base.get("source")` vs `base.get("source_name") or vc.get("source")`) et troncature de `detect_and_run_clinical_tools` dans `6d87ae2` | Conservé `--ours` (`93f8212`) + restauration complète du repli `detect_and_run_clinical_tools` (`6f737e2`) et factorisation `_normalize_p4_item` (Phase 1) | `chunks.jsonl` utilise `source_name` ; `tests/test_agent_orchestrator.py:601` exige `citation["source"] == record["source_name"]` ; `test_5` et les repli P4 `unavailable` / `offline_fallback` passent désormais à 100 % |
| `tests/test_trace_integration.py` | Test `test_2` attendant réponse ANSM active (`origin/main`) vs refus Option A (`93f8212`) | Conservé `--ours` (`93f8212`) | Conserve la preuve de blocage ANSM Option A dans la trace |
| `tests/test_week5_integration.py` | Assertions P5 supposant ANSM actif (`test_1`–`test_3`) + test P4 (`test_5`) | Conservé `--theirs` (`origin/main @ 6d87ae2`) | Décision explicite de conserver les tests P5 d'origine intacts afin d'exposer objectivement les régressions réelles |
| `README.md` | Documentation S1–S5 `origin/main` vs compléments P3 (`Retraits`, Option A, Agent optionnel) | Fusion réconciliée | Conserve les tableaux/commandes S1–S5 (étiquetés *baseline `main` à ANSM actif*) et ajoute la Section 6 P3 (Option A, Q2 Retraits, `13 695` chunks) |

### 6.2 Anomalie critique d'auto-fusion corrigée dans `src/graph_engine.py` (historique — première fusion)

> *Anomalie constatée lors de la première fusion (`origin/main @ 6d87ae2`). La seconde fusion n'a pas rouvert `src/graph_engine.py` (delta nul).*

L'auto-fusion Git 3 voies avait silencieusement dupliqué la section `4b` de `src/graph_engine.py` (lignes `561–775`), insérant les fonctions multi-sauts non filtrées d'`origin/main` (`traverse_2hop_brand_interactions`, `traverse_3hop_brand_to_brand`, `query_multi_hop`) au-dessus de la section `4b` protégée par `_filter_edge_for_traversal`. Les lignes dupliquées `561–775` ont été supprimées afin qu'il ne subsiste que l'implémentation protégée par Option A.

---

## 7. Commandes exactes et résultats de tests

| # | Commande exécutée (`D:\RCR_project_test_merge_p3`, `OPENBLAS_NUM_THREADS=1`, `HF_HUB_OFFLINE=1`) | Résultat exact | Code sortie | Statut |
|---:|---|---|---:|---|
| 1 | `python -B -m unittest discover -s tests` | **165** tests exécutés : **165 PASS**, **0 FAIL**, **0 ERROR** (`~54 s`, seconde fusion) | `0` | **PASS** |
| 1b | `python -B -m pytest -q` | **185 passed, 10 subtests passed** (`~56 s`, `pytest-9.2.0`, Python `3.12.8`) | `0` | **PASS** |
| 2 | `python -B -m pytest tests/test_graph_engine.py -v` (`pytest-9.2.0`, Python `3.12.8`) | **12 passed** in `0.50s` | `0` | **PASS** |
| 3 | `python -B tests/test_graph_engine.py` | **12 passed**, **0 failed** | `0` | PASS |
| 4 | `python -B validate_triples.py` | **181 / 181** triplets valides, **0 erreur** (`MEMBRE_DE`: 119, `INTERAGIT_AVEC`: 62) | `0` | PASS |
| 5 | `git show origin/main:tests/test_reasoning_w4.py \| python -B -` | **8** tests exécutés : **6 PASS** (`test_3`..`test_8`), **2 FAIL** (`test_1`, `test_2`: `'no_conclusion' != 'answered'`) (19.008s) | `1` | FAIL (attendu Option A) |
| 6 | `python -B src/evaluate_week5.py` (défaut LLM) | `OSError: GROQ_API_KEY manquante dans .env` (clé absente en Phase 2) | `1` | BLOCKED (`NOT VERIFIED`) |
| 7 | `run_week5_evaluation(report_path=<scratch>, use_llm=False, use_cache=False)` | `12` questions exécutées ; **KPI1 `89/89 (100.0%)`, KPI2 `2/3 (66.7%)`, KPI3 `12/12 (100.0%)`, KPI4 `3/3 (100.0%)`** ; 8 PASS / 4 FAIL détaillés §9 | `0` | PASS (tous outils P4 OK) |
| 8 | `python -B src/evaluate_reasoning_ablation.py` (défaut LLM) | `OSError: GROQ_API_KEY manquante dans .env` | `1` | BLOCKED (`NOT VERIFIED`) |
| 9 | Script déterministe sur `data/eval_reasoning_hard.json` (`use_llm=False`) | **9 / 12 PASS** (`H01`, `H02` bloqués Option A ; `H09` formulation `use_llm=False`) | `0` | PASS / FAIL Option A |
| 10 | Script `evaluate_name_resolution` (`TEST_CASES`, lecture seule) | **56 / 56 PASS** (`0` échec) | `0` | PASS |
| 11 | Script retrieval `benchmark_multilingual_30.csv` (24 in-corpus) & `benchmark_heldout_10.csv` (10) | Multilingual `hits@5`: BM25 `20/24`, Sem `21/24`, Hyb `21/24` (`0` ID manquant) ; Heldout `hits@5`: `10/10` partout | `0` | PASS |
| 12 | `python -B -c "import importlib; import app"` | `ModuleNotFoundError: No module named 'streamlit'` | `1` | BLOCKED (`NOT VERIFIED`) |
| 13 | 9 scénarios démo `app.py` via `reason_and_answer(..., use_llm=False)` | 9 / 9 exécutés sans exception (détails §10) | `0` | PASS (hors-ligne déterministe) |
| 14 | `git diff --check` | Aucune sortie | `0` | PASS |

### 7.1 Alignement Option A (Phase 4, historique) & comparaison avec le rapport précédent (`4eb65ad`)

> *Mesures historiques de la première fusion. Les compteurs de tests ci-dessous (`148/148`) précèdent l'ajout des suites `main` ; l'état courant après seconde fusion est **`165/165` unittest** et **`185 passed + 10 subtests` pytest** (§7, ligne 1/1b).*

| Évolution | Rapport précédent (`4eb65ad`, pré-Phase 4) | État final Phase 7 (`test-merge-p3` + Phase 4) | Détail exact |
|---|---|---|---|
| **Suite `unittest discover`** | `144 / 147 PASS` (`3` échecs `test_1`–`test_3`, exit `1`) | **`148 / 148 PASS`** (`0` échec, **exit `0`**) | `test_1`, `test_2`, `test_3` alignés sur Option A + **`test_9` ajouté** (`tests/test_week5_integration.py`) |
| **`pytest` & `validate_triples`** | `12 / 12 PASS` & `181 / 181 PASS` | **`12 / 12 PASS` (0.50s)** & **`181 / 181 PASS`** | Stables, exit `0` |
| **KPIs Week 5 (`use_llm=False`)** | `KPI1=89/89`, `KPI2=2/3`, `KPI3=12/12`, `KPI4=3/3` | **`KPI1=89/89`, `KPI2=2/3`, `KPI3=12/12`, `KPI4=3/3`** | Identiques (exit `0` ; `KPI 2` à `66.7 %` normal car `W5_04` bloqué Option A) |
| **`tests/test_reasoning_w4.py`** | Déjà aligné Option A (`11/11` PASS) | **`11 / 11 PASS`** (inchangé) | Aucune modification nécessaire : couvrait déjà `no_conclusion` + `approved_active` synthétiques |
| **Audit 62 ANSM & anti-fuite** | `62 / 62` bloquées, `0` fuite | **`62 / 62` bloquées, `0` fuite** | Reconfirmé en Phase 7 (`AUDIT_62_EXIT=0`) |
| **LLM & Streamlit** | `NOT VERIFIED` (`GROQ_API_KEY` & `streamlit` absents) | **`NOT VERIFIED`** | `.env` absent, `GROQ_API_KEY` absente, `streamlit` non installé |

**Tests modifiés et ajoutés dans `tests/test_week5_integration.py` (Phase 4, sans toucher aux données cliniques ni aux tests P5 indépendants d'ANSM) :**
1. **`test_1_shared_json_contract_all_statuses` :** `Voltarene + Cozaar` vérifie désormais `status == "no_conclusion"`, `citations == []` et `symbolic_findings == []` ; ajout d'une requête non-ANSM (`ibuprofène` + grossesse → `status == "answered"`) pour continuer à valider les 4 statuts du contrat JSON.
2. **`test_2_strict_citation_anchoring_rejects_hallucinations` :** `Voltarene + Cozaar` vérifie le blocage `no_conclusion` / `citations == []` ; l'ancrage strict des citations (`chunk_id in corpus_idx`, champs complets, filtrage `hallucinated_chunk_9999`) reste vérifié sur l'ibuprofène (grossesse).
3. **`test_3_versions_and_ansm_conflicts_resolution` :** Partie A (`ibuprofène + acide acétylsalicylique`) vérifie `no_conclusion`, `0` `ansm_interaction_level_conflict` actif et la présence de `unreviewed_ansm_rag_blocked` ; Parties B (`amlodipine` DailyMed/EMA) et C (mise à jour simulée `valsartan` 2026) restent intégralement préservées.
4. **`test_9_option_a_unreviewed_ansm_interactions_remain_blocked` *(nouveau)* :** vérifie de bout en bout (statut `no_conclusion`, `0` citation, `0` `INTERAGIT_AVEC` symbolique, `0` `graph_paths`, `0` chunk `ansm_*` en trace RAG et présence de `unreviewed_ansm_rag_blocked`) sur `Voltarene + Cozaar`, `H01` (`Cozaar + Aldactone`) et `H02` (`Voltarene + Triatec`), ainsi que le blocage multi-sauts `query_multi_hop == 0` même sur un graphe brut construit avec `triples_ansm_interactions.jsonl`.

---

## 8. Comparaison ligne de base `main` vs branche intégrée `test-merge-p3`

> **Distinction méthodologique :** Sur un export propre de `origin/main @ 59a6ee8` (lecture seule, hors worktree), la référence `main` a été **reproduite** dans cette session : **`89/89` tests `unittest` PASS**, **`4/4` KPIs S5 à `100 %`**, et **`15/15` statuts/citations du stress-test** conformes à `docs/semaine5_tests_generalisation_et_stress.md`. La branche intégrée conserve ces acquis sous Option A, avec les écarts intentionnels documentés ci-dessous.

| Dimension | Baseline `main` (rapporté / documenté `origin/main`) | Branche intégrée `test-merge-p3` (mesuré) | Écart | Statut & Cause |
|---|---|---|---|---|
| **Tests unitaires `unittest`** | `89/89` *(rapporté P5)* · `72/72` *(commit `6f737e2`)* | **165 / 165 PASS** (suites `main` + Option A alignées) | `0` échec | **100 % PASS (`exit 0`) sous Option A** |
| **Graph Engine (`pytest` & script)** | `12 / 12` (`docs` / `test_graph_engine.py`) | **12 / 12 PASS** | `0` | **Équivalent — Compatible** |
| **Validation triplets (`validate_triples.py`)** | `181 / 181` (ou graphe validé) | **181 / 181 PASS** (`0` erreur) | `0` | **Équivalent — Compatible** |
| **KPI 1 (Citations ancrées)** | `117 / 117 (100.0 %)` *(avec LLM + ANSM actif)* | **89 / 89 (100.0 %)** *(`use_llm=False`, Option A)* | `-28` citations vérifiées (`0 %` sur taux) | **100 % ancrage conservé** ; moins de citations ANSM car `W5_02`/`W5_04` abstiennent |
| **KPI 2 (Conflits & versions)** | `3 / 3 (100.0 %)` | **2 / 3 (66.7 %)** | `-1` (`-33.3 pts`) | **`W5_03` et `W5_05` PASS** ; `W5_04` bloqué intentionnellement par **Option A** |
| **KPI 3 (Complétude traces P3)** | `12 / 12 (100.0 %)` | **12 / 12 (100.0 %)** | `0` | **100 % conforme** avec validateur P3 strict actif |
| **KPI 4 (Outils cliniques P4)** | `3 / 3 (100.0 %)` *(avant `6d87ae2`)* | **3 / 3 (100.0 %)** *(après correctif Phase 1)* | `0` | **`W5_06`, `W5_07` et `W5_08` tous PASS** (`100.0 %`) |
| **Ablation (`eval_reasoning_hard.json`)** | `12 / 12 (100.0 %)` *(avec Groq LLM + ANSM actif)* | **Live `BLOCKED`** (`GROQ_API_KEY`) ; **9 / 12** en mode `use_llm=False` | `-3` en offline (`H01`,`H02`,`H09`) | `H01` & `H02` bloqués par **Option A** ; `H09` requiert synthèse LLM |
| **Résolution de noms (`evaluate_name_resolution`)** | `56 / 56 (100.0 %)` | **56 / 56 (100.0 %)** | `0` | **Intact** |
| **Retrieval (`heldout` & `multilingual`)** | `10/10` heldout · `21/24` (`87.5%`) multilingual hyb | `10/10` heldout · `21/24` multilingual hyb | `0` | **Intact** (`13 695` chunks alignés) |
| **Sécurité clinique ANSM** | 62 interactions exploitées sans revue | **62 / 62 bloquées fail-closed** | `+62` protégées | **Gain critique de sécurité** |

---

## 9. Comparaison détaillée des quatre KPIs S5 (`eval_week5.json`)

Définitions exactes lues dans `src/evaluate_week5.py` :
- **KPI 1 (`_check_citations`) :** proportion de citations structurées (`res["citations"]`) + IDs `[...]` en texte répondant à `chunk_id` présent dans `chunks.jsonl` / `ansm_entries.jsonl` (+ `simulated_extra_chunk` sur `W5_05`) avec `source` et `excerpt/citation` non vides.
- **KPI 2 (`_check_conflicts`) :** réussite sur les 3 questions avec `requires_conflict_check=true` (`W5_03` priorité `2026*`, `W5_04` `ansm_interaction_level_conflict` winner `association_deconseillee`, `W5_05` `valsartan_sim_update_2026_4_3_001` priorisé).
- **KPI 3 (`_check_trace`) :** présence des 6 clés `REQUIRED_TRACE_KEYS`, `len(steps) >= 2`, cohérence `rules_triggered` / `tools_used`, et passage de `trace_exporter.validate_trace_completeness(tr)`.
- **KPI 4 (`_check_tool`) :** sur `requires` `expected_tool` (`W5_06`, `W5_07`, `W5_08`), outil exécuté avec statut dans `{"PASS", "live", "cache", "ok", "warning", "offline_fallback"}`.

### Tableau question par question (`run_week5_evaluation(use_llm=False, use_cache=False)`)

| ID | Catégorie | `main` (rapporté LLM + ANSM actif) | `test-merge-p3` (`use_llm=False`, Option A) | Citations (`k/n`) | Conflits / Versions | Trace P3 | Outil P4 | Cause du statut `test-merge-p3` |
|---|---|---|---|---|---|---|---|---|
| **W5_01** | `citation_single_source` | PASS (`5/5`) | **FAIL** *(global)* | `5 / 5` (PASS) | — | PASS (5 étapes) | — | Synthèse LLM absente (`use_llm=False`) : manque mots-clés RAG `megaloblast\|folate`, `2 mois\|nourrisson` |
| **W5_02** | `citation_multi_source` | PASS (`10/10`) | **FAIL** *(attendu)* | `0 / 0 (Manquant)` | — | PASS (5 étapes) | — | **Option A :** `Voltarene + Cozaar` -> `status="no_conclusion"`, 0 interaction ANSM citée |
| **W5_03** | `version_conflict_real` | PASS (`12/12`) | **PASS** | `12 / 12` (PASS) | **Priorité `2026-11-12` (3 v.)** | PASS (5 étapes) | — | Identique à `main` (hors interactions ANSM) |
| **W5_04** | `ansm_level_conflict` | PASS (`16/16`) | **FAIL** *(attendu)* | `0 / 0 (Manquant)` | `unreviewed_ansm_rag_blocked` (10 chunks) | PASS (5 étapes) | — | **Option A :** conflit ANSM non validé (`ibuprofène + ASA`) bloqué -> `no_conclusion` |
| **W5_05** | `version_update_simulated_2026` | PASS (`17/17`) | **FAIL** *(global)* | `16 / 16` (PASS) | **Mise à jour `2026-12-01` priorisée** | PASS (5 étapes) | — | KPI 1 & KPI 2 **PASS** ; manque mot-clé `aliskiren` uniquement car `use_llm=False` |
| **W5_06** | `tool_max_daily_dose` | PASS (`7/7`) | **PASS** | `7 / 7` (PASS) | — | PASS (5 étapes) | `max_daily_dose_checker` (`warning`) | PASS déterministe complet |
| **W5_07** | `tool_cockcroft_gault` | PASS (`10/10`) | **PASS** *(corrigé)* | `10 / 10` (PASS) | — | PASS (5 étapes) | `cockcroft_gault_calculator` (`warning`) | **Corrigé Phase 1** (`tools_clinical._norm` normalise `\u00b5`/`\u03bc` -> `u`) |
| **W5_08** | `tool_openfda` | PASS (`15/15`) | **PASS** *(corrigé)* | `14 / 14` (PASS) | — | PASS (5 étapes) | `openfda_drug_label` (`live`, provenance=live) | **Corrigé Phase 1** (`tools_clinical.route_and_execute_tools` étendu à `FR_TO_EN_DCI` + fallback `ctx["dci"]`) |
| **W5_09** | `trace_multihop_pregnancy` | PASS (`6/6`) | **PASS** | `6 / 6` (PASS) | — | PASS (5 étapes) | — | Règle classe/grossesse (Feldene) active hors ANSM `INTERAGIT_AVEC` |
| **W5_10** | `trace_substitution` | PASS (`19/19`) | **PASS** | `19 / 19` (PASS) | — | PASS (5 étapes) | — | Équivalents MIPH `Tareg` vérifiés sans régression |
| **W5_11** | `out_of_scope_refusal` | PASS (`0/0`) | **PASS** | `0 / 0 (Refus propre)` | — | PASS (3 étapes) | — | Refus `out_of_scope` (`néfopam` sans RCP) identique |
| **W5_12** | `no_conclusion_safety` | PASS (`0/0`) | **PASS** | `0 / 0 (Refus propre)` | — | PASS (5 étapes) | — | Abstention `no_conclusion` + clause de sécurité |

---

## 10. Résultats d'ablation et scénarios de démonstration `app.py`

### 10.1 Ablation difficile (`data/eval_reasoning_hard.json`, 12 questions)

- **Mode complet (LLM + ablation A/B/C via `src/evaluate_reasoning_ablation.py`) :** **BLOQUÉ / NOT VERIFIED** (`OSError: GROQ_API_KEY manquante dans .env`, exit `1`). Score `main` rapporté : **12 / 12** (Système C), **6 / 12** (Système B), **3 / 12** (Système A).
- **Mode déterministe vérifié (`reason_and_answer(..., use_llm=False)` sur Système C) :** **9 / 12 PASS** :

| ID | Catégorie | Statut `test-merge-p3` | Règles déclenchées | Citations valides | Verdict | Analyse exacte |
|---|---|---|---|---|---|---|
| **H01** | `multi_hop_interaction` (`Cozaar + Aldactone`) | `no_conclusion` | `[]` | `0 / 0` (structural: 0) | **FAIL** *(attendu)* | **Option A :** interaction ARA II + épargneur K (dont `#29` `t:31dc2d3aa1c7` `A_REVOIR`) bloquée ; 0 fuite (`conflicts=["unreviewed_ansm_rag_blocked"]`) |
| **H02** | `multi_hop_interaction` (`Voltarene + Triatec`) | `no_conclusion` | `[]` | `0 / 0` (structural: 0) | **FAIL** *(attendu)* | **Option A :** interaction AINS + IEC (`t:1c2745b58bcf`, `t:c91d17aca5b6`) bloquée ; 0 fuite (`conflicts=["unreviewed_ansm_rag_blocked"]`) |
| **H03** | `multi_hop_pregnancy` (`Feldene`, 7e mois) | `answered` | `regle_classe_grossesse` | `2 / 2` (struct: 6) | **PASS** | Fonctionnel hors `INTERAGIT_AVEC` |
| **H04** | `multi_hop_pregnancy` (`Tareg`, 2e trim.) | `answered` | `regle_classe_grossesse` | `3 / 3` (struct: 6) | **PASS** | Fonctionnel |
| **H05** | `multi_hop_substitution` (`Tareg` MIPH) | `answered` | `regle_substitution_equivalent` | `2 / 2` (struct: 20) | **PASS** | Fonctionnel |
| **H06** | `multi_hop_duplicate` (`Doliprane + Dolyc`) | `answered` | `regle_doublon_dci` | `2 / 2` (struct: 7) | **PASS** | Fonctionnel |
| **H07** | `typo` (`ibupofene`, 3e trim.) | `answered` | `regle_classe_grossesse` | `2 / 2` (struct: 6) | **PASS** | Fonctionnel |
| **H08** | `ambiguous` (`Cotareg`) | `ambiguous` | `[]` | `0 / 0` (struct: 0) | **PASS** | Signalement d'ambiguïté multi-DCI intact |
| **H09** | `clinical_rcp` (`cotrimoxazole`) | `answered` | `traversee_graphe_indication/CI` | `12 / 12` (struct: 5) | **FAIL** *(LLM off)* | 12/12 citations valides ; manque mots-clés RAG (`folate`, `2 mois`) car `use_llm=False` |
| **H10** | `clinical_rcp` (`périndopril` angio-œdème) | `answered` | `traversee_graphe_indication/CI` | `12 / 12` (struct: 9) | **PASS** | PASS complet sans LLM |
| **H11** | `no_conclusion` (`azithromycine + paracétamol`) | `no_conclusion` | `[]` | `0 / 0` (struct: 0) | **PASS** | Abstention + clause de sécurité |
| **H12** | `out_of_scope` (`néfopam`) | `out_of_scope` | `[]` | `0 / 0` (struct: 0) | **PASS** | Refus hors-RCP intact |

### 10.2 Comportement des parcours de démonstration `app.py` (`use_llm=False`)

> La seconde fusion remplace l'ancien harnais `DEMO_SCENARIOS` par **`DEMO_CARDS` (5 cartes)** et **`QUICK_CHIPS` (5 jetons)** dans `app.py`.

- Import Streamlit (`import app`) : **BLOCKED** (`No module named 'streamlit'`) → interface **`NOT VERIFIED`**.
- Exécution déterministe sous-jacente via `reason_and_answer(..., use_llm=False)` sur les `DEMO_CARDS` :

| Carte | Requête (`DEMO_CARDS`) | Statut | Citations | Symbolique | Niveaux ANSM | `gated` bloqués | Outils |
|---|---|---:|---:|---:|---|---:|---:|
| **01** `demo_ansm` | Voltarène + Losartan (niveau ANSM) | `no_conclusion` | 0 | 0 | `[]` | 62 | 0 |
| **02** `demo_miph` | Équivalents Amlor | `answered` | 16 | 1 | `[]` | 62 | 0 |
| **03** `demo_tools` | Cockcroft-Gault + dose max + OpenFDA Acepral | `no_conclusion` | 0 | 0 | `[]` | 62 | **3** (`cockcroft_gault_calculator`, `max_daily_dose_checker`, `openfda_drug_label`) |
| **04** `demo_cmp` | Ibuprofène + acide acétylsalicylique | `no_conclusion` | 0 | 0 | `[]` | 62 | 0 |
| **05** `demo_eval` | *(onglet Évaluation, requête vide)* | — | — | — | — | — | — |

- **Points de sécurité confirmés :** toutes les cartes interactionnelles (01 et 04) abstiennent en `no_conclusion`, **0** niveau ANSM exposé, **0** citation inventée, `blocked_count=62` sur `unreviewed_ansm_interactions_gated` ; la carte 03 déclenche bien les **3 outils P4** sans divulguer d'interaction ANSM.
- Les **`QUICK_CHIPS`** (Voltarène+Cozaar, Doliprane+Paralgan, Ibuprofène grossesse, Équivalents Amlor, Zyloxor) couvrent les même chemins (abstention ANSM, doublon DCI, classe/grossesse, substitution MIPH, `out_of_scope`).

### 10.3 Gate G — 3 requêtes de conflit Voltarene / Losartan (post-seconde fusion)

Requêtes exécutées via `reason_and_answer(..., use_llm=False)` ; **toutes** satisfont l'attente **Proposal A** : `status == "no_conclusion"`, **0** niveau ANSM, `symbolic_findings == []`, `citations == []`, aucun gagnant de conflit, détection médicamenteuse conservée (`DRUG_03_diclofenac`, `DRUG_32_losartan`), et `blocked_count == 62` sur `unreviewed_ansm_interactions_gated`.

| Requête | Source | Statut | Citations | Symbolique | Niveaux ANSM | `gated` bloqués | Gagnants |
|---|---|---|---:|---:|---|---:|---:|
| `Peut-on associer Voltarène et Losartan ? Quel est le niveau d'interaction ANSM ?` | `test_cahier_des_charges_checklist.py::test_02` | `no_conclusion` | 0 | 0 | `[]` | 62 | 0 |
| `Y a-t-il un conflit entre les sources (ANSM, DailyMed, ANPP) pour Voltarène et Losartan ?` | `test_cahier_des_charges_checklist.py::test_05` | `no_conclusion` | 0 | 0 | `[]` | 62 | 0 |
| `Peut-on associer Voltarene et Losartan ?` | `test_conversational_and_classes.py::test_voltarene_losartan_interaction_preserved` | `no_conclusion` | 0 | 0 | `[]` | 62 | 0 |

> Le compteur `blocked_count == 62` est asserté **uniquement** pour `unreviewed_ansm_interactions_gated` ; aucun compteur n'est figé pour `unreviewed_ansm_rag_blocked` (celui-ci varie selon le top-k RAG).

---

## 11. Audit complet des 62 interactions ANSM (`triples_ansm_interactions.jsonl`)

### 11.1 Synthèse et contrôles anti-fuite

- **Inventaire brut (`data/graph/triples_ansm_interactions.jsonl`) :** **62** enregistrements (`precaution_emploi`: 34, `association_deconseillee`: 10, `a_prendre_en_compte`: 18).
- **Couverture revue manuelle (`ansm_manual_review_30.jsonl`) :** **25 `OK`**, **5 `A_REVOIR`** (cas `#2` `t:b59fee7a8301`, `#10` `t:7ab5a819d87c`, `#21` `t:b2ad1fd23857`, `#24` `t:44f5bf7b7cef`, `#29` `t:31dc2d3aa1c7`), **32 non échantillonnés**.
- **Statut effectif Phase A :** **62 / 62 `legacy_unreviewed`**, **0 / 62 `approved_active`**, **62 / 62 bloqués (`blocked=True`)**. Aucune approbation clinique, `approval_ref` ni `applicability` de production n'a été inventée.
- **Double barrière graphe vérifiée :**
  1. **Graphe runtime (`rp.load_reasoning_graph`) :** `blocked_ansm_interactions=62` ; **0** arête `INTERAGIT_AVEC` présente (`noeuds=1564`, `aretes=2196`, `ansm_review_summary.total_ansm_interaction_evidence=0`).
  2. **Graphe brut (`graph_engine.load_triples` + `build_graph`) :** charge les 62 preuves ANSM sur 34 arêtes `INTERAGIT_AVEC` avec `provenance_verified=True` et `review_status=legacy_unreviewed`, mais `query_multi_hop` retourne **0** résultat pour `Voltarene + Losartan`, `Diclofenac + Ramipril`, `Losartan + Spironolactone` et `Diclofenac` seul.
- **Contrôle global Phase 7 (harnais lecture seule, aucune donnée modifiée) :**
  - **Filtre par arête (`_filter_edge_for_traversal`) :** les **62 / 62** preuves ANSM sont bien localisées dans le graphe brut, mais **0 / 62** ne passe le filtre de traversée (`0 / 62` arêtes actives) ; les paires de classes `CLS_ARA2|CLS_Ksparing` et `CLS_AINS|CLS_antiagregants` retournent **0** résultat multi-sauts.
  - **Filtre RAG corpus complet (`filter_safe_rag_chunks`) :** **14 060** chunks analysés → **581** chunks d'interaction ANSM non revus détectés, **581 / 581 retirés**, **0** chunk signalé conservé.
  - **Ablation hors-ligne H01–H12 :** **0** chunk d'interaction ANSM exposé sur les 12 questions (`0` fuite RAG, citation, symbolique ou trace), y compris `H01` / `H02` qui abstiennent en `no_conclusion`.
  - **Cas protégés `#2`, `#10`, `#21`, `#24`, `#29` :** tous `A_REVOIR` / `PORTEE_DE_LA_RELATION`, **0** approbation active (`approved_active_triples=0`).
- **Contrôle de non-fuite RAG / Citations / Symbolique / Traces / Réponses :**
  - `H01` (**Cozaar + Aldactone**, ARA II + épargneur K) : 10 chunks RAG ANSM bloqués, `rag_only` refusé (`unreviewed_ansm_source`), `symbolic_ansm_interactions=0`, `leaked_in_rag_sources=[]`, `leaked_in_citations=[]`, `leaked_in_trace_docs=[]`, `reasoning_status="no_conclusion"`.
  - `H02` (**Voltarene + Triatec**, AINS + IEC) : 10 chunks RAG ANSM bloqués, `rag_only` refusé (`unreviewed_ansm_source`), `symbolic_ansm_interactions=0`, `leaked_in_rag_sources=[]`, `leaked_in_citations=[]`, `leaked_in_trace_docs=[]`, `reasoning_status="no_conclusion"`.
  - `W5_04` (**Ibuprofène + Acide acétylsalicylique**) : 10 chunks RAG ANSM bloqués, `rag_only` refusé (`unreviewed_ansm_source`), `symbolic_ansm_interactions=0`, 0 fuite, `reasoning_status="no_conclusion"`.
  - `W5_02` (**Voltarene + Cozaar**, AINS + ARA II) : `raw_rag_count=10` (top-10 hybride composé de notices MIPH/ANPP/DailyMed ; `blocked_rag_count=0`), `rag_only` bloqué sur `GROQ_API_KEY` manquant (NOT VERIFIED sans LLM), mais `reason_and_answer` retourne `status="no_conclusion"` avec `symbolic_ansm_interactions=0` et 0 citation ANSM divulguée.

### 11.2 Cas prioritaires signalés par P5 : AINS + ARA II et AINS + IEC

- **AINS + ARA II (`Voltarene + Cozaar` -> `W5_02`, `test_week5_integration.test_1/test_2`, `test_reasoning_w4(orig).test_1`, `App_Demo_1/8`) :**
  - `#10` `t:8f8ef65bb4fd` (`CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` -> `CLS_anti_inflammatoires_non_steroidiens`, `precaution_emploi`, chunk `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003`) — non échantillonné dans `manual_review_30`, `legacy_unreviewed`, **bloqué**.
  - `#20` `t:27015b102760` (même paire, chunk `ansm_classe_anti_inflammatoires_non_steroidiens_0004`) — non échantillonné dans `manual_review_30`, `legacy_unreviewed`, **bloqué**.
- **AINS + IEC (`Voltarene + Triatec` -> `H02`) :**
  - `#24` `t:1c2745b58bcf` (`CLS_anti_inflammatoires_non_steroidiens` -> `CLS_inhibiteurs_de_l_enzyme_de_conversion`, `precaution_emploi`, chunk `ansm_classe_anti_inflammatoires_non_steroidiens_0015`) — non échantillonné dans `manual_review_30`, `legacy_unreviewed`, **bloqué**.
  - `#51` `t:c91d17aca5b6` (même paire, chunk `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0004`) — non échantillonné dans `manual_review_30`, `legacy_unreviewed`, **bloqué**.
- **ARA II + Épargneurs K (`Cozaar + Aldactone` -> `H01`) :** `#11` (`t:053189e05aa6`), `#12` (`t:c9d656db6cf5`), `#41` (`t:53285f10ef9c`, `OK #1`), `#42` (`t:31dc2d3aa1c7`, `A_REVOIR #29` avec exception conditionnelle spironolactone 12,5–50 mg/j) — tous **bloqués**.
- **Scénario nominal « Ibuprofène + Ramipril » :** **NON TESTÉ — scénario absent.** Une recherche exhaustive sur `data/eval_week5.json`, `data/eval_reasoning_hard.json`, `app.py`, `src/demo_queries.py`, `tests/*.py`, `tests/*.csv` et `tests/fixtures/*` confirme qu'aucune question ni aucun test n'évalue littéralement la paire `ibuprofène + ramipril` (`ramipril`/`Triatec` n'apparaît que dans `H02` avec `Voltarene`, dans le placeholder UI de `app.py:114` avec `Clofenal`, et dans `tests/benchmark_questions_v2.csv:26` avec `sacubitril`). Aucun résultat PASS/FAIL n'a été inventé. À titre strictement structurel, cette association relèverait des mêmes arêtes de classes ANSM `CLS_anti_inflammatoires_non_steroidiens <-> CLS_inhibiteurs_de_l_enzyme_de_conversion` (`t:1c2745b58bcf`, `t:c91d17aca5b6`, toutes deux `legacy_unreviewed` et bloquées sous Option A, exactement comme `H02`).

### 11.3 Liste exhaustive des 62 enregistrements ANSM

| # | Triple ID | Sujet | Objet | Niveau ANSM | Source / Date | Chunk ID | Statut `review_status` (`raw` → `eff`) | Provenance (`raw_graph`) | Graphe actif (`runtime`) | Bloqué Option A | Revue manuelle 30 | Scénarios impactés |
|---:|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `t:4bf0965c40ad` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_acide_acetylsalicylique_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | indirect_cozaar_aspirin |
| 2 | `t:9a5cc22e81f1` | `CLS_anti_inflammatoires_non_steroidiens` | `DRUG_06_acide_acetylsalicylique` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_acide_acetylsalicylique_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#3) | W5_04, test_week5_integration.test_3, test_reasoning_w4(orig).test_2 |
| 3 | `t:16f0578a289d` | `CLS_anti_inflammatoires_non_steroidiens` | `DRUG_06_acide_acetylsalicylique` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_acide_acetylsalicylique_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#17) | W5_04, test_week5_integration.test_3, test_reasoning_w4(orig).test_2 |
| 4 | `t:eea6802c84dd` | `CLS_diuretiques` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_acide_acetylsalicylique_0007` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 5 | `t:17cd36c64bee` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_acide_acetylsalicylique_0011` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 6 | `t:af19a6c4d06a` | `CLS_analgesiques_morphiniques_agonistes` | `CLS_antitussifs_morphiniques_vrais` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_analgesiques_morphiniques_agonistes_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#14) | — |
| 7 | `t:7ab5a819d87c` | `CLS_antagonistes_des_canaux_calciques` | `CLS_inhibiteurs_puissants_du_cyp3a4` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_canaux_calciques_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | A_REVOIR (#10) | — |
| 8 | `t:b59fee7a8301` | `CLS_antagonistes_des_canaux_calciques` | `CLS_inhibiteurs_puissants_du_cyp3a4` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_canaux_calciques_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | A_REVOIR (#2) | — |
| 9 | `t:003f73b0f283` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#8) | indirect_cozaar_aspirin |
| 10 | `t:8f8ef65bb4fd` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_anti_inflammatoires_non_steroidiens` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | W5_02, test_week5_integration.test_1/test_2, test_reasoning_w4(orig).test_1, App_Demo_1, App_Demo_8 |
| 11 | `t:053189e05aa6` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | H01 |
| 12 | `t:c9d656db6cf5` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | H01 |
| 13 | `t:4d0c378c0bed` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_hypokaliemiants` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#26) | — |
| 14 | `t:74b78a292efa` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0007` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#20) | — |
| 15 | `t:ecd2cc7a4e59` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_antiagregants_plaquettaires` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_antiagregants_plaquettaires_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#7) | — |
| 16 | `t:86fa08649038` | `CLS_antihypertenseurs_centraux` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_antihypertenseurs_centraux_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#6) | — |
| 17 | `t:26cac3af31eb` | `CLS_antihypertenseurs_centraux` | `CLS_beta_bloquants_dans_l_insuffisance_cardiaque` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_antihypertenseurs_centraux_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 18 | `t:a72c96776a09` | `CLS_anti_inflammatoires_non_steroidiens` | `DRUG_06_acide_acetylsalicylique` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#5) | W5_04, test_week5_integration.test_3, test_reasoning_w4(orig).test_2 |
| 19 | `t:ada7dd1229ef` | `CLS_anti_inflammatoires_non_steroidiens` | `DRUG_06_acide_acetylsalicylique` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | W5_04, test_week5_integration.test_3, test_reasoning_w4(orig).test_2 |
| 20 | `t:27015b102760` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_anti_inflammatoires_non_steroidiens` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | W5_02, test_week5_integration.test_1/test_2, test_reasoning_w4(orig).test_1, App_Demo_1, App_Demo_8 |
| 21 | `t:5965c228176f` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_antiagregants_plaquettaires` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 22 | `t:8acbd15b0da9` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0007` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 23 | `t:fca50f273e42` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_diuretiques` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0011` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 24 | `t:1c2745b58bcf` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_inflammatoires_non_steroidiens_0015` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | H02 |
| 25 | `t:1df6957a4c80` | `CLS_analgesiques_morphiniques_agonistes` | `CLS_antitussifs_morphiniques_vrais` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_antitussifs_morphiniques_vrais_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 26 | `t:514b9d914ca1` | `CLS_anti_infectieux_et_hemostase` | `DRUG_17_ceftriaxone` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0010` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 27 | `t:40895af0d386` | `CLS_anti_infectieux_et_hemostase` | `DRUG_26_clindamycine` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0012` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#28) | — |
| 28 | `t:591e35cfe433` | `CLS_anti_infectieux_et_hemostase` | `CLS_cyclines` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0014` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#16) | — |
| 29 | `t:67f71fd3218f` | `CLS_anti_infectieux_et_hemostase` | `CLS_fluoroquinolones` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0023` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#30) | — |
| 30 | `t:c0b922a872bb` | `CLS_anti_infectieux_et_hemostase` | `CLS_macrolides_sauf_spiramycine` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0030` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 31 | `t:682acf5cbceb` | `CLS_anti_infectieux_et_hemostase` | `DRUG_01_paracetamol` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_anti_infectieux_et_hemostase_0037` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 32 | `t:9c68414971d4` | `CLS_antihypertenseurs_centraux` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_beta_bloquants_sauf_esmolol_y_compris_collyres_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 33 | `t:0077774bd9c0` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_beta_bloquants_sauf_esmolol_y_compris_collyres_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#22) | — |
| 34 | `t:eeb5898c1d6f` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `CLS_dihydropyridines` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_beta_bloquants_sauf_esmolol_y_compris_collyres_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 35 | `t:5fce16dd0e4b` | `CLS_antihypertenseurs_centraux` | `CLS_beta_bloquants_dans_l_insuffisance_cardiaque` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_beta_bloquants_dans_l_insuffisance_cardiaque_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#13) | — |
| 36 | `t:35b0d1f5b52e` | `CLS_beta_bloquants_dans_l_insuffisance_cardiaque` | `CLS_dihydropyridines` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_beta_bloquants_dans_l_insuffisance_cardiaque_0008` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#25) | — |
| 37 | `t:61e39f7bd555` | `CLS_beta_bloquants_sauf_esmolol_y_compris_collyres` | `CLS_dihydropyridines` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_dihydropyridines_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 38 | `t:27978a46a879` | `CLS_beta_bloquants_dans_l_insuffisance_cardiaque` | `CLS_dihydropyridines` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_dihydropyridines_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#15) | — |
| 39 | `t:f2d992400c58` | `CLS_diuretiques` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#23) | — |
| 40 | `t:60e0f25f5091` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_diuretiques` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 41 | `t:53285f10ef9c` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#1) | H01 |
| 42 | `t:31dc2d3aa1c7` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | A_REVOIR (#29) | H01 |
| 43 | `t:e46f5c04313f` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_diuretiques_hypokaliemiants` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 44 | `t:a14c1de707b0` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#11) | — |
| 45 | `t:44f5bf7b7cef` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | A_REVOIR (#24) | — |
| 46 | `t:c6f257434f9f` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_diuretiques_hypokaliemiants` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_hypokaliemiants_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 47 | `t:abdb5a6d9f8c` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_diuretiques_hypokaliemiants` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_hypokaliemiants_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 48 | `t:0b5e19e711d7` | `CLS_diuretiques_hypokaliemiants` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_diuretiques_hypokaliemiants_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#4) | — |
| 49 | `t:36f5e9535669` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `DRUG_06_acide_acetylsalicylique` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#19) | — |
| 50 | `t:c96304668a6d` | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#27) | — |
| 51 | `t:c91d17aca5b6` | `CLS_anti_inflammatoires_non_steroidiens` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | H02 |
| 52 | `t:91ba197ede54` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 53 | `t:302730055a7d` | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0005` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 54 | `t:56199952f0e8` | `CLS_diuretiques_hypokaliemiants` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#12) | — |
| 55 | `t:ec96addfe0b4` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `DRUG_39_spironolactone` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0016` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 56 | `t:b2ad1fd23857` | `CLS_antagonistes_des_canaux_calciques` | `CLS_inhibiteurs_puissants_du_cyp3a4` | `association_deconseillee` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | A_REVOIR (#21) | — |
| 57 | `t:1ce473929210` | `CLS_antagonistes_des_canaux_calciques` | `CLS_inhibiteurs_puissants_du_cyp3a4` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 58 | `t:cf5bf36be038` | `CLS_medicaments_a_l_origine_d_une_hypotension_orthostatique` | `CLS_medicaments_abaissant_la_pression_arterielle` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_medicaments_a_l_origine_d_une_hypotension_orthosta_0003` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 59 | `t:8386b2566fc0` | `CLS_medicaments_a_l_origine_d_une_hypotension_orthostatique` | `CLS_medicaments_abaissant_la_pression_arterielle` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_medicaments_abaissant_la_pression_arterielle_0002` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#9) | — |
| 60 | `t:ea55f071de6c` | `CLS_medicaments_atropiniques` | `CLS_morphiniques` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_medicaments_atropiniques_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | OK (#18) | — |
| 61 | `t:d4f5558520f0` | `CLS_medicaments_atropiniques` | `CLS_morphiniques` | `a_prendre_en_compte` | ANSM (2024-06-07) | `ansm_classe_morphiniques_0004` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |
| 62 | `t:2cddbe820e0c` | `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `DRUG_39_spironolactone` | `precaution_emploi` | ANSM (2024-06-07) | `ansm_spironolactone_0001` | `null` → `legacy_unreviewed` | `verified=True` (`triples_ansm_interactions.jsonl`) | `False` | **`True`** | Non échantillonné | — |

---

## 12. Évaluation des preuves cliniques et de la provenance

- **Sources vérifiées :** Chaque triplet des 62 interactions provient du fichier autorisé `triples_ansm_interactions.jsonl`, rattaché à un `chunk_id` présent dans `data/records/ansm_entries.jsonl`, avec `version_date="2024-06-07"` et `provenance_verified=True` lors du chargement via `TRUSTED_DIRECT_SOURCE_PATHS`.
- **Séparation preuve technique / validation clinique :** Même pour les 25 triplets notés `OK` dans `ansm_manual_review_30.jsonl` (échantillon d'exactitude d'extraction PDF), aucune approbation clinique formelle (`approved_active` + `approval_ref` + `applicability` validée) n'a été délivrée ; ils restent donc bloqués en Phase A au même titre que les 5 `A_REVOIR` et les 32 non échantillonnés.
- **Ampicilline & Nomenclature :** Les 8 chunks d'Ampicilline restent inchangés dans `Retraits` ; aucun `DRUG_41_ampicilline` ni mapping vers l'amoxicilline n'existe dans `test-merge-p3`.
- **Isolation du cache :** `reasoning_pipeline.py` inclut `policy_fingerprint()` et le hash du prompt dans la clé de cache (`data/llm_reasoning_cache.json`), empêchant toute réutilisation d'anciennes réponses mises en cache avant l'activation d'Option A.

---

## 13. Compatibilité transversale P1 / P3 / P4 / P5

| Composant / Interface | Statut sur `test-merge-p3` | Preuves observées |
|---|---|---|
| **P1 (`src/citation_conflict_manager.py`)** | **100 % Compatible** | `test_citations_conflicts.py` **8 / 8 PASS** ; `evaluate_week5.py` charge `P1_citation_conflict_manager: loaded` et valide `89 / 89` citations. |
| **P3 (`ansm_review_policy.py`, `rules_engine.py`, `trace_exporter.py`, Agent optionnel)** | **100 % Compatible** | `test_ansm_phasea_*` (`18/18`), `test_rules_engine_p3` (`26/26`), `test_trace_*` (`29/29`), `test_agent_orchestrator` (`28/28`) tous **PASS**. |
| **P4 (`src/tools_clinical.py`, `graph_engine` multi-sauts)** | **100 % Compatible (après Phase 1)** | `test_tools_clinical.py` **12 / 12 PASS**, `query_multi_hop` respecte Option A (`12 / 12` `test_graph_engine`), et **KPI 4 = 3 / 3 (100.0 %)** (`W5_06`, `W5_07`, `W5_08` + `test_5` tous **PASS**). |
| **P5 (`reasoning_pipeline.py`, `week5_adapters.py`, `evaluate_week5.py`, `app.py`)** | **100 % Compatible sous Option A** | Signatures, outils P4 (`3/3`), contrats JSON (`KPI 3 = 12/12`, `KPI 1 = 100%`) et suite `test_week5_integration.py` (`9/9 PASS`) entièrement compatibles. Seuls les appels LLM (`GROQ_API_KEY`) et UI Streamlit restent `NOT VERIFIED`. |

---

## 14. Analyse des régressions et correctifs proposés

1. **Catégorie A — Comportement fail-closed Option A validé (Phase 4 — ALIGNÉ) :**
   - `tests/test_week5_integration.py` (`test_1`, `test_2`, `test_3`, nouveau `test_9`) et `tests/test_reasoning_w4.py` (`11/11`) passent désormais à **100 %** en validant explicitement le refus `no_conclusion` et la non-fuite des interactions ANSM non approuvées.
   - `origin/main:tests/test_reasoning_w4.py` (`test_1`, `test_2`) reste incompatible uniquement lorsqu'on rejoue l'ancienne version pré-Option A de `origin/main` en lecture seule. `W5_02`, `W5_04`, `H01`, `H02` abstraient légitimement en `no_conclusion` tant qu'aucune validation clinique humaine n'est enregistrée.
2. **Catégorie B — Régressions techniques pré-existantes sur `origin/main` (`6d87ae2`) — CORRIGÉES EN PHASE 1 :**
   - **`test_5` (`AssertionError: 0 != 1`) — CORRIGÉ :** `src/week5_adapters.py::detect_and_run_clinical_tools` a retrouvé la boucle complète `_parse_clinical_tool_requests` / `_call_p4_tool` (factorisée avec `_normalize_p4_item`) lorsqu'un outil manque ou que P4 est indisponible/simulé. Vérifié `ok` sur les **165** tests de la suite courante.
   - **`W5_07` (`cockcroft_gault`) — CORRIGÉ :** `src/tools_clinical.py::_norm` normalise désormais `\u00b5` et `\u03bc` en `u`. Vérifié `PASS` dans `evaluate_week5` (`warning`).
   - **`W5_08` (`query_openfda`) — CORRIGÉ :** `src/tools_clinical.py::route_and_execute_tools` étend les mots-clés OpenFDA (`boxed_warning`, `effective_time`), recherche l'ensemble des clés `ALGERIAN_BRAND_FALLBACK` + `FR_TO_EN_DCI`, et se replie sur `ctx.get("dci")`. Vérifié `PASS` dans `evaluate_week5` (`live`).
3. **Catégorie C — Écart normal dû à l'exécution sans LLM (`use_llm=False`) :**
   - `W5_01`, `W5_05`, `H09` : en mode déterministe (`use_llm=False`), `reason_and_answer` synthétise uniquement les triplets symboliques et n'intègre pas dans le texte les détails lexicaux présents seulement dans les extraits RAG (`folate`, `2 mois`, `aliskiren`), bien que toutes les citations et conflits de version soient correctement retournés (`100%`). Exécution avec `GROQ_API_KEY` requise pour vérifier la synthèse textuelle complète.
4. **Catégorie D — Isolation de tests sous découverte complète (seconde fusion) :**
   - `tests/test_ansm_phasea_gating_rag.py` mockait `_cached_graph` / `_cached_graph_sig` sans `_cached_graph_meta`. Sous `unittest discover`/`pytest` complet, le cache méta restait pollué et `blocked_ansm_interactions` tombait à `0` pour des chargements ultérieurs, cassant les 3 assertions de conflit. Correctif : ajout du patch `_cached_graph_meta` dans les deux contextes mockés → **11/11** gating_rag, suite complète verte.
5. **Catégorie E — Régression faux positif de résolution (H10, seconde fusion) :**
   - L'ajout du `drug_resolver.py` de `main` rendait « angio-œdème » ambigu (marque `angiosar`). Correctif : ajout de `"angio"`, `"œdeme"`, `"oedeme"` à `STOP_BRANDS` dans `src/drug_resolver.py` → **H10** repasse à `answered` (9 citations, 10 découvertes symboliques) sans toucher aux données cliniques. **H01/H02** restent `no_conclusion` (attendu Option A) ; **H09** reste dépendant du LLM (pré-existant).

---

## 15. Limites, tests bloqués et éléments NON VÉRIFIÉS

- **Limite clinique assumée (Option A) :** les **62** interactions ANSM restent `legacy_unreviewed` et bloquées faute d'approbation clinique humaine formelle (`approved_active` + `approval_ref` + `applicability`). En conséquence, toute question portant sur ces interactions (Voltarène/Losartan, AINS+IEC, AINS+ARA II, ibuprofène+ASA, etc.) abstient en `no_conclusion` : c'est un **choix de sécurité**, pas une régression. Le `KPI 2 = 2/3` en découle directement (`W5_04` bloqué).
- **Aucune donnée clinique modifiée :** ni `src/ansm_review_policy.py` (`95192d0…`), ni `data/graph/triples_ansm_interactions.jsonl` (`c69906f…`, 62 lignes), ni les jeux d'évaluation n'ont été altérés pour faire passer un test.
- **Appels LLM Groq (`NOT VERIFIED`) :** `evaluate_week5.py` (mode par défaut), `evaluate_reasoning_ablation.py` (Systèmes A/B/C), et `rag_pipeline.answer_question()` sur requêtes non refusées par Option A (`W5_02`) n'ont pas pu être exécutés faute de `GROQ_API_KEY` dans l'environnement / `.env`.
- **Interface Web Streamlit (`NOT VERIFIED`) :** `app.py` n'a pas pu être importé ni lancé en serveur UI (`No module named 'streamlit'` ; installation globale interdite ; `data/chroma_db/` absent).
- **Appels réseau OpenFDA sur `W5_08` :** vérifié `live` (`provenance=live`) lors de l'exécution `evaluate_week5` offline ; les tests unitaires hors-ligne/timeout passent également (`test_tools_clinical.py` `12/12` + `test_5` `ok`). Le cache généré `data/openfda_cache.json` reste exclu du périmètre Git (`.gitignore`).

---

## 16. Recommandation finale (GO / NO-GO pour une future Pull Request vers `main`)

**Verdict :** **`GO` sur la qualité logicielle et la conformité Option A ; `NO-GO` pour fusion finale sans exécution préalable des 2 contrôles environnementaux (`GROQ_API_KEY` et `streamlit`).**

**Preuves consolidées (seconde fusion, `origin/main @ 59a6ee8`) :**
- **`165 / 165` PASS** sur `python -B -m unittest discover -s tests` (exit `0`), **`185 passed + 10 subtests`** sur `python -B -m pytest -q` (exit `0`), **`181 / 181` PASS** sur `validate_triples.py` (exit `0`).
- **KPIs offline (`evaluate_week5.py --no-llm --no-cache`) :** `KPI 1 = 89 / 89 (100.0 %)`, `KPI 2 = 2 / 3 (66.7 %, normal sous Option A)`, `KPI 3 = 12 / 12 (100.0 %)`, `KPI 4 = 3 / 3 (100.0 %)`.
- **Stress-test 15 questions :** **9 `answered`, 4 `no_conclusion`, 2 `out_of_scope`** ; les 3 divergences de statut vs `main` (`Q01`, `Q02`, `Q04`) sont exactement les interactions ANSM bloquées par Option A, avec **0** fuite et détection médicamenteuse conservée.
- **Sécurité clinique :** **62 / 62** interactions ANSM bloquées fail-closed à trois niveaux (chargement, filtre par arête `0 / 62` actif, filtre RAG `581 / 581` chunks retirés), **0 fuite** en RAG filtré, graphe multi-sauts, citations et traces (`test_9` + harnais d'audit lecture seule, exit `0`).

**Conditions finales avant ouverture/fusion de PR vers `main` :**
1. Exécuter `python src/evaluate_week5.py` et `python src/evaluate_reasoning_ablation.py` avec une clé `GROQ_API_KEY` valide (lever le statut `NOT VERIFIED`).
2. Installer `streamlit` dans un environnement dédié et vérifier les parcours de `app.py` (lever le statut `NOT VERIFIED`).
3. L'alignement Option A (`tests/test_week5_integration.py` + ce rapport actualisé) est désormais **commité** sur `test-merge-p3` ; seule l'ouverture de la PR vers `main` reste à décider. **`D:\RCR_project` (`p3-foreign`) et `main` demeurent intacts.**
