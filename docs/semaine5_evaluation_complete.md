# Évaluation Complète Semaine 5 — Intégration Neuro-Symbolique & 4 KPIs (P5)

**Jeu d'évaluation :** [`data/eval_week5.json`](../data/eval_week5.json) (**12 questions ciblées**)  
**Pipeline évalué :** [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py) + [`src/week5_adapters.py`](../src/week5_adapters.py) (`openai/gpt-oss-120b`, Groq)  

---

## 1. Tableau Exécutif des 4 KPIs (Mesures réelles)

| KPI | Indicateur | Score ($k/n$) | Pourcentage | Statut / Remarques réelles |
| :---: | :--- | :---: | :---: | :--- |
| **KPI 1** | **Validité des citations (Ancrage)** | **118 / 118** | **100.0 %** | 0 citation inventée ; chaque `chunk_id` vérifié contre `chunks.jsonl` / `ansm_entries.jsonl` |
| **KPI 2** | **Résolution conflits & versions** | **3 / 3** | **100.0 %** | Versions (`2026-11-12` > `2025-11-19`, mise à jour 2026) & hiérarchie ANSM stricte avec preuves conservées |
| **KPI 3** | **Complétude des traces (6 champs)** | **12 / 12** | **100.0 %** | `entities_resolved`, `documents_retrieved`, `graph_paths`, `rules_triggered`, `tools_used`, `steps` |
| **KPI 4** | **Succès des appels d'outils réels (P4)** | **0 / 3** | **0.0 %** | **`src/tools_clinical.py` (P4) non encore mergé sur `main`** — dégradation propre `unavailable` sur **3 / 3** appels |

---

## 2. Tableau Détaillé des 12 Questions (`W5_01` à `W5_12`)

| ID | Catégorie | Citations (`k/n`) | Conflits / Versions | Trace | Outil déclenché & Statut | Verdict |
| :---: | :--- | :---: | :--- | :---: | :--- | :---: |
| **W5_01** | `citation_single_source` | `5/5` | — | PASS (5 étapes) | — | **PASS** |
| **W5_02** | `citation_multi_source` | `10/10` | — | PASS (5 étapes) | — | **PASS** |
| **W5_03** | `version_conflict_real` | `12/12` | Priorité 2026-11-12 (historique 3 v.) | PASS (5 étapes) | — | **PASS** |
| **W5_04** | `ansm_level_conflict` | `16/16` | Hiérarchie ANSM : association_deconseillee > a_prendre_en_compte | PASS (5 étapes) | — | **PASS** |
| **W5_05** | `version_update_simulated_2026` | `18/18` | Mise à jour 2026-12-01 priorisée + historique conservé | PASS (5 étapes) | — | **PASS** |
| **W5_06** | `tool_max_daily_dose` | `7/7` | — | PASS (5 étapes) | `check_max_daily_dose` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_07** | `tool_cockcroft_gault` | `10/10` | — | PASS (5 étapes) | `cockcroft_gault` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_08** | `tool_openfda` | `15/15` | — | PASS (5 étapes) | `query_openfda` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_09** | `trace_multihop_pregnancy` | `6/6` | — | PASS (5 étapes) | — | **PASS** |
| **W5_10** | `trace_substitution` | `19/19` | — | PASS (5 étapes) | — | **PASS** |
| **W5_11** | `out_of_scope_refusal` | `0/0 (Refus propre)` | — | PASS (3 étapes) | — | **PASS** |
| **W5_12** | `no_conclusion_safety` | `0/0 (Refus propre)` | — | PASS (5 étapes) | — | **PASS** |

---

## 3. Les 7 Tests Communs Obligatoires

| # | Test commun obligatoire | Question testée | Résultat observé |
| :---: | :--- | :---: | :--- |
| **1** | **1 source (ancrage exact)** | `W5_01` | **PASS** — Citations `5/5`, réponse ancrée DailyMed |
| **2** | **Multi-sources (MIPH + ANSM)** | `W5_02` | **PASS** — Chaîne marque→DCI→Classe + niveau ANSM `precaution_emploi` (`10/10`) |
| **3** | **2 versions d'un document** | `W5_03` (`W5_05`) | **PASS** — Priorité 2026-11-12 (historique 3 v.) |
| **4** | **Contradiction / Conflit ANSM** | `W5_04` | **PASS** — Hiérarchie ANSM : association_deconseillee > a_prendre_en_compte |
| **5** | **Preuves insuffisantes / Hors périmètre** | `W5_11`, `W5_12` | **PASS** — Refus `out_of_scope` + abstention `no_conclusion` avec mention de sécurité |
| **6** | **Trace demandée (`--show-trace`)** | `W5_09` (`W5_10`) | **PASS** — PASS (5 étapes), 6 champs complets |
| **7** | **Outil clinique appelé (P4)** | `W5_06`–`W5_08` | **ATTENTE MERGE P4** — `cockcroft_gault` (`unavailable` — P4 non mergé) (`module_unavailable` propre en attendant `src/tools_clinical.py`) |

---

## 4. Exemples Concrets de Sorties JSON & Traces

### Exemple 1 — Conflit de niveaux ANSM résolu (`W5_04` : ibuprofène + acide acétylsalicylique)

```json
{
  "status": "answered",
  "resolved_drugs": [
    "DRUG_06_acide_acetylsalicylique",
    "DRUG_02_ibuprofene"
  ],
  "conflicts": [
    {
      "type": "ansm_interaction_level_conflict",
      "sources_compared": [
        {
          "niveau_ansm": "association_deconseillee",
          "rule": "regle_heritage_classe",
          "path": [
            "DRUG_06_acide_acetylsalicylique",
            "INTERAGIT_AVEC",
            "CLS_anti_inflammatoires_non_steroidiens",
            "MEMBRE_DE_INV",
            "DRUG_02_ibuprofene"
          ],
          "evidence": [
            "ansm_acide_acetylsalicylique_0004",
            "ansm_classe_anti_inflammatoires_non_steroidiens_0003"
          ]
        },
        {
          "niveau_ansm": "a_prendre_en_compte",
          "rule": "regle_heritage_classe",
          "path": [
            "DRUG_06_acide_acetylsalicylique",
            "INTERAGIT_AVEC",
            "CLS_anti_inflammatoires_non_steroidiens",
            "MEMBRE_DE_INV",
            "DRUG_02_ibuprofene"
          ],
          "evidence": [
            "ansm_acide_acetylsalicylique_0004",
            "ansm_classe_anti_inflammatoires_non_steroidiens_0003"
          ]
        },
        {
          "niveau_ansm": "a_prendre_en_compte",
          "rule": "regle_heritage_classe",
          "path": [
            "DRUG_06_acide_acetylsalicylique",
            "MEMBRE_DE",
            "CLS_antiagregants_plaquettaires",
            "INTERAGIT_AVEC",
            "CLS_anti_inflammatoires_non_steroidiens",
            "MEMBRE_DE_INV",
            "DRUG_02_ibuprofene"
          ],
          "evidence": [
            "ansm_classe_antiagregants_plaquettaires_0001",
            "ansm_classe_anti_inflammatoires_non_steroidiens_0005"
          ]
        }
      ],
      "resolution_rule": "ansm_strict_hierarchy (contre_indication > association_deconseillee > precaution_emploi > a_prendre_en_compte)",
      "winner": "association_deconseillee",
      "details": "Niveaux ANSM concurrents détectés (association_deconseillee, a_prendre_en_compte) — niveau retenu par hiérarchie stricte : association_deconseillee; preuves des deux côtés conservées."
    }
  ],
  "tools_used": [],
  "citations_count": 16,
  "sample_citations": [
    {
      "chunk_id": "ansm_acide_acetylsalicylique_0004",
      "source": "ANSM",
      "tier": 3,
      "version_date": "2024-06-07",
      "excerpt": "Association déconseillée avec :\n- des doses anti-inflammatoires d'acide acétylsalicylique (>=1g par prise\net/ou >=3g par jour)\n- des doses antalgiques ou antipyrétiques (>=500 mg par prise et/ou\n<3g par jour)",
      "citation": "Association déconseillée avec :\n- des doses anti-inflammatoires d'acide acétylsalicylique (>=1g par prise\net/ou >=3g par jour)\n- des doses antalgiques ou antipyrétiques (>=500 mg par prise et/ou\n<3g par jour)"
    },
    {
      "chunk_id": "ansm_classe_anti_inflammatoires_non_steroidiens_0003",
      "source": "ANSM",
      "tier": 3,
      "version_date": "2024-06-07",
      "excerpt": "Association déconseillée avec :\n- des doses anti-inflammatoires d'acide acétylsalicylique (>=1g par prise\net/ou >=3g par jour)\n- des doses antalgiques ou antipyrétiques (>=500 mg par prise et/ou\n<3g par jour)",
      "citation": "Association déconseillée avec :\n- des doses anti-inflammatoires d'acide acétylsalicylique (>=1g par prise\net/ou >=3g par jour)\n- des doses antalgiques ou antipyrétiques (>=500 mg par prise et/ou\n<3g par jour)"
    }
  ],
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
    "documents_retrieved": [
      {
        "chunk_id": "ansm_thesaurus_p005_p03",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.040066564260112646,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 75.94210359238674,
        "semantic_score": 0.9596110227704048,
        "bm25_rank": 2,
        "semantic_rank": 3
      },
      {
        "chunk_id": "ansm_thesaurus_p004_p02",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.03836287313432836,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 74.89141698430433,
        "semantic_score": 0.9523137974739074,
        "bm25_rank": 4,
        "semantic_rank": 7
      },
      {
        "chunk_id": "ansm_thesaurus_p005_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.037520203186331105,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 65.52759901976812,
        "semantic_score": 0.9625829774141311,
        "bm25_rank": 11,
        "semantic_rank": 1
      },
      {
        "chunk_id": "ansm_thesaurus_p024_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.03736413043478261,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 66.72489906194025,
        "semantic_score": 0.9589841532707214,
        "bm25_rank": 9,
        "semantic_rank": 4
      },
      {
        "chunk_id": "ansm_thesaurus_p112_p02",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.03634453781512605,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 67.17675110722435,
        "semantic_score": 0.9507804232835769,
        "bm25_rank": 8,
        "semantic_rank": 10
      },
      {
        "chunk_id": "ansm_thesaurus_p028_p02",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.03365384615384615,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 64.68468727337314,
        "semantic_score": 0.9471860098838806,
        "bm25_rank": 12,
        "semantic_rank": 18
      },
      {
        "chunk_id": "ansm_thesaurus_p028_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.033479960899315736,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 67.50024100784172,
        "semantic_score": 0.9441450107097625,
        "bm25_rank": 6,
        "semantic_rank": 33
      },
      {
        "chunk_id": "ansm_thesaurus_p021_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.03142857142857143,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 66.10991809425319,
        "semantic_score": 0.9432432520389556,
        "bm25_rank": 10,
        "semantic_rank": 40
      },
      {
        "chunk_id": "ansm_thesaurus_p192_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.030572289156626506,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 57.793930514463646,
        "semantic_score": 0.9467652010917663,
        "bm25_rank": 23,
        "semantic_rank": 20
      },
      {
        "chunk_id": "ansm_thesaurus_p004_p01",
        "source": "ANSM",
        "version_date": "2024-06-07",
        "score": 0.029757085020242914,
        "tier": 3,
        "section": "Interactions",
        "drug": "thesaurus_ansm",
        "bm25_score": 61.16704683113511,
        "semantic_score": 0.9436519014835357,
        "bm25_rank": 18,
        "semantic_rank": 35
      }
    ],
    "graph_paths": [
      {
        "rule": "regle_heritage_classe",
        "path": [
          "DRUG_06_acide_acetylsalicylique",
          "INTERAGIT_AVEC",
          "CLS_anti_inflammatoires_non_steroidiens",
          "MEMBRE_DE_INV",
          "DRUG_02_ibuprofene"
        ],
        "edges": [
          {
            "from": "DRUG_06_acide_acetylsalicylique",
            "relation": "INTERAGIT_AVEC",
            "canonical_relation": "INTERAGIT_AVEC",
            "to": "CLS_anti_inflammatoires_non_steroidiens"
          },
          {
            "from": "CLS_anti_inflammatoires_non_steroidiens",
            "relation": "MEMBRE_DE_INV",
            "canonical_relation": "MEMBRE_DE",
            "to": "DRUG_02_ibuprofene"
          }
        ],
        "relations": [
          "INTERAGIT_AVEC",
          "MEMBRE_DE"
        ],
        "niveau_ansm": "association_deconseillee",
        "evidence_chunk_ids": [
          "ansm_acide_acetylsalicylique_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0003",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      },
      {
        "rule": "regle_heritage_classe",
        "path": [
          "DRUG_06_acide_acetylsalicylique",
          "INTERAGIT_AVEC",
          "CLS_anti_inflammatoires_non_steroidiens",
          "MEMBRE_DE_INV",
          "DRUG_02_ibuprofene"
        ],
        "edges": [
          {
            "from": "DRUG_06_acide_acetylsalicylique",
            "relation": "INTERAGIT_AVEC",
            "canonical_relation": "INTERAGIT_AVEC",
            "to": "CLS_anti_inflammatoires_non_steroidiens"
          },
          {
            "from": "CLS_anti_inflammatoires_non_steroidiens",
            "relation": "MEMBRE_DE_INV",
            "canonical_relation": "MEMBRE_DE",
            "to": "DRUG_02_ibuprofene"
          }
        ],
        "relations": [
          "INTERAGIT_AVEC",
          "MEMBRE_DE"
        ],
        "niveau_ansm": "a_prendre_en_compte",
        "evidence_chunk_ids": [
          "ansm_acide_acetylsalicylique_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0003",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      },
      {
        "rule": "regle_heritage_classe",
        "path": [
          "DRUG_06_acide_acetylsalicylique",
          "MEMBRE_DE",
          "CLS_antiagregants_plaquettaires",
          "INTERAGIT_AVEC",
          "CLS_anti_inflammatoires_non_steroidiens",
          "MEMBRE_DE_INV",
          "DRUG_02_ibuprofene"
        ],
        "edges": [
          {
            "from": "DRUG_06_acide_acetylsalicylique",
            "relation": "MEMBRE_DE",
            "canonical_relation": "MEMBRE_DE",
            "to": "CLS_antiagregants_plaquettaires"
          },
          {
            "from": "CLS_antiagregants_plaquettaires",
            "relation": "INTERAGIT_AVEC",
            "canonical_relation": "INTERAGIT_AVEC",
            "to": "CLS_anti_inflammatoires_non_steroidiens"
          },
          {
            "from": "CLS_anti_inflammatoires_non_steroidiens",
            "relation": "MEMBRE_DE_INV",
            "canonical_relation": "MEMBRE_DE",
            "to": "DRUG_02_ibuprofene"
          }
        ],
        "relations": [
          "MEMBRE_DE",
          "INTERAGIT_AVEC"
        ],
        "niveau_ansm": "a_prendre_en_compte",
        "evidence_chunk_ids": [
          "ansm_classe_antiagregants_plaquettaires_0001",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0005",
          "ansm_classe_antiagregants_plaquettaires_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      }
    ],
    "rules_triggered": [
      {
        "rule": "regle_heritage_classe",
        "conclusion": "Interaction héritée par classe : DRUG_02_ibuprofene appartient à CLS_anti_inflammatoires_non_steroidiens, qui interagit avec DRUG_06_acide_acetylsalicylique (niveau ANSM : association_deconseillee).",
        "niveau_ansm": "association_deconseillee",
        "evidence_chunk_ids": [
          "ansm_acide_acetylsalicylique_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0003",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      },
      {
        "rule": "regle_heritage_classe",
        "conclusion": "Interaction héritée par classe : DRUG_02_ibuprofene appartient à CLS_anti_inflammatoires_non_steroidiens, qui interagit avec DRUG_06_acide_acetylsalicylique (niveau ANSM : a_prendre_en_compte).",
        "niveau_ansm": "a_prendre_en_compte",
        "evidence_chunk_ids": [
          "ansm_acide_acetylsalicylique_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0003",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      },
      {
        "rule": "regle_heritage_classe",
        "conclusion": "Interaction multi-sauts héritée entre classes : DRUG_06_acide_acetylsalicylique (CLS_antiagregants_plaquettaires) et DRUG_02_ibuprofene (CLS_anti_inflammatoires_non_steroidiens) — niveau ANSM : a_prendre_en_compte.",
        "niveau_ansm": "a_prendre_en_compte",
        "evidence_chunk_ids": [
          "ansm_classe_antiagregants_plaquettaires_0001",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0005",
          "ansm_classe_antiagregants_plaquettaires_0004",
          "ansm_classe_anti_inflammatoires_non_steroidiens_0001"
        ]
      }
    ],
    "tools_used": [
      {
        "tool": "graph_engine",
        "status": "success"
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "count": 2
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "count": 10
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "count": 3
      },
      {
        "tool": "groq_llm:openai/gpt-oss-120b",
        "status": "success",
        "count": 1
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe fourni (1636 noeuds, 2315 arêtes)"
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "drug_ids=['DRUG_06_acide_acetylsalicylique', 'DRUG_02_ibuprofene'], ambiguous=False"
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "10 extraits récupérés (extra_chunks=0)"
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "3 conclusion(s) symbolique(s)"
      },
      {
        "step": "answer_synthesis",
        "order": 5,
        "status": "success",
        "summary": "Synthèse LLM (openai/gpt-oss-120b)"
      }
    ],
    "conflicts": [
      {
        "type": "ansm_interaction_level_conflict",
        "sources_compared": [
          {
            "niveau_ansm": "association_deconseillee",
            "rule": "regle_heritage_classe",
            "path": [
              "DRUG_06_acide_acetylsalicylique",
              "INTERAGIT_AVEC",
              "CLS_anti_inflammatoires_non_steroidiens",
              "MEMBRE_DE_INV",
              "DRUG_02_ibuprofene"
            ],
            "evidence": [
              "ansm_acide_acetylsalicylique_0004",
              "ansm_classe_anti_inflammatoires_non_steroidiens_0003"
            ]
          },
          {
            "niveau_ansm": "a_prendre_en_compte",
            "rule": "regle_heritage_classe",
            "path": [
              "DRUG_06_acide_acetylsalicylique",
              "INTERAGIT_AVEC",
              "CLS_anti_inflammatoires_non_steroidiens",
              "MEMBRE_DE_INV",
              "DRUG_02_ibuprofene"
            ],
            "evidence": [
              "ansm_acide_acetylsalicylique_0004",
              "ansm_classe_anti_inflammatoires_non_steroidiens_0003"
            ]
          },
          {
            "niveau_ansm": "a_prendre_en_compte",
            "rule": "regle_heritage_classe",
            "path": [
              "DRUG_06_acide_acetylsalicylique",
              "MEMBRE_DE",
              "CLS_antiagregants_plaquettaires",
              "INTERAGIT_AVEC",
              "CLS_anti_inflammatoires_non_steroidiens",
              "MEMBRE_DE_INV",
              "DRUG_02_ibuprofene"
            ],
            "evidence": [
              "ansm_classe_antiagregants_plaquettaires_0001",
              "ansm_classe_anti_inflammatoires_non_steroidiens_0005"
            ]
          }
        ],
        "resolution_rule": "ansm_strict_hierarchy (contre_indication > association_deconseillee > precaution_emploi > a_prendre_en_compte)",
        "winner": "association_deconseillee",
        "details": "Niveaux ANSM concurrents détectés (association_deconseillee, a_prendre_en_compte) — niveau retenu par hiérarchie stricte : association_deconseillee; preuves des deux côtés conservées."
      }
    ],
    "final_answer": "**Oui, l’association ibuprofène / acide acétylsalicylique est **déconseillée**.**  \n\nDans le graphe de connaissances, deux niveaux d’interaction ont été obtenus :\n\n| Niveau détecté | Source(s) |\n|----------------|-----------|\n| **association déconseillée** | `ansm_acide_acetylsalicylique_0004` – ANSM : « Association déconseillée avec : … doses anti‑inflammatoires d’acide acétylsalicylique (≥ 1 g/prise ou ≥ 3 g/jour) » ; `ansm_classe_anti_inflammatoires_non_steroidiens_0003` – ANSM : même texte appliqué à la classe des anti‑inflammatoires non stéroïdiens [ANSM | ansm_acide_acetylsalicylique_0004][ANSM | ansm_classe_anti_inflammatoires_non_steroidiens_0003] |\n| a prendre en compte | `ansm_acide_acetylsalicylique_0004` – ANSM : « A prendre en compte avec : … doses anti‑agrégantes (50 mg–375 mg/j) » ; `ansm_classe_anti_inflammatoires_non_steroidiens_0003` – ANSM : même texte [ANSM | ansm_acide_acetylsalicylique_0004][ANSM | ansm_classe_anti_inflammatoires_non_steroidiens_0003] |\n\nLe moteur de raisonnement a détecté ce conflit de niveaux et l’a résolu selon la **règle de hiérarchie stricte de l’ANSM** :\n\n> *contre‑indication > association déconseillée > précaution d’emploi > à prendre en compte*  \n\nAinsi, le niveau **« association déconseillée »** ( `association_deconseillee` ) l’emporte sur le niveau « à prendre en compte » ( `a_prendre_en_compte` ). Cette résolution est explicitement indiquée dans le tableau des conflits résolus :\n\n> « Niveaux ANSM concurrents détectés (association_deconseillee, a_prendre_en_compte) — niveau retenu par hiérarchie stricte : **association_deconseillee** » [conflict resolution].\n\n### Conclusion pratique\n- **Ne pas associer** ibuprofène et acide acétylsalicylique, surtout à des doses anti‑inflammatoires (≥ 1 g d’aspirine ou ≥ 500 mg d’ibuprofène par prise).  \n- Si l’association devait être inévitable, elle doit être envisagée **uniquement** dans le cadre d’une surveillance très stricte et d’une justification médicale forte, en tenant compte du risque accru d’ulcération gastro‑intestinale et d’hémorragie.\n\n> **Avertissement :** l’absence d’une interaction dans le graphe ne signifie jamais l’absence de risque clinique. Toute décision doit être confirmée par le clinicien au regard du contexte patient.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Peut-on associer ibuprofène et acide acétylsalicylique ? Quel niveau ANSM prévaut en cas de contradiction entre Association déconseillée et À prendre en compte ?",
      "retrieval_raw_count": 10,
      "graph_paths_found": 3,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "citations_mode": "adapter_fallback (P1 non mergé)",
      "integration_status": {
        "P1_citation_conflict_manager": "module_unavailable",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "module_unavailable"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-09T22:53:28Z"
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
          "source": "DailyMed",
          "tier": 3,
          "version_date": "2026-10-30",
          "section": "Contre-indications"
        },
        {
          "chunk_id": "valsartan_dailymed_contre_indications_002",
          "source": "DailyMed",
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
          "source": "DailyMed",
          "tier": 3,
          "version_date": "2026-10-30",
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
          "chunk_id": "valsartan_ema_interactions_001_p03",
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
        "source": "DailyMed",
        "version_date": "2026-10-30"
      },
      "details": "Plusieurs versions détectées pour (valsartan / interactions) : priorité à `valsartan_dailymed_interactions_005` (2026-10-30), historique antérieur conservé."
    }
  ],
  "tools_used": [],
  "citations_count": 18,
  "sample_citations": [
    {
      "chunk_id": "valsartan_dailymed_contre_indications_001",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-30",
      "excerpt": "Known hypersensitivity to any component.",
      "citation": "Known hypersensitivity to any component."
    },
    {
      "chunk_id": "valsartan_dailymed_contre_indications_002",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-30",
      "excerpt": "Do not use in patients with known hypersensitivity to any component.",
      "citation": "Do not use in patients with known hypersensitivity to any component."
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
        "semantic_score": 1.0459156900644302,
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
        "semantic_score": 1.0541635423898696,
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
        "semantic_score": 1.0414422422647476,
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
        "semantic_score": 1.0430555313825607,
        "bm25_rank": 5,
        "semantic_rank": 3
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
        "semantic_score": 1.0333129584789276,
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
        "semantic_score": 1.0386715799570083,
        "bm25_rank": 8,
        "semantic_rank": 5
      },
      {
        "chunk_id": "valsartan_dailymed_etudes_cliniques_003_p01",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.030032467532467532,
        "tier": 3,
        "section": "Études cliniques",
        "drug": "valsartan",
        "bm25_score": 52.7330158455385,
        "semantic_score": 0.9548533511161804,
        "bm25_rank": 28,
        "semantic_rank": 17
      },
      {
        "chunk_id": "enalapril_ema_contre_indications_001",
        "source": "EMA",
        "version_date": "2025-10-21",
        "score": 0.027968176254589965,
        "tier": 3,
        "section": "Contre-indications",
        "drug": "enalapril",
        "bm25_score": 55.85781108976554,
        "semantic_score": 0.9222808498144149,
        "bm25_rank": 26,
        "semantic_rank": 35
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p03",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.023809523809523808,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan",
        "bm25_score": 133.177760406453,
        "bm25_rank": 3
      },
      {
        "chunk_id": "valsartan_dailymed_indications_002_p02",
        "source": "DailyMed",
        "version_date": "2026-10-30",
        "score": 0.022388059701492536,
        "tier": 3,
        "section": "Indications",
        "drug": "valsartan",
        "bm25_score": 89.29475455889248,
        "bm25_rank": 7
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p01",
        "source": "EMA",
        "version_date": "2025-11-19",
        "score": 0.0,
        "tier": 3,
        "section": "Interactions",
        "drug": "valsartan"
      }
    ],
    "graph_paths": [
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
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "path": [
          "DRUG_33_valsartan",
          "CONTRE_INDIQUE_DANS",
          "CI_diabetes_mellitus"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "CONTRE_INDIQUE_DANS",
            "canonical_relation": "CONTRE_INDIQUE_DANS",
            "to": "CI_diabetes_mellitus"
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
        "rule": "traversee_graphe_indication",
        "path": [
          "DRUG_33_valsartan",
          "TRAITE",
          "IND_high_blood_pressure"
        ],
        "edges": [
          {
            "from": "DRUG_33_valsartan",
            "relation": "TRAITE",
            "canonical_relation": "TRAITE",
            "to": "IND_high_blood_pressure"
          }
        ],
        "relations": [
          "TRAITE"
        ],
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_indications_002"
        ]
      }
    ],
    "rules_triggered": [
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
      },
      {
        "rule": "traversee_graphe_contre_indication",
        "conclusion": "DRUG_33_valsartan est contre-indiqué dans : diabetes mellitus.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_contre_indications_001"
        ]
      },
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
        "rule": "traversee_graphe_indication",
        "conclusion": "DRUG_33_valsartan est indiqué pour : high blood pressure.",
        "niveau_ansm": null,
        "evidence_chunk_ids": [
          "valsartan_ema_indications_002"
        ]
      }
    ],
    "tools_used": [
      {
        "tool": "graph_engine",
        "status": "success"
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "count": 1
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "count": 12
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "count": 12
      },
      {
        "tool": "groq_llm:openai/gpt-oss-120b",
        "status": "success",
        "count": 1
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe fourni (1636 noeuds, 2315 arêtes)"
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "drug_ids=['DRUG_33_valsartan'], ambiguous=False"
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "12 extraits récupérés (extra_chunks=1)"
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "12 conclusion(s) symbolique(s)"
      },
      {
        "step": "answer_synthesis",
        "order": 5,
        "status": "success",
        "summary": "Synthèse LLM (openai/gpt-oss-120b)"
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
            "source": "DailyMed",
            "tier": 3,
            "version_date": "2026-10-30",
            "section": "Contre-indications"
          },
          {
            "chunk_id": "valsartan_dailymed_contre_indications_002",
            "source": "DailyMed",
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
            "source": "DailyMed",
            "tier": 3,
            "version_date": "2026-10-30",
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
            "chunk_id": "valsartan_ema_interactions_001_p03",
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
          "source": "DailyMed",
          "version_date": "2026-10-30"
        },
        "details": "Plusieurs versions détectées pour (valsartan / interactions) : priorité à `valsartan_dailymed_interactions_005` (2026-10-30), historique antérieur conservé."
      }
    ],
    "final_answer": "**Contre‑indication mise à jour (2026 RCP valsartan)**  \n\n- **L’association concomitante de valsartan avec tout médicament contenant de l’aliskirène est formellement contre‑indiquée chez les patients présentant un diabète sucré** (et, de façon similaire, chez ceux qui ont une insuffisance rénale avec DFG < 60 mL/min/1,73 m²).  \n\nCette nouvelle mention provient de la mise à jour du RCP publiée en décembre 2026 [EMA | valsartan_sim_update_2026_4_3_001] :\n\n> “L'association concomitante de valsartan avec des médicaments contenant de l'aliskiren est formellement contre‑indiquée chez les patients présentant un diabète sucré ou une insuffisance rénale (DFG < 60 mL/min/1,73 m²).”\n\n**En pratique clinique**  \n- Chez un patient diabétique, la prescription simultanée de valsartan et d’aliskirène doit être **évité** ; il s’agit d’une **contre‑indication absolue**.  \n- Cette contre‑indication s’ajoute aux autres déjà connues (hypersensibilité, insuffisance hépatique sévère, cholestase, etc.), mais le point crucial pour le diabète est la **formulation explicite de la contre‑indication** dans la version la plus récente du RCP.\n\n> *Note de sécurité* : l’absence d’une relation dans le graphe de connaissances Pharmeazor ne signifie jamais l’absence de risque clinique. Dans ce cas précis, le risque est clairement identifié et classé comme contre‑indication.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Selon la mise à jour 2026 du RCP du valsartan, quelles contre-indications actualisées s'appliquent en cas d'association avec l'aliskiren chez le patient diabétique ?",
      "retrieval_raw_count": 12,
      "graph_paths_found": 12,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "citations_mode": "adapter_fallback (P1 non mergé)",
      "integration_status": {
        "P1_citation_conflict_manager": "module_unavailable",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "module_unavailable"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-09T22:53:29Z"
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
      "tool_name": "cockcroft_gault",
      "input": {
        "age": 72,
        "weight_kg": 65.0,
        "creatinine": 145.0,
        "creatinine_unit": "umol/l",
        "sex": "M",
        "drugs": [
          "DRUG_31_enalapril"
        ]
      },
      "output": {
        "status": "module_unavailable",
        "detail": "Module P4 src/tools_clinical.py non encore mergé sur main."
      },
      "status": "unavailable",
      "latency_ms": 0.0
    }
  ],
  "citations_count": 10,
  "sample_citations": [
    {
      "chunk_id": "enalapril_dailymed_contre_indications_001",
      "source": "DailyMed",
      "tier": 3,
      "version_date": "2026-10-12",
      "excerpt": "Enalapril maleate is contraindicated in patients who are hypersensitive to this product",
      "citation": "Enalapril maleate is contraindicated in patients who are hypersensitive to this product"
    },
    {
      "chunk_id": "enalapril_ema_contre_indications_001",
      "source": "EMA",
      "tier": 3,
      "version_date": "2025-10-21",
      "excerpt": "Hypersensitivity to the active substance or to any of the excipients listed in section 6.1 or any other angiotensin converting enzyme inhibitor (ACEi).",
      "citation": "Hypersensitivity to the active substance or to any of the excipients listed in section 6.1 or any other angiotensin converting enzyme inhibitor (ACEi)."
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
        "semantic_score": 0.9802049946784973,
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
        "semantic_score": 0.9862008345127106,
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
        "semantic_score": 0.9758894097805023,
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
        "semantic_score": 0.978060672879219,
        "bm25_rank": 9,
        "semantic_rank": 4
      },
      {
        "chunk_id": "enalapril_dailymed_mises_en_garde_002_p01",
        "source": "DailyMed",
        "version_date": "2026-10-12",
        "score": 0.036410256410256414,
        "tier": 3,
        "section": "Mises en garde",
        "drug": "enalapril",
        "bm25_score": 54.24108946051855,
        "semantic_score": 0.9693349850177765,
        "bm25_rank": 5,
        "semantic_rank": 15
      }
    ],
    "graph_paths": [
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
        "status": "success"
      },
      {
        "tool": "drug_resolver",
        "status": "success",
        "count": 1
      },
      {
        "tool": "hybrid_search_v2",
        "status": "success",
        "count": 5
      },
      {
        "tool": "symbolic_rules_adapter",
        "status": "success",
        "count": 9
      },
      {
        "tool": "groq_llm:openai/gpt-oss-120b",
        "status": "success",
        "count": 1
      },
      {
        "tool": "cockcroft_gault",
        "status": "skipped",
        "details": "raw_status=unavailable"
      }
    ],
    "steps": [
      {
        "step": "graph_load",
        "order": 1,
        "status": "success",
        "summary": "Graphe fourni (1636 noeuds, 2315 arêtes)"
      },
      {
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": "drug_ids=['DRUG_31_enalapril'], ambiguous=False"
      },
      {
        "step": "retrieval",
        "order": 3,
        "status": "success",
        "summary": "5 extraits récupérés (extra_chunks=0)"
      },
      {
        "step": "graph_reasoning",
        "order": 4,
        "status": "success",
        "summary": "9 conclusion(s) symbolique(s)"
      },
      {
        "step": "answer_synthesis",
        "order": 5,
        "status": "success",
        "summary": "Synthèse LLM (openai/gpt-oss-120b)"
      }
    ],
    "conflicts": [],
    "final_answer": "**Calcul de la clairance rénale (Cockcroft‑Gault)**  \n\nFormule (homme) :  \n\n\\[\n\\text{CrCl (mL/min)} = \\frac{(140 - \\text{âge}) \\times \\text{poids (kg)}}{72 \\times \\text{Créatinine (mg/dL)}}\n\\]\n\n1. **Conversion de la créatinine**  \n   - 1 mg/dL = 88,4 µmol/L  \n   - Créatinine = 145 µmol/L ÷ 88,4 ≈ 1,64 mg/dL  \n\n2. **Application de la formule**  \n\n\\[\n\\begin{aligned}\n\\text{Numerateur} &= (140 - 72) \\times 65 = 68 \\times 65 = 4 420 \\\\\n\\text{Denominateur} &= 72 \\times 1,64 = 118,1 \\\\\n\\text{CrCl} &= \\frac{4 420}{118,1} \\approx 37,4 \\text{ mL/min}\n\\end{aligned}\n\\]\n\n**Résultat** : la clairance rénale estimée est d’environ **37 – 38 mL/min**.\n\n---\n\n### Points d’attention cliniques\n\n- **Enalapril** est contre‑indiqué en cas d’hypersensibilité, d’antécédents d’angioedème ou de combinaison avec un inhibiteur de néprilysine ; ces contre‑indications sont documentées dans les sources suivantes : DailyMed [enalapril_dailymed_contre_indications_001] et EMA [enalapril_ema_contre_indications_001].\n- Une **clairance ≤ 30 mL/min** constitue généralement une insuffisance rénale sévère et nécessite un ajustement de dose ou une surveillance renforcée. Avec une CrCl ≈ 38 mL/min, le patient se situe dans la catégorie « insuffisance rénale modérée », ce qui implique :\n  - Surveillance de la fonction rénale (créatinine sérique, débit de filtration) après initiation du traitement.\n  - Vigilance quant aux effets indésirables (hyperkaliémie, aggravation de l’insuffisance rénale) décrits dans les mises en garde de DailyMed [enalapril_dailymed_mises_en_garde_002_p01].\n\n---\n\n**Avertissement** : l’absence d’une interaction ou d’une contre‑indication dans le graphe de connaissances Pharmeazor ne signifie jamais qu’il n’existe aucun risque clinique. Une évaluation complète du patient (comorbidités, autres traitements, état hémodynamique) reste indispensable avant de prescrire l’énalapril.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Calculer la clairance rénale selon Cockcroft-Gault pour un patient de 72 ans pesant 65 kg avec une créatinine à 145 µmol/L (homme) avant prescription d'énalapril.",
      "retrieval_raw_count": 5,
      "graph_paths_found": 9,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "citations_mode": "adapter_fallback (P1 non mergé)",
      "integration_status": {
        "P1_citation_conflict_manager": "module_unavailable",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "module_unavailable"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-09T22:53:31Z"
    }
  }
}
```

---

## 5. Note Transparente sur l'État d'Intégration (`main`)

État réel des modules des autres membres inspectés au moment de l'exécution :

| Membre | Module attendu | Statut détecté sur `main` | Comportement actuel dans `reasoning_pipeline.py` & statut d'intégration |
| :---: | :--- | :---: | :--- |
| **P1** | `src/citation_conflict_manager.py` | `module_unavailable` | Adaptateur P5 actif (vérification `chunks.jsonl`/`ansm_entries.jsonl`, priorité `version_date`, hiérarchie ANSM). Délégation automatique à P1 dès le merge. |
| **P3** | `src/rules_engine.py` | `loaded` | Module P3 actif (`check_inheritance_rule`, `check_duplicate_dci_rule`, `check_class_pregnancy_rule`, `check_substitution_rule`) en complément de l'exécution graphe P5. |
| **P3** | `src/trace_exporter.py` | `loaded` | Module P3 actif : `build_trace` (arguments nommés), `export_trace_markdown`, `export_trace_json` et audit `validate_trace_completeness` (12/12 PASS). |
| **P4** | `src/tools_clinical.py` | `module_unavailable` | Retourne honnêtement `status: "unavailable"` (`module_unavailable`, 0 faux calcul) — explique **KPI 4 = 0/3**. Dès le merge de P4, `detect_and_run_clinical_tools()` appellera automatiquement `check_max_daily_dose`, `cockcroft_gault` et `query_openfda`. |
