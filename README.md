# Pharmeazor — Système Neuro-Symbolique d'Information Pharmaceutique (RCR)

Assistant d'aide à la recherche et au raisonnement clinique sur les médicaments commercialisés ou enregistrés en **Algérie** (**40 DCI**, **13 600 chunks** multi-sources avec hiérarchie de preuves `Tier 1 > 2 > 3 > 4` et traçabilité stricte des citations).

---

## 1. Architecture du projet

```text
RCR_project/
├── README.md                              # Documentation principale et accès rapide aux rapports
├── NOTE_COUVERTURE.md                     # Couverture & traçabilité détaillée des 40 médicaments
├── validate_triples.py                    # Validateur global des triplets du graphe
├── baseline_llm.py                        # Script baseline Semaine 1 (LLM seul)
│
├── data/                                  # Corpus, index vectoriels, graphe & jeu d'évaluation
│   ├── entities.csv                       # Catalogue officiel des 40 DCI (FR/EN, marques, ATC, classes)
│   ├── chunks.jsonl                       # Corpus unifié et validé (13 600 chunks ANPP/MIPH/DailyMed/ANSM/EMA)
│   ├── embeddings.npy                     # Embeddings normalisés (intfloat/multilingual-e5-small)
│   ├── eval_reasoning_hard.json           # Benchmark difficile (12 questions : multi-sauts, pièges, abstentions)
│   └── graph/                             # Triplets JSONL validés (ANSM, LLM, MIPH Nomenclature) & graphe exporté
│
├── src/                                   # Code source actif (Retrieval, Graphe, Raisonnement, Audits)
│   ├── drug_resolver.py                   # Résolution multi-format (FR/EN/AR, marques, ATC, fautes, ambiguïtés)
│   ├── bm25_v4.py                         # Recherche lexicale BM25Okapi avec expansion FR/EN/AR & anti-drift
│   ├── similarity_search.py               # Recherche sémantique cosinus exacte + reranking métadonnées
│   ├── hybrid_search_v2.py                # Fusion Hybride RRF (BM25 + Sémantique)
│   ├── rag_pipeline.py                    # Pipeline RAG avec garde-fous déterministes pré-LLM
│   ├── graph_engine.py                    # Moteur de graphe NetworkX (validation, déduplication, traversées 2–3 sauts)
│   ├── ids.py                             # Générateur canonique d'identifiants (DRUG_, BRAND_, CLS_, triple_id)
│   ├── llm_extract.py                     # Runner d'extraction LLM (openai/gpt-oss-120b, Groq) + vérification verbatim
│   ├── reasoning_pipeline.py              # Pipeline neuro-symbolique complet (Résolution + Graphe + 4 Règles + RAG + LLM)
│   ├── evaluate_heldout.py                # Évaluation Retrieval hors réglage (10 questions) & refus hors corpus
│   ├── evaluate_multilingual.py           # Évaluation multilingue FR / EN / AR (30 questions)
│   ├── evaluate_name_resolution.py        # Benchmark résolution & normalisation des noms (56 cas)
│   ├── evaluate_reasoning_ablation.py     # Ablation 3 systèmes (LLM seul vs RAG hybride vs RAG+Graphe+Règles)
│   ├── verify_nomenclature_p5.py          # Audit MIPH (lot 25 % P5) & calibration sur 30 triplets aléatoires
│   └── ...                                # Scripts d'ingestion, nettoyage, chunking & indexation (Semaines 1–3)
│
├── tests/                                 # Suites de tests & benchmarks CSV
│   ├── test_reasoning_w4.py               # 8 tests d'intégration Semaine 4 (multi-sauts, règles, abstention, refus)
│   ├── test_name_resolver.py              # 7 tests unitaires de résolution de noms (Semaine 3)
│   ├── test_graph_engine.py               # Tests du moteur de graphe (pytest)
│   ├── benchmark_heldout_10.csv           # Jeu aveugle FR -> EN (10 questions + 3 hors corpus)
│   └── benchmark_multilingual_30.csv      # Jeu multilingue FR / EN / AR (30 questions)
│
└── docs/                                  # Spécifications & rapports d'évaluation consolidés
    ├── ontology.md                        # Référence d'ontologie (types, prédicats, format de preuve)
    ├── chunk_format.md                    # Schéma des chunks et hiérarchie Tier 1–4
    ├── mission.md                         # Règles de sécurité clinique et périmètre
    ├── official_coverage.md               # Couverture ANPP / MIPH générée par make_official_records.py
    ├── terms_log.md                       # Provenance légale et conditions d'utilisation des sources
    ├── semaine2_evaluation_couverture.md  # Rapports Semaines 1–2 (Baseline, Held-out 100%, Multilingue FR/EN/AR)
    ├── semaine3_extraction_resolution.md  # Rapports Semaine 3 (Graphe 2 417 triples, Anti-hallucination P4, Noms 56/56)
    ├── semaine4_raisonnement_ablation.md  # Rapports Semaine 4 (Tests neuro-symboliques & Ablation 12/12 vs 6/12 vs 3/12)
    └── verif_nomenclature_miph.md         # Audits croisés Nomenclature MIPH (Lot 3 P4 + Lot 4 P5 & Calibration 30/30)
```

---

## 2. Table des matières des rapports (Évaluations & Preuves)

| Thème / Semaine | Rapport consolidé | Résultats clés |
| :--- | :--- | :--- |
| **Ontologie & Architecture** | [`docs/ontology.md`](docs/ontology.md) · [`docs/chunk_format.md`](docs/chunk_format.md) | 8 prédicats, preuves obligatoires (`chunk_id`, `citation`), conservation du niveau ANSM |
| **Couverture du corpus** | [`NOTE_COUVERTURE.md`](NOTE_COUVERTURE.md) · [`docs/official_coverage.md`](docs/official_coverage.md) | **13 600 chunks** · 40 DCI (`14` ANPP Tier 1, `25` DailyMed/EMA Tier 3, `1` MIPH seule) |
| **Semaines 1–2 : Retrieval & Multilingue** | [`docs/semaine2_evaluation_couverture.md`](docs/semaine2_evaluation_couverture.md) | **100 % Recall@5** sur held-out (`10/10`), **100 % refus** hors corpus (`3/3` & `6/6`), **87.5 %** multilingue FR/EN/AR |
| **Semaine 3 : Graphe & Résolution** | [`docs/semaine3_extraction_resolution.md`](docs/semaine3_extraction_resolution.md) | **2 417 triples** fusionnés (`0` rejet), **0 % hallucination** P4 (`270/284` validés), **56/56 (100 %)** résolution de noms P5 |
| **Semaine 4 : Raisonnement & Ablation** | [`docs/semaine4_raisonnement_ablation.md`](docs/semaine4_raisonnement_ablation.md) | **12/12 (100 %)** (`RAG + Graphe + Règles`) vs **6/12 (50 %)** (`RAG hybride`) vs **3/12 (25 %)** (`LLM seul`), **0** hallucination |
| **Audit Nomenclature MIPH** | [`docs/verif_nomenclature_miph.md`](docs/verif_nomenclature_miph.md) | Lots 3 (P4) & 4 (P5) : **388/388 (100 %)** conformes · Calibration sur 30 triplets : **0 faux positif, 0 manqué (30/30)** |

---

## 3. Commandes clés

### Suite de tests de non-régression
```bash
python -m unittest discover -s tests -v
```

### Pipeline neuro-symbolique & évaluation comparative (ablation)
```bash
# Démo déterministe (sans appel réseau)
python src/reasoning_pipeline.py

# Ablation complète (LLM seul vs RAG hybride vs RAG + Graphe + Règles, avec cache disque)
python src/evaluate_reasoning_ablation.py
```

### Audits & Benchmarks reproductibles
```bash
# Audit MIPH (4e quart 25 % + calibration 30 triplets seed=42)
python src/verify_nomenclature_p5.py --sample-audit 30 --seed 42

# Résolution & normalisation des noms (56 cas)
python src/evaluate_name_resolution.py

# Benchmarks Retrieval & Multilingue (hors réglage + FR/EN/AR)
python src/evaluate_heldout.py
python src/evaluate_multilingual.py
```

---

## 4. Sécurité & Règles cliniques

- **Zéro hallucination :** refus déterministe hors catalogue / RCP absent (`néfopam`) et avertissement explicite en cas d'ambiguïté multi-DCI (ex. `Cotareg`, `Lotevan`).
- **Avertissement graphe ouvert :** *« L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique. »*
- **Confidentialité :** les clés API (`.env`), la base locale (`data/chroma_db/`) et les caches LLM (`data/llm_*.json`) sont exclus de Git via `.gitignore`.
