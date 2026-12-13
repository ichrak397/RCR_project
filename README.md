# Pharmeazor — Assistant neuro-symbolique d'information pharmaceutique

Projet 2 du module RCR · M1-IA · Université Constantine 2 — Abdelhamid Mehri

Assistant d'aide à la recherche et au raisonnement documentaire sur **40 DCI** de pratique courante (antalgiques/AINS, antibiotiques, antihypertenseurs) enregistrées ou commercialisées en **Algérie**. Il s'appuie sur **13 695 chunks** multi-sources avec hiérarchie de preuves (`Tier 1 > 2 > 3 > 4`), un graphe de connaissances, des règles symboliques et une traçabilité stricte des citations.

> **Le système ne prescrit pas et ne diagnostique pas.** Il aide à retrouver et à contrôler une information ; la décision reste celle du professionnel de santé. Toute information affichée cite sa source, et « aucune interaction trouvée » n'est jamais présenté comme « sans risque ».

---

## 1. Fonctionnalités

- **Collecte et provenance** : sources officielles (ANPP, nomenclature MIPH), étrangères (DailyMed, EMA, Thésaurus ANSM) et portails algériens (Pharm'Net, dzair-pharma), avec source, date de collecte, langue et niveau d'autorité.
- **Normalisation des noms** : DCI fr/en, noms commerciaux, codes ATC, arabe, fautes de frappe, cas ambigus signalés (`src/drug_resolver.py`).
- **Recherche** : BM25 (`bm25_v4.py`), sémantique (`similarity_search.py`, `multilingual-e5-small`) et hybride RRF (`hybrid_search_v2.py`).
- **Graphe de connaissances** NetworkX : traversées de 2 à 3 sauts, niveau ANSM toujours conservé.
- **Règles symboliques** : héritage de classe, doublon de DCI, classe/grossesse, substitution.
- **Réponses avec preuves** : citations vérifiées (`chunk_id`), gestion des versions et des conflits entre sources, refus hors périmètre, abstention quand les sources ne suffisent pas.
- **Outils cliniques** : Cockcroft–Gault, vérificateur de dose quotidienne maximale, OpenFDA Drug Label.
- **Trace explicable** (`--show-trace`) : entités résolues, documents, chemins du graphe, règles, outils, conflits.
- **Interface Streamlit** : 5 vues, 5 modes, thème clair/sombre, exports JSON/Markdown.

---

## 2. Installation

Prérequis : Python 3.13 (version utilisée pendant le développement) et Git.

```bash
git clone <URL_DU_DEPOT>
cd RCR_project

python -m venv venv
# Windows : venv\Scripts\activate      Linux/macOS : source venv/bin/activate

pip install -r requirements.txt
```

### Configuration de la clé API

Le modèle génératif commun est `openai/gpt-oss-120b`, via l'API Groq (plan gratuit). Chaque personne utilise sa propre clé.

```bash
cp .env.example .env        # Windows : copy .env.example .env
# puis renseigner GROQ_API_KEY dans .env
```

Le fichier `.env` n'est jamais versionné. Le mode `--no-llm` et les évaluations déterministes fonctionnent sans clé.

### Reconstruction de l'index vectoriel

La base `data/chroma_db/` n'est pas versionnée : elle doit être reconstruite après le clone. Les embeddings (`data/embeddings.npy`, `data/embeddings_ids.json`) doivent contenir autant de lignes que `data/chunks.jsonl` (13 695).

```bash
# 1) Embeddings (seulement si le nombre de lignes diffère de chunks.jsonl ; cache incrémental)
python src/generate_embeddings.py

# 2) Index ChromaDB (collection pharmeazor_chunks)
python src/vector_db.py
```

Si `vector_db.py` signale `Size mismatch`, relancer l'étape 1.

---

## 3. Utilisation

### Interface Streamlit

```bash
streamlit run app.py
```

- **5 vues** : Accueil, Assistant, Comparaison, Évaluation, Sources.
- **5 modes** : LLM seul, BM25, Embeddings, RAG hybride, Neuro-symbolique.
- Métadonnées affichées (version, date de collecte, tier), graphe du raisonnement, exports JSON et Markdown.

### Pipeline en ligne de commande

```bash
# Démo déterministe avec trace complète
python src/reasoning_pipeline.py --query "Peut-on associer Voltarene et Cozaar ?" --no-llm --show-trace
```

---

## 4. Tests et évaluations

### Suite de tests de non-régression (S3 + S4 + S5)
```bash
# Suite complète de non-régression
python -m unittest discover -s tests -v
```

Résultat de référence sur `main` (commit `59a6ee8`) : **89 tests PASS**. Sur `test-merge-p3`, la suite inclut en plus les tests P3/ANSM : voir [`docs/p5_p3_integration_compatibility_report.md`](docs/p5_p3_integration_compatibility_report.md). Certains tests (retrieval) interrogent ChromaDB : exécuter d'abord `python src/vector_db.py`. Avec `pytest`, une collection absente fait échouer des tests d'environnement.

```bash
python src/evaluate_week5.py              # 4 KPI sur 12 questions
python src/evaluate_reasoning_ablation.py # LLM seul vs RAG hybride vs RAG + graphe + règles
python src/evaluate_heldout.py            # retrieval hors réglage (10 questions + refus hors corpus)
python src/evaluate_multilingual.py       # FR / EN / AR (30 questions)
python src/evaluate_name_resolution.py    # résolution des noms (56 cas)
python src/verify_nomenclature_p5.py --sample-audit 30 --seed 42   # audit MIPH
```

Les appels LLM sont mis en cache (`data/llm_*.json`, non versionnés) ; les évaluations officielles sont calculées en mode déterministe.

---

## 5. Résultats principaux

| Thème | Résultat | Rapport |
|---|---|---|
| Corpus | 13 695 chunks, 40 DCI : 14 RCP ANPP (Tier 1), 25 DailyMed/EMA (Tier 3), 1 nomenclature MIPH seule (néfopam) | `NOTE_COUVERTURE.md`, `docs/official_coverage.md` |
| Retrieval hybride, 25 questions | Recall@5 = 92 % (23/25), MRR = 0,6647 | `docs/semaine2_evaluation_couverture.md` |
| Hors réglage, 10 questions | Recall@5 = 10/10 pour BM25, sémantique et hybride ; 3/3 refus hors corpus | idem |
| Multilingue FR/EN/AR | Recall@5 = 87,5 % (24 questions) ; refus hors corpus 6/6 | idem |
| Résolution de noms | 56/56 | `docs/semaine3_extraction_resolution.md` |
| Extraction LLM vs gold (40 triplets) | Rappel 57,5 %, précision 21,1 %, F1 30,87 % | idem |
| Anti-hallucination | 270/284 triplets validés ; audit manuel 26/30 corrects, 0 hallucination | idem |
| Graphe final | 1 620 nœuds, 2 293 relations, 2 417 preuves, 0 nœud isolé, 4 conflits conservés | idem |
| Ablation, 12 questions | LLM seul 3/12 · RAG hybride 6/12 · RAG + graphe + règles 12/12 | `docs/semaine4_raisonnement_ablation.md` |
| KPI Semaine 5 | Citations 117/117 · Conflits/versions 3/3 · Traces 12/12 · Outils 3/3 | `docs/semaine5_evaluation_complete.md` |
| Stress-test, 15 questions inédites | 9/15 PASS stricts, 10/15 cliniquement sûres | `docs/semaine5_tests_generalisation_et_stress.md` |
| Audit nomenclature MIPH | Lots P4 et P5 audités ; calibration de l'audit sur 30 triplets | `docs/verif_nomenclature_miph.md` |

Les 100 % de l'ablation et des KPI portent sur des jeux de 12 questions préparés par l'équipe ; le stress-test sur questions inédites donne 60 %. Le détail semaine par semaine est dans [`docs/journal.md`](docs/journal.md).

---

## 6. Architecture du dépôt

```text
RCR_project/
├── README.md
├── app.py                         # Interface Streamlit
├── NOTE_COUVERTURE.md             # Couverture et traçabilité des 40 médicaments
├── validate_triples.py            # Validateur des triplets du graphe
├── baseline_llm.py                # Baseline Semaine 1 (LLM seul)
├── requirements.txt               # Dépendances
├── .env.example                   # Modèle de configuration (sans clé)
│
├── data/
│   ├── entities.csv               # 40 DCI (fr/en, marques, ATC, classes)
│   ├── chunks.jsonl               # Corpus unifié (13 695 chunks)
│   ├── embeddings.npy             # Embeddings multilingual-e5-small, normalisés
│   ├── embeddings_ids.json        # chunk_id dans l'ordre des embeddings
│   ├── eval_reasoning_hard.json   # 12 questions : multi-sauts, pièges, abstention
│   ├── eval_week5.json            # 12 questions : citations, conflits, outils, traces
│   └── graph/                     # Triplets JSONL validés (ANSM, LLM, nomenclature)
│
├── src/
│   ├── drug_resolver.py           # Résolution des noms
│   ├── bm25_v4.py                 # Recherche lexicale
│   ├── similarity_search.py       # Recherche sémantique + reranking
│   ├── hybrid_search_v2.py        # Fusion RRF
│   ├── vector_db.py               # Indexation ChromaDB
│   ├── generate_embeddings.py     # Calcul des embeddings
│   ├── rag_pipeline.py            # RAG avec garde-fous avant le LLM
│   ├── graph_engine.py            # Moteur de graphe (validation, traversées 2–3 sauts)
│   ├── rules_engine.py            # Règles symboliques
│   ├── reasoning_pipeline.py      # Pipeline neuro-symbolique (contrat JSON, --show-trace)
│   ├── citation_conflict_manager.py  # Citations, versions, conflits
│   ├── trace_exporter.py          # Trace JSON / Markdown et audit de complétude
│   ├── tools_clinical.py          # Cockcroft–Gault, dose maximale, OpenFDA
│   ├── week5_adapters.py          # Adaptateurs des modules de la Semaine 5
│   ├── llm_extract.py             # Extraction LLM (Groq) + vérification verbatim
│   ├── extract_nomenclature.py    # Extraction CONTIENT / EQUIVALENT_DE (MIPH)
│   ├── evaluate_*.py              # Évaluations (held-out, multilingue, noms, ablation, S5)
│   └── ...                        # Collecte, nettoyage, chunking, audits (Semaines 1–4)
│
├── tests/                         # Tests unitaires, d'intégration, benchmarks CSV
│   ├── test_graph_engine.py
│   ├── test_name_resolver.py
│   ├── test_reasoning_w4.py
│   ├── test_week5_integration.py
│   ├── test_citations_conflicts.py
│   ├── test_tools_clinical.py
│   ├── test_trace_*.py
│   └── benchmark_*.csv · questions.csv · gold_triples.csv
│
└── docs/
    ├── journal.md                 # Journal de projet S1 → S5
    ├── mission.md · ontology.md · chunk_format.md
    ├── official_coverage.md · terms_log.md · Provenance.csv
    ├── semaine2_evaluation_couverture.md
    ├── semaine3_extraction_resolution.md
    ├── semaine4_raisonnement_ablation.md
    ├── semaine5_evaluation_complete.md · semaine5_eval_outils_p4.md
    ├── semaine5_traces_exemples.md · semaine5_tests_generalisation_et_stress.md
    └── verif_nomenclature_miph.md
```

---

## 7. Sources et conformité

| Tier | Type | Exemples |
|---|---|---|
| 1 | RCP et notices officiels | ANPP (Algérie) |
| 2 | Nomenclature officielle | Ministère de l'Industrie pharmaceutique (MIPH) |
| 3 | Références institutionnelles étrangères | Thésaurus ANSM, DailyMed, EMA |
| 4 | Portails professionnels algériens | Pharm'Net, dzair-pharma |

En cas de contradiction, la source de rang supérieur l'emporte et le conflit est signalé. Les sources étrangères sont un complément, jamais un substitut. Chaque enregistrement garde sa source, sa date de version et sa date de collecte. Les conditions d'utilisation consultées sont consignées dans `docs/terms_log.md` ; les données de démonstration d'interactions de Pharm'Net ne sont pas utilisées.

---

## 8. Sécurité et limites

- **Pas de recommandation clinique** : refus des demandes de prescription, de diagnostic et de conseil personnalisé.
- **Absence de relation ≠ absence de risque** : *« L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique. »*
- **Abstention** : médicament hors catalogue, RCP absent (néfopam) ou ambiguïté de DCI (ex. Cotareg, Lotevan) : le système le signale au lieu de deviner.
- **Limites connues** :
  - catalogue limité à 40 DCI ;
  - précision de l'extraction LLM faible (21,1 %), d'où le filtre de citation exacte ;
  - requêtes mixtes (DCI connue dans une demande de prescription déguisée, substance hors catalogue, requêtes administratives MIPH) parfois mal gérées ;
  - récupération plus faible en arabe (75 % sur 8 questions) ;
  - exhaustivité des interactions ANSM non vérifiée par rapport au PDF officiel ;
  - les outils cliniques sont des aides techniques, pas une validation clinique.
- **Données** : textes publics uniquement, aucune donnée de patient réel ; les ordonnances de test sont fictives.
- **Secrets** : `.env`, `data/chroma_db/`, caches LLM et `data/openfda_cache.json` sont exclus de Git.

---

## 9. Équipe

Équipe de 5 en S1–S3, de 4 (P1(benmounah), P3(ramdani), P4(hadj chabane), P5(benmissi)) à partir de S4. Le détail des contributions et l'historique figurent dans `docs/journal.md` et dans l'historique Git (une branche par membre, fusion par pull request).

---

## 10. P3 — ANSM Option A (branche `test-merge-p3`)

- **Politique ANSM Option A fail-closed :** `src/ansm_review_policy.py`, `src/graph_engine.py` (HMAC/manifest provenance + traversées multi-sauts filtrées Option A), `src/rag_pipeline.py`, `src/reasoning_pipeline.py` (allowlist `TRUSTED_DIRECT_SOURCE_PATHS`, `dose_mg_per_day`, `clinical_context_codes`, isolation de cache par `policy_fingerprint()`) et `validate_triples.py`. Les **62** enregistrements `data/graph/triples_ansm_interactions.jsonl` restent `legacy_unreviewed` et bloqués pour toute conclusion clinique active jusqu'à revue clinique formelle.
- **Règles & rapports de preuve :** `src/rules_engine.py`, `tests/test_rules_engine_p3.py`, `tests/test_ansm_phasea_gating_rag.py`, `tests/test_ansm_phasea_provenance.py`, `docs/p3_rules_engine.md`, `docs/rapport_preuve_ansm_week3.md`, `docs/ansm_five_cases_technical_decisions.md`.
- **Q2 Retraits & décision Ampicilline :** Groupe A (105 IDs, `docs/p3_q2_105_gap_investigation.md`) déjà couvert par `triples_nomenclature.jsonl` ; Groupe B (8 chunks ampicilline) maintenu hors catalogue et non mappé selon la décision Ontology Owner (`docs/q2_ampicillin_group_b_mapping_decision.md`) ; `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` ne contient aucun triple.
- **Orchestrateur d'agents optionnel (hors périmètre obligatoire) :** `src/agent_orchestrator.py`, `src/agent_stub.py`, `tests/test_agent_orchestrator.py`, `tests/fixtures/`, documenté dans `docs/week6_p3_technical_notes.md`.
- **Note de version des datasets :** sur `test-merge-p3`, `data/chunks.jsonl` reprend le corpus `origin/main` (**13 695** chunks, contre **13 600** sur `p3-foreign`), aligné par `chunk_id` dans `src/similarity_search.py`, tandis que `data/graph/triples_ansm_interactions.jsonl` (**62** enregistrements non revus) et `docs/Provenance.csv` conservent l'état de provenance vérifié P1/P3.

---

## 11. État des branches et périmètre de validation

| Branche | Commit de référence | Rôle | Statut |
| :--- | :--- | :--- | :--- |
| `main` | `59a6ee8` | Référence P1/P4/P5 : 89/89 tests, 4/4 KPI, stress-test 15 questions | Validée côté `main` uniquement ; **ne contient pas** `src/ansm_review_policy.py` ni les garde-fous Option A |
| `p3-foreign` | `93f8212` | Apport P3 isolé (Option A, règles, provenance) | Isolée, non fusionnée dans `main` |
| `test-merge-p3` | intégration locale | Intégration P3+P5 avec Option A active | Résultats mesurés sur cette branche uniquement ; **non publiée** (aucun push, aucune PR) |

Les trois branches sont **séparées** : `main` n'est pas protégée par `p3-foreign`, et les résultats d'une branche ne s'appliquent pas automatiquement aux autres.

---

## 12. Limite de sécurité clinique

Les interactions ANSM extraites sont des **preuves documentaires** pour un prototype académique. Elles ne sont pas indépendamment validées cliniquement pour un usage en production. Les **62** interactions `legacy_unreviewed` restent bloquées ; une revue par un professionnel de santé qualifié est requise avant toute activation en production.
