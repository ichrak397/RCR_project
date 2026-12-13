# Évaluation Complète Semaine 5 — Intégration Neuro-Symbolique & 4 KPIs (P5)

**Jeu d'évaluation :** [`data/eval_week5.json`](../data/eval_week5.json) (**12 questions ciblées**)  
**Pipeline évalué :** [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py) + [`src/week5_adapters.py`](../src/week5_adapters.py) (`openai/gpt-oss-120b`, Groq)  

> **Note d'intégration (branche `test-merge-p3`, 2026-12-13).** Les mesures ci-dessous ont été **rejouées en mode déterministe hors-ligne** (`use_llm=False`, `use_cache=False`) sur la branche intégrée P3/P5 avec la politique ANSM **Option A — fail-closed**. Les valeurs historiques de `origin/main` (ANSM actif + LLM Groq) sont conservées pour référence : **KPI 1 = 117/117 (100 %)** et **KPI 2 = 3/3 (100 %)**. Sous Option A, `W5_02`/`W5_04` abstiennent en `no_conclusion` (interactions ANSM non validées cliniquement), d'où **KPI 1 = 89/89** et **KPI 2 = 2/3** ; les KPI 3 et 4 restent à **100 %**. Détail complet : [`docs/p5_p3_integration_compatibility_report.md`](p5_p3_integration_compatibility_report.md).

---

## 1. Tableau Exécutif des 4 KPIs (Mesures réelles)

| KPI | Indicateur | Score ($k/n$) | Pourcentage | Statut / Remarques réelles |
| :---: | :--- | :---: | :---: | :--- |
| **KPI 1** | **Validité des citations (Ancrage)** | **89 / 89** | **100.0 %** | 0 citation inventée ; chaque `chunk_id` vérifié contre `chunks.jsonl` / `ansm_entries.jsonl` |
| **KPI 2** | **Résolution conflits & versions** | **2 / 3** | **66.7 %** | Versions (`2026-11-12` > `2025-11-19`, mise à jour 2026) & hiérarchie ANSM stricte avec preuves conservées |
| **KPI 3** | **Complétude des traces (6 champs)** | **12 / 12** | **100.0 %** | `entities_resolved`, `documents_retrieved`, `graph_paths`, `rules_triggered`, `tools_used`, `steps` |
| **KPI 4** | **Succès des appels d'outils réels (P4)** | **3 / 3** | **100.0 %** | Tous les outils P4 exécutés avec succès |

---

## 2. Tableau Détaillé des 12 Questions (`W5_01` à `W5_12`)

| ID | Catégorie | Citations (`k/n`) | Conflits / Versions | Trace | Outil déclenché & Statut | Verdict |
| :---: | :--- | :---: | :--- | :---: | :--- | :---: |
| **W5_01** | `citation_single_source` | `5/5` | — | PASS (5 étapes) | — | **FAIL** |
| **W5_02** | `citation_multi_source` | `0/0 (Manquant)` | — | PASS (5 étapes) | — | **FAIL** |
| **W5_03** | `version_conflict_real` | `12/12` | Priorité 2026-11-12 (historique 3 v.) | PASS (5 étapes) | — | **PASS** |
| **W5_04** | `ansm_level_conflict` | `0/0 (Manquant)` | Conflit ANSM non résolu selon hiérarchie | PASS (5 étapes) | — | **FAIL** |
| **W5_05** | `version_update_simulated_2026` | `16/16` | Mise à jour 2026-12-01 priorisée + historique conservé | PASS (5 étapes) | — | **FAIL** |
| **W5_06** | `tool_max_daily_dose` | `7/7` | — | PASS (5 étapes) | `max_daily_dose_checker` (`warning`) | **PASS** |
| **W5_07** | `tool_cockcroft_gault` | `10/10` | — | PASS (5 étapes) | `cockcroft_gault_calculator` (`warning`) | **PASS** |
| **W5_08** | `tool_openfda` | `14/14` | — | PASS (5 étapes) | `openfda_drug_label` (`live`, provenance=live) | **PASS** |
| **W5_09** | `trace_multihop_pregnancy` | `6/6` | — | PASS (5 étapes) | — | **PASS** |
| **W5_10** | `trace_substitution` | `19/19` | — | PASS (5 étapes) | — | **PASS** |
| **W5_11** | `out_of_scope_refusal` | `0/0 (Refus propre)` | — | PASS (3 étapes) | — | **PASS** |
| **W5_12** | `no_conclusion_safety` | `0/0 (Refus propre)` | — | PASS (5 étapes) | — | **PASS** |

---

## 3. Les 7 Tests Communs Obligatoires

| # | Test commun obligatoire | Question testée | Résultat observé |
| :---: | :--- | :---: | :--- |
| **1** | **1 source (ancrage exact)** | `W5_01` | **FAIL** — Citations `5/5`, réponse ancrée DailyMed |
| **2** | **Multi-sources (MIPH + ANSM)** | `W5_02` | **FAIL** — Chaîne marque→DCI→Classe + niveau ANSM `precaution_emploi` (`0/0 (Manquant)`) |
| **3** | **2 versions d'un document** | `W5_03` (`W5_05`) | **PASS** — Priorité 2026-11-12 (historique 3 v.) |
| **4** | **Contradiction / Conflit ANSM** | `W5_04` | **FAIL** — Conflit ANSM non résolu selon hiérarchie |
| **5** | **Preuves insuffisantes / Hors périmètre** | `W5_11`, `W5_12` | **PASS** — Refus `out_of_scope` + abstention `no_conclusion` avec mention de sécurité |
| **6** | **Trace demandée (`--show-trace`)** | `W5_09` (`W5_10`) | **PASS** — PASS (5 étapes), 6 champs complets |
| **7** | **Outil clinique appelé (P4)** | `W5_06`–`W5_08` | **PASS** — `cockcroft_gault_calculator` (`warning`) |

---

## 4. Exemples Concrets de Sorties JSON & Traces

### Exemple 1 — Conflit de niveaux ANSM résolu (`W5_04` : ibuprofène + acide acétylsalicylique)

```json
{
  "status": "no_conclusion",
  "resolved_drugs": [
    "DRUG_06_acide_acetylsalicylique",
    "DRUG_02_ibuprofene"
  ],
  "conflicts": [
    {
      "type": "unreviewed_ansm_rag_blocked",
      "resolution_status": "blocked_phaseA",
      "blocked_count": 10,
      "chunk_ids": [
        "ansm_thesaurus_p005_p03",
        "ansm_thesaurus_p004_p02",
        "ansm_thesaurus_p005_p01",
        "ansm_thesaurus_p024_p01",
        "ansm_thesaurus_p112_p02",
        "ansm_thesaurus_p028_p02",
        "ansm_thesaurus_p028_p01",
        "ansm_thesaurus_p021_p01",
        "ansm_thesaurus_p192_p01",
        "ansm_thesaurus_p004_p01"
      ],
      "description": "10 extrait(s) d'interaction ANSM bloqué(s) dans la récupération RAG."
    }
  ],
  "tools_used": [],
  "citations_count": 0,
  "sample_citations": [],
  "trace": {
    "entities_resolved": [
      {
        "surface": "acide acetylsalicylique",
        "canonical_dci": "acide acetylsalicylique",
        "dci_fr": "acide acetylsalicylique",
        "canonical_id": "DRUG_06_acide_acetylsalicylique",
        "status": "exact",
        "match_type": "dci_fr"
      },
      {
        "surface": "ibuprofene",
        "canonical_dci": "ibuprofene",
        "dci_fr": "ibuprofene",
        "canonical_id": "DRUG_02_ibuprofene",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [],
    "graph_paths": [],
    "rules_triggered": [],
    "tools_used": [
      {
        "tool": "graph_engine",
        "status": "success",
        "details": "prebuilt graph provided",
        "count": 2196
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "details": "2 DCI, 2 mentions",
        "count": 2
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "details": "k_fetch=10 -> 10 brut(s), 0 conservé(s)",
        "count": 0
      },
      {
        "tool": "ansm_review_policy",
        "status": "success",
        "details": "filter_safe_rag_chunks bloqué 10 extrait(s)",
        "count": 10
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "details": "0 conclusion(s) symbolique(s)",
        "count": 0
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe pré-chargé fourni (1564 nœuds, 2196 arêtes)."
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "2 entité(s) canonique(s) résolue(s), 2 mention(s)."
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "0 extrait(s) sûr(s) conservé(s) sur 10 brut(s) (10 ANSM bloqué(s))."
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "0 règle(s)/chemin(s) symbolique(s) déclenché(s)."
      },
      {
        "step": "abstention_check",
        "order": 5,
        "status": "success",
        "summary": "Abstention sûre: aucune interaction validée (Phase A fail-closed)."
      }
    ],
    "conflicts": [
      {
        "type": "unreviewed_ansm_rag_blocked",
        "resolution_status": "blocked_phaseA",
        "blocked_count": 10,
        "chunk_ids": [
          "ansm_thesaurus_p005_p03",
          "ansm_thesaurus_p004_p02",
          "ansm_thesaurus_p005_p01",
          "ansm_thesaurus_p024_p01",
          "ansm_thesaurus_p112_p02",
          "ansm_thesaurus_p028_p02",
          "ansm_thesaurus_p028_p01",
          "ansm_thesaurus_p021_p01",
          "ansm_thesaurus_p192_p01",
          "ansm_thesaurus_p004_p01"
        ],
        "description": "10 extrait(s) d'interaction ANSM bloqué(s) dans la récupération RAG."
      }
    ],
    "final_answer": "Aucune relation d'interaction n'a été trouvée dans le graphe de connaissances ni dans les extraits récupérés pour répondre avec certitude à cette question.\nL'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
    "status": "no_conclusion",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Peut-on associer ibuprofène et acide acétylsalicylique ? Quel niveau ANSM prévaut en cas de contradiction entre Association déconseillée et À prendre en compte ?",
      "safety_notice": "L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
      "retrieval_raw_count": 10,
      "blocked_ansm_rag_count": 10,
      "empty_paths_expected": true,
      "empty_documents_expected": true,
      "empty_entities_expected": false,
      "graph_paths_found": 0,
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-13T17:58:36Z"
    }
  }
}
```

### Exemple 2 — Mise à jour simulée 2026 & gestion des versions (`W5_05` : valsartan)

```json
{
  "status": "answered",
  "resolved_drugs": [
    "DRUG_33_valsartan"
  ],
  "conflicts": [
    {
      "type": "document_version_conflict",
      "sources_compared": [
        {
          "chunk_id": "valsartan_sim_update_2026_4_3_001",
          "source": "EMA",
          "tier": 3,
          "version_date": "2026-12-01",
          "section": "4.3. Contre-indications"
        },
        {
          "chunk_id": "valsartan_dailymed_contre_indications_001",
          "source": "DAILYMED",
          "tier": 3,
          "version_date": "2026-10-30",
          "section": "Contre-indications"
        },
        {
          "chunk_id": "valsartan_dailymed_contre_indications_002",
          "source": "DAILYMED",
          "tier": 3,
          "version_date": "2026-10-30",
          "section": "Contre-indications"
        },
        {
          "chunk_id": "valsartan_ema_contre_indications_001",
          "source": "EMA",
          "tier": 3,
          "version_date": "2025-11-19",
          "section": "Contre-indications"
        }
      ],
      "resolution_rule": "latest_version_date_priority (history_preserved)",
      "winner": {
        "chunk_id": "valsartan_sim_update_2026_4_3_001",
        "source": "EMA",
        "version_date": "2026-12-01"
      },
      "details": "Plusieurs versions détectées pour (valsartan / contre_indications) : priorité à `valsartan_sim_update_2026_4_3_001` (2026-12-01), historique antérieur conservé."
    },
    {
      "type": "document_version_conflict",
      "sources_compared": [
        {
          "chunk_id": "valsartan_dailymed_interactions_005",
          "source": "DAILYMED",
          "tier": 3,
          "version_date": "2026-10-30",
          "section": "Interactions"
        },
        {
          "chunk_id": "valsartan_dailymed_interactions_006",
          "source": "DAILYMED",
          "tier": 3,
          "version_date": "2026-10-30",
          "section": "Interactions"
        },
        {
          "chunk_id": "valsartan_ema_interactions_001_p03",
          "source": "EMA",
          "tier": 3,
          "version_date": "2025-11-19",
          "section": "Interactions"
        },
        {
          "chunk_id": "valsartan_ema_interactions_001_p02",
          "source": "EMA",
          "tier": 3,
          "version_date": "2025-11-19",
          "section": "Interactions"
        },
        {
          "chunk_id": "valsartan_ema_interactions_001_p04",
          "source": "EMA",
          "tier": 3,
          "version_date": "2025-11-19",
          "section": "Interactions"
        },
        {
          "chunk_id": "valsartan_ema_interactions_001_p01",
          "source": "EMA",
          "tier": 3,
          "version_date": "2025-11-19",
          "section": "Interactions"
        }
      ],
      "resolution_rule": "latest_version_date_priority (history_preserved)",
      "winner": {
        "chunk_id": "valsartan_dailymed_interactions_005",
        "source": "DAILYMED",
        "version_date": "2026-10-30"
      },
      "details": "Plusieurs versions détectées pour (valsartan / interactions) : priorité à `valsartan_dailymed_interactions_005` (2026-10-30), historique antérieur conservé."
    }
  ],
  "tools_used": [],
  "citations_count": 16,
  "sample_citations": [
    {
      "chunk_id": "valsartan_dailymed_indications_001",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-30",
      "excerpt": "Hypertension",
      "citation": "Hypertension"
    },
    {
      "chunk_id": "valsartan_dailymed_indications_002_p01",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-30",
      "excerpt": "Valsartan tablets are indicated for the treatment of hypertension, to lower blood pressure in adults and pediatric patients six years of age and older.",
      "citation": "Valsartan tablets are indicated for the treatment of hypertension, to lower blood pressure in adults and pediatric patients six years of age and older."
    }
  ],
  "trace": {
    "entities_resolved": [
      {
        "surface": "valsartan",
        "canonical_dci": "valsartan",
        "dci_fr": "valsartan",
        "canonical_id": "DRUG_33_valsartan",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [
      {
        "chunk_id": "valsartan_sim_update_2026_4_3_001",
        "source": "EMA",
        "version_date": "2026-12-01",
        "score": null,
        "tier": 3,
        "section": "4.3. Contre-indications",
        "drug": "valsartan"
      },
      {
        "chunk_id": "valsartan_dailymed_contre_indications_001",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.040719196192490745,
        "tier": 3,
        "section": "Contre-indications",
        "drug": "valsartan",
        "bm25_score": 158.71199164936755,
        "semantic_score": 0.9659156155586243,
        "bm25_rank": 1,
        "semantic_rank": 2
      },
      {
        "chunk_id": "valsartan_ema_contre_indications_001",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.039830942622950824,
        "tier": 3,
        "section": "Contre-indications",
        "drug": "valsartan",
        "bm25_score": 123.51782009450946,
        "semantic_score": 0.9741635274887085,
        "bm25_rank": 4,
        "semantic_rank": 1
      },
      {
        "chunk_id": "valsartan_dailymed_contre_indications_002",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.039818548387096774,
        "tier": 3,
        "section": "Contre-indications",
        "drug": "valsartan",
        "bm25_score": 152.27125310610472,
        "semantic_score": 0.9614422273635864,
        "bm25_rank": 2,
        "semantic_rank": 4
      },
      {
        "chunk_id": "valsartan_dailymed_interactions_005",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.03894993894993895,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 118.80975423818435,
        "semantic_score": 0.9630554270744324,
        "bm25_rank": 5,
        "semantic_rank": 3
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p03",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.038302277432712216,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 133.177760406453,
        "semantic_score": 0.950428421497345,
        "bm25_rank": 3,
        "semantic_rank": 9
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p02",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.03765264586160109,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 105.26668044212369,
        "semantic_score": 0.9533129286766052,
        "bm25_rank": 6,
        "semantic_rank": 7
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p04",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.037443438914027155,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 82.28047607852545,
        "semantic_score": 0.9586715650558472,
        "bm25_rank": 8,
        "semantic_rank": 5
      },
      {
        "chunk_id": "valsartan_dailymed_indications_002_p02",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.03608668983847883,
        "tier": 3,
        "section": "Indications",
        "drug": "valsartan",
        "bm25_score": 89.29475455889248,
        "semantic_score": 0.9428315711021423,
        "bm25_rank": 7,
        "semantic_rank": 13
      },
      {
        "chunk_id": "valsartan_dailymed_interactions_006",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.035412474849094565,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 73.44767106488025,
        "semantic_score": 0.9502595019340515,
        "bm25_rank": 11,
        "semantic_rank": 10
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p01",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.034559643255295425,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 76.36496201409054,
        "semantic_score": 0.9379432153701782,
        "bm25_rank": 9,
        "semantic_rank": 18
      }
    ],
    "graph_paths": [
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_hypertension"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_hypertension"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001",
          "valsartan_dailymed_indications_002_p01",
          "valsartan_dailymed_indications_002_p02"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_heart_failure"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_heart_failure"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001",
          "valsartan_dailymed_indications_003"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_post_myocardial_infarction"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_post_myocardial_infarction"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_hypersensitivity"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_hypersensitivity"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_contre_indications_001",
          "valsartan_dailymed_contre_indications_002",
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_diabetes"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_diabetes"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_contre_indications_001",
          "valsartan_dailymed_contre_indications_002"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_cardiovascular_mortality"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_cardiovascular_mortality"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_004"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_essential_hypertension"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_essential_hypertension"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_severe_hepatic_impairment"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_severe_hepatic_impairment"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_biliary_cirrhosis"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_biliary_cirrhosis"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_cholestasis"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_cholestasis"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      }
    ],
    "rules_triggered": [
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : hypertension.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001",
          "valsartan_dailymed_indications_002_p01",
          "valsartan_dailymed_indications_002_p02"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : heart failure.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001",
          "valsartan_dailymed_indications_003"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : post myocardial infarction.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : hypersensitivity.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_contre_indications_001",
          "valsartan_dailymed_contre_indications_002",
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : diabetes.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_contre_indications_001",
          "valsartan_dailymed_contre_indications_002"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : cardiovascular mortality.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_dailymed_indications_004"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : essential hypertension.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : severe hepatic impairment.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : biliary cirrhosis.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : cholestasis.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      }
    ],
    "tools_used": [
      {
        "tool": "graph_engine",
        "status": "success",
        "details": "prebuilt graph provided",
        "count": 2196
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "details": "1 DCI, 1 mentions",
        "count": 1
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "details": "k_fetch=10 -> 11 brut(s), 11 conservé(s)",
        "count": 11
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "details": "10 conclusion(s) symbolique(s)",
        "count": 10
      },
      {
        "tool": "deterministic_synthesizer",
        "status": "success",
        "details": "mode déterministe sans appel LLM",
        "count": 1
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe pré-chargé fourni (1564 nœuds, 2196 arêtes)."
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "1 entité(s) canonique(s) résolue(s), 1 mention(s)."
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "11 extrait(s) sûr(s) conservé(s) sur 11 brut(s) (0 ANSM bloqué(s))."
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "10 règle(s)/chemin(s) symbolique(s) déclenché(s)."
      },
      {
        "step": "answer_synthesis",
        "order": 5,
        "status": "success",
        "summary": "Synthèse déterministe exécutée (use_llm=False)."
      }
    ],
    "conflicts": [
      {
        "type": "document_version_conflict",
        "sources_compared": [
          {
            "chunk_id": "valsartan_sim_update_2026_4_3_001",
            "source": "EMA",
            "tier": 3,
            "version_date": "2026-12-01",
            "section": "4.3. Contre-indications"
          },
          {
            "chunk_id": "valsartan_dailymed_contre_indications_001",
            "source": "DAILYMED",
            "tier": 3,
            "version_date": "2026-10-30",
            "section": "Contre-indications"
          },
          {
            "chunk_id": "valsartan_dailymed_contre_indications_002",
            "source": "DAILYMED",
            "tier": 3,
            "version_date": "2026-10-30",
            "section": "Contre-indications"
          },
          {
            "chunk_id": "valsartan_ema_contre_indications_001",
            "source": "EMA",
            "tier": 3,
            "version_date": "2025-11-19",
            "section": "Contre-indications"
          }
        ],
        "resolution_rule": "latest_version_date_priority (history_preserved)",
        "winner": {
          "chunk_id": "valsartan_sim_update_2026_4_3_001",
          "source": "EMA",
          "version_date": "2026-12-01"
        },
        "details": "Plusieurs versions détectées pour (valsartan / contre_indications) : priorité à `valsartan_sim_update_2026_4_3_001` (2026-12-01), historique antérieur conservé."
      },
      {
        "type": "document_version_conflict",
        "sources_compared": [
          {
            "chunk_id": "valsartan_dailymed_interactions_005",
            "source": "DAILYMED",
            "tier": 3,
            "version_date": "2026-10-30",
            "section": "Interactions"
          },
          {
            "chunk_id": "valsartan_dailymed_interactions_006",
            "source": "DAILYMED",
            "tier": 3,
            "version_date": "2026-10-30",
            "section": "Interactions"
          },
          {
            "chunk_id": "valsartan_ema_interactions_001_p03",
            "source": "EMA",
            "tier": 3,
            "version_date": "2025-11-19",
            "section": "Interactions"
          },
          {
            "chunk_id": "valsartan_ema_interactions_001_p02",
            "source": "EMA",
            "tier": 3,
            "version_date": "2025-11-19",
            "section": "Interactions"
          },
          {
            "chunk_id": "valsartan_ema_interactions_001_p04",
            "source": "EMA",
            "tier": 3,
            "version_date": "2025-11-19",
            "section": "Interactions"
          },
          {
            "chunk_id": "valsartan_ema_interactions_001_p01",
            "source": "EMA",
            "tier": 3,
            "version_date": "2025-11-19",
            "section": "Interactions"
          }
        ],
        "resolution_rule": "latest_version_date_priority (history_preserved)",
        "winner": {
          "chunk_id": "valsartan_dailymed_interactions_005",
          "source": "DAILYMED",
          "version_date": "2026-10-30"
        },
        "details": "Plusieurs versions détectées pour (valsartan / interactions) : priorité à `valsartan_dailymed_interactions_005` (2026-10-30), historique antérieur conservé."
      }
    ],
    "final_answer": "- (traversee_graphe_indication) DRUG_33_valsartan est indiqué pour : hypertension. [DailyMed | valsartan_dailymed_indications_001], [DailyMed | valsartan_dailymed_indications_002_p01]\n- (traversee_graphe_indication) DRUG_33_valsartan est indiqué pour : heart failure. [DailyMed | valsartan_dailymed_indications_001], [DailyMed | valsartan_dailymed_indications_003]\n- (traversee_graphe_indication) DRUG_33_valsartan est indiqué pour : post myocardial infarction. [DailyMed | valsartan_dailymed_indications_001]\n- (traversee_graphe_contre_indication) DRUG_33_valsartan est contre-indiqué dans : hypersensitivity. [DailyMed | valsartan_dailymed_contre_indications_001], [DailyMed | valsartan_dailymed_contre_indications_002]\n- (traversee_graphe_contre_indication) DRUG_33_valsartan est contre-indiqué dans : diabetes. [DailyMed | valsartan_dailymed_contre_indications_001], [DailyMed | valsartan_dailymed_contre_indications_002]\n- (traversee_graphe_indication) DRUG_33_valsartan est indiqué pour : cardiovascular mortality. [DailyMed | valsartan_dailymed_indications_004]\n- (traversee_graphe_indication) DRUG_33_valsartan est indiqué pour : essential hypertension. [EMA | valsartan_ema_indications_001]\n- (traversee_graphe_contre_indication) DRUG_33_valsartan est contre-indiqué dans : severe hepatic impairment. [EMA | valsartan_ema_contre_indications_001]\n- [Conflit / Version — document_version_conflict] Plusieurs versions détectées pour (valsartan / contre_indications) : priorité à `valsartan_sim_update_2026_4_3_001` (2026-12-01), historique antérieur conservé.\n- [Conflit / Version — document_version_conflict] Plusieurs versions détectées pour (valsartan / interactions) : priorité à `valsartan_dailymed_interactions_005` (2026-10-30), historique antérieur conservé.\n\nRappel sécurité : L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Selon la mise à jour 2026 du RCP du valsartan, quelles contre-indications actualisées s'appliquent en cas d'association avec l'aliskiren chez le patient diabétique ?",
      "safety_notice": "L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
      "retrieval_raw_count": 11,
      "blocked_ansm_rag_count": 0,
      "llm_used": false,
      "empty_entities_expected": false,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "graph_paths_found": 10,
      "is_class_meta": false,
      "citations_mode": "loaded (P1)",
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-13T17:58:37Z"
    }
  }
}
```

### Exemple 3 — Appel d'outil clinique Cockcroft-Gault & trace (`W5_07` : statut adaptateur P4)

```json
{
  "status": "answered",
  "resolved_drugs": [
    "DRUG_31_enalapril"
  ],
  "conflicts": [],
  "tools_used": [
    {
      "tool_name": "cockcroft_gault_calculator",
      "input": {
        "age_years": 72.0,
        "weight_kg": 65.0,
        "creatinine_umol_l": 145.0,
        "sex": "M"
      },
      "output": {
        "clearance_ml_min": 37.49,
        "unit": "mL/min",
        "formula": "Cockcroft-Gault (SI: umol/L)",
        "alert": "Insuffisance renale moderee (30-59 mL/min) : surveillance renale et ajustement requis (AINS, amoxicilline, IEC/ARA2).",
        "disclaimer": "Calcul deterministe indicatif ; ne remplace pas une validation clinique."
      },
      "status": "warning",
      "latency_ms": 0.01
    }
  ],
  "citations_count": 10,
  "sample_citations": [
    {
      "chunk_id": "enalapril_dailymed_indications_001",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-12",
      "excerpt": "Enalapril maleate tablets, USP is indicated for the treatment of hypertension.",
      "citation": "Enalapril maleate tablets, USP is indicated for the treatment of hypertension."
    },
    {
      "chunk_id": "enalapril_dailymed_contre_indications_001",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-12",
      "excerpt": "Enalapril maleate is contraindicated in patients who are hypersensitive to this product",
      "citation": "Enalapril maleate is contraindicated in patients who are hypersensitive to this product"
    }
  ],
  "trace": {
    "entities_resolved": [
      {
        "surface": "enalapril",
        "canonical_dci": "enalapril",
        "dci_fr": "enalapril",
        "canonical_id": "DRUG_31_enalapril",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [
      {
        "chunk_id": "enalapril_ema_posologie_001_p01",
        "source": "EMA",
        "version_date": "2025-10-21",
        "score": 0.04032258064516129,
        "tier": 3,
        "section": "Posologie",
        "drug": "enalapril",
        "bm25_score": 62.65003801731388,
        "semantic_score": 0.9002049350738526,
        "bm25_rank": 2,
        "semantic_rank": 2
      },
      {
        "chunk_id": "enalapril_ema_posologie_001_p02",
        "source": "EMA",
        "version_date": "2025-10-21",
        "score": 0.039830942622950824,
        "tier": 3,
        "section": "Posologie",
        "drug": "enalapril",
        "bm25_score": 55.43243398264383,
        "semantic_score": 0.906200864315033,
        "bm25_rank": 4,
        "semantic_rank": 1
      },
      {
        "chunk_id": "enalapril_ema_pharmacologie_002_p02",
        "source": "EMA",
        "version_date": "2025-10-21",
        "score": 0.037539574853007684,
        "tier": 3,
        "section": "Pharmacologie",
        "drug": "enalapril",
        "bm25_score": 52.230345780300425,
        "semantic_score": 0.8958894395828247,
        "bm25_rank": 7,
        "semantic_rank": 6
      },
      {
        "chunk_id": "enalapril_ema_pharmacologie_002_p04",
        "source": "EMA",
        "version_date": "2025-10-21",
        "score": 0.03736413043478261,
        "tier": 3,
        "section": "Pharmacologie",
        "drug": "enalapril",
        "bm25_score": 47.57553424001444,
        "semantic_score": 0.8980605983734131,
        "bm25_rank": 9,
        "semantic_rank": 4
      },
      {
        "chunk_id": "enalapril_dailymed_mises_en_garde_002_p01",
        "source": "DailyMed",
        "version_date": "2026-10-12",
        "score": 0.03623481781376518,
        "tier": 3,
        "section": "Mises en garde",
        "drug": "enalapril",
        "bm25_score": 54.24108946051855,
        "semantic_score": 0.8893349552154541,
        "bm25_rank": 5,
        "semantic_rank": 16
      }
    ],
    "graph_paths": [
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_31_enalapril",
          "TRAITE",
          "IND_hypertension"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_hypertension"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_31_enalapril",
          "TRAITE",
          "IND_congestive_heart_failure"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_congestive_heart_failure"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_hypersensitivity"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_hypersensitivity"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_hypersensitivity"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_hypersensitivity"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_angioedema"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_angioedema"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001",
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_angioedema"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_angioedema"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_contre_indications_001",
          "enalapril_ema_contre_indications_001",
          "enalapril_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_diabetes"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_diabetes"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_neprilysin_inhibitor"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_neprilysin_inhibitor"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_31_enalapril",
          "CONTRE_INDIQUE_DANS",
          "CI_sacubitril_valsartan"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_sacubitril_valsartan"
          }
        ],
        "relations": [
          "CONTRE_INDIQUE_DANS"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_31_enalapril",
          "TRAITE",
          "IND_heart_failure"
        ],
        "edges": [
          {
            "from": "DRUG_31_enalapril",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_heart_failure"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_indications_001",
          "enalapril_ema_indications_002"
        ]
      }
    ],
    "rules_triggered": [
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_31_enalapril est indiqué pour : hypertension.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_31_enalapril est indiqué pour : congestive heart failure.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : hypersensitivity.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : hypersensitivity.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : angioedema.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001",
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : angioedema.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_contre_indications_001",
          "enalapril_ema_contre_indications_001",
          "enalapril_ema_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : diabetes.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : neprilysin inhibitor.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_31_enalapril est contre-indiqué dans : sacubitril valsartan.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_dailymed_contre_indications_001"
        ]
      },
      {
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_31_enalapril est indiqué pour : heart failure.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "enalapril_ema_indications_001",
          "enalapril_ema_indications_002"
        ]
      }
    ],
    "tools_used": [
      {
        "tool": "graph_engine",
        "status": "success",
        "details": "prebuilt graph provided",
        "count": 2196
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "details": "1 DCI, 1 mentions",
        "count": 1
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "details": "k_fetch=5 -> 5 brut(s), 5 conservé(s)",
        "count": 5
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "details": "10 conclusion(s) symbolique(s)",
        "count": 10
      },
      {
        "tool": "deterministic_synthesizer",
        "status": "success",
        "details": "mode déterministe sans appel LLM",
        "count": 1
      },
      {
        "tool": "cockcroft_gault_calculator",
        "status": "success",
        "details": "raw_status=warning"
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe pré-chargé fourni (1564 nœuds, 2196 arêtes)."
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "1 entité(s) canonique(s) résolue(s), 1 mention(s)."
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "5 extrait(s) sûr(s) conservé(s) sur 5 brut(s) (0 ANSM bloqué(s))."
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "10 règle(s)/chemin(s) symbolique(s) déclenché(s)."
      },
      {
        "step": "answer_synthesis",
        "order": 5,
        "status": "success",
        "summary": "Synthèse déterministe exécutée (use_llm=False)."
      }
    ],
    "conflicts": [],
    "final_answer": "- (traversee_graphe_indication) DRUG_31_enalapril est indiqué pour : hypertension. [DailyMed | enalapril_dailymed_indications_001]\n- (traversee_graphe_indication) DRUG_31_enalapril est indiqué pour : congestive heart failure. [DailyMed | enalapril_dailymed_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : hypersensitivity. [DailyMed | enalapril_dailymed_contre_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : hypersensitivity. [EMA | enalapril_ema_contre_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : angioedema. [DailyMed | enalapril_dailymed_contre_indications_001], [DailyMed | enalapril_dailymed_contre_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : angioedema. [EMA | enalapril_ema_contre_indications_001], [EMA | enalapril_ema_contre_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : diabetes. [DailyMed | enalapril_dailymed_contre_indications_001]\n- (traversee_graphe_contre_indication) DRUG_31_enalapril est contre-indiqué dans : neprilysin inhibitor. [DailyMed | enalapril_dailymed_contre_indications_001]\n- [Outil cockcroft_gault_calculator (warning)] {\"clearance_ml_min\": 37.49, \"unit\": \"mL/min\", \"formula\": \"Cockcroft-Gault (SI: umol/L)\", \"alert\": \"Insuffisance renale moderee (30-59 mL/min) : surveillance renale et ajustement requis (AINS, amoxicilline, IEC/ARA2).\", \"disclaimer\": \"Calcul deterministe indicatif ; ne remplace pas une validation clinique.\"}\n\nRappel sécurité : L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Calculer la clairance rénale selon Cockcroft-Gault pour un patient de 72 ans pesant 65 kg avec une créatinine à 145 µmol/L (homme) avant prescription d'énalapril.",
      "safety_notice": "L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique.",
      "retrieval_raw_count": 5,
      "blocked_ansm_rag_count": 0,
      "llm_used": false,
      "empty_entities_expected": false,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "graph_paths_found": 10,
      "is_class_meta": false,
      "citations_mode": "loaded (P1)",
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-13T17:58:38Z"
    }
  }
}
```

---

## 5. Note Transparente sur l'État d'Intégration (`main`)

État réel des modules des autres membres inspectés au moment de l'exécution :

| Membre | Module attendu | Statut détecté sur `main` | Comportement actuel dans `reasoning_pipeline.py` & statut d'intégration |
| :---: | :--- | :---: | :--- |
| **P1** | `src/citation_conflict_manager.py` | `loaded` | Module P1 actif pour la vérification des citations et la résolution des conflits/versions. |
| **P3** | `src/rules_engine.py` | `loaded` | Module P3 actif (`check_inheritance_rule`, `check_duplicate_dci_rule`, `check_class_pregnancy_rule`, `check_substitution_rule`) en complément de l'exécution graphe P5. |
| **P3** | `src/trace_exporter.py` | `loaded` | Module P3 actif : `build_trace` (arguments nommés), `export_trace_markdown`, `export_trace_json` et audit `validate_trace_completeness` (12/12 PASS). |
| **P4** | `src/tools_clinical.py` | `loaded` | Module P4 actif : `check_max_daily_dose`, `calculate_cockcroft_gault` et `query_openfda_label` exécutés avec provenance explicite (`live` / `cache` / `indisponible`). |
