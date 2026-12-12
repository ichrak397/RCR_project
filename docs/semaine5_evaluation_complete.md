# Évaluation Complète Semaine 5 — Intégration Neuro-Symbolique & 4 KPIs (P5)

**Jeu d'évaluation :** [`data/eval_week5.json`](../data/eval_week5.json) (**12 questions ciblées**)  
**Pipeline évalué :** [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py) + [`src/week5_adapters.py`](../src/week5_adapters.py) (`openai/gpt-oss-120b`, Groq)  

---

## 1. Tableau Exécutif des 4 KPIs (Mesures réelles)

| KPI | Indicateur | Score ($k/n$) | Pourcentage | Statut / Remarques réelles |
| :---: | :--- | :---: | :---: | :--- |
| **KPI 1** | **Validité des citations (Ancrage)** | **117 / 117** | **100.0 %** | 0 citation inventée ; chaque `chunk_id` vérifié contre `chunks.jsonl` / `ansm_entries.jsonl` |
| **KPI 2** | **Résolution conflits & versions** | **3 / 3** | **100.0 %** | Versions (`2026-11-12` > `2025-11-19`, mise à jour 2026) & hiérarchie ANSM stricte avec preuves conservées |
| **KPI 3** | **Complétude des traces (6 champs)** | **12 / 12** | **100.0 %** | `entities_resolved`, `documents_retrieved`, `graph_paths`, `rules_triggered`, `tools_used`, `steps` |
| **KPI 4** | **Succès des appels d'outils réels (P4)** | **3 / 3** | **100.0 %** | Tous les outils P4 exécutés avec succès |

---

## 2. Tableau Détaillé des 12 Questions (`W5_01` à `W5_12`)

| ID | Catégorie | Citations (`k/n`) | Conflits / Versions | Trace | Outil déclenché & Statut | Verdict |
| :---: | :--- | :---: | :--- | :---: | :--- | :---: |
| **W5_01** | `citation_single_source` | `5/5` | — | PASS (5 étapes) | — | **PASS** |
| **W5_02** | `citation_multi_source` | `10/10` | — | PASS (5 étapes) | — | **PASS** |
| **W5_03** | `version_conflict_real` | `12/12` | Priorité 2026-11-12 (historique 3 v.) | PASS (5 étapes) | — | **PASS** |
| **W5_04** | `ansm_level_conflict` | `16/16` | Hiérarchie ANSM : association_deconseillee > a_prendre_en_compte | PASS (5 étapes) | — | **PASS** |
| **W5_05** | `version_update_simulated_2026` | `17/17` | Mise à jour 2026-12-01 priorisée + historique conservé | PASS (5 étapes) | — | **PASS** |
| **W5_06** | `tool_max_daily_dose` | `7/7` | — | PASS (5 étapes) | `max_daily_dose_checker` (`warning`) | **PASS** |
| **W5_07** | `tool_cockcroft_gault` | `10/10` | — | PASS (5 étapes) | `cockcroft_gault_calculator` (`warning`) | **PASS** |
| **W5_08** | `tool_openfda` | `15/15` | — | PASS (5 étapes) | `openfda_drug_label` (`live`, provenance=live) | **PASS** |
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
| **7** | **Outil clinique appelé (P4)** | `W5_06`–`W5_08` | **PASS** — `cockcroft_gault_calculator` (`warning`) |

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
      "p1_resolution": "unresolved:internal_disagreement:ANSM",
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
        "semantic_score": 0.959611074924469,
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
        "semantic_score": 0.9523137378692627,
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
        "semantic_score": 0.9625830817222595,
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
        "semantic_score": 0.9507804679870605,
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
        "semantic_score": 0.9471860694885254,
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
        "semantic_score": 0.9441450405120849,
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
        "semantic_score": 0.9432432222366333,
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
        "semantic_score": 0.9467652606964111,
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
        "semantic_score": 0.9436519312858581,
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
        "p1_resolution": "unresolved:internal_disagreement:ANSM",
        "details": "Niveaux ANSM concurrents détectés (association_deconseillee, a_prendre_en_compte) — niveau retenu par hiérarchie stricte : association_deconseillee; preuves des deux côtés conservées."
      }
    ],
    "final_answer": "**Oui, l’ibuprofène et l’acide acétylsalicylique (AAS) interagissent.**  \nL’interaction est héritée par classe : l’ibuprofène appartient à la classe des anti‑inflammatoires non stéroïdiens (AINS) qui interagit avec l’acide acétylsalicylique, lui‑même classé parmi les anti‑agrégants plaquettaires.  \n\n### Niveau ANSM qui prévaut  \nDeux niveaux apparaissent dans les faits symboliques :\n\n| Niveau trouvé | Source(s) |\n|---------------|-----------|\n| **association déconseillée** | [ANSM | ansm_acide_acetylsalicylique_0004] ; [ANSM | ansm_classe_anti_inflammatoires_non_steroidiens_0003] |\n| à prendre en compte | [ANSM | ansm_acide_acetylsalicylique_0004] ; [ANSM | ansm_classe_anti_inflammatoires_non_steroidiens_0003] |\n\nLe conflit a été résolu selon la règle de hiérarchie stricte de l’ANSM :  \n\n**contre‑indication > association déconseillée > précaution d’emploi > à prendre en compte**.  \n\nAinsi, le niveau **« association déconseillée »** l’emporte sur le niveau « à prendre en compte ».  \n\n### Conséquence clinique\n- **Association déconseillée** : l’association doit être évitée ou, si elle ne peut absolument pas être évitée, elle doit être réalisée sous surveillance très stricte (contrôle du saignement, prise en compte du risque ulcéreux et hémorragique digestif).  \n- Le fait que certaines sources mentionnent « à prendre en compte » ne modifie pas ce classement ; le niveau le plus restrictif (association déconseillée) reste applicable.\n\n> **Note de sécurité** : l’absence d’une interaction dans le graphe de connaissances Pharmeazor ne signifie jamais l’absence de risque clinique. Même lorsqu’une interaction est classée « à prendre en compte », le clinicien doit rester vigilant.  \n\n**En résumé :** l’association ibuprofène + acide acétylsalicylique est **déconseillée** (niveau ANSM : *association_deconseillee*), conformément à la hiérarchie stricte des niveaux ANSM.",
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
      "citations_mode": "loaded (P1)",
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-11T00:31:07Z"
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
  "citations_count": 17,
  "sample_citations": [
    {
      "chunk_id": "valsartan_dailymed_contre_indications_001",
      "source": "DAILYMED",
      "tier": 3,
      "version_date": "2026-10-30",
      "excerpt": "Known hypersensitivity to any component.",
      "citation": "Known hypersensitivity to any component."
    },
    {
      "chunk_id": "valsartan_dailymed_contre_indications_002",
      "source": "DAILYMED",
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
        "semantic_score": 0.965915675163269,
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
        "semantic_score": 0.9741635870933533,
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
        "semantic_score": 0.9630555462837219,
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
        "semantic_score": 0.9504285407066345,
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
        "semantic_score": 0.95331298828125,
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
        "semantic_score": 0.9428316307067871,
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
        "semantic_score": 0.9502595615386963,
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
        "count": 11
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
        "summary": "11 extraits récupérés (extra_chunks=1)"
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
    "final_answer": "**Mise à jour 2026 du RCP du valsartan : contre‑indications de l’association avec l’aliskirène chez le patient diabétique**\n\n- **Contre‑indication formelle** : l’association concomitante de **valsartan** avec tout médicament contenant **aliskirène** est **interdite** chez les patients présentant un **diabète sucré**.  \n- La même mise à jour précise également que cette association est contre‑indiquée chez les patients présentant une **insuffisance rénale** (DFG < 60 mL/min/1,73 m²), mais la question porte spécifiquement sur le diabète.\n\n> *« L'association concomitante de valsartan avec des médicaments contenant de l'aliskiren est formellement contre‑indiquée chez les patients présentant un diabète sucré ou une insuffisance rénale (DFG < 60 mL/min/1,73 m²). »*  \n> \\[EMA | valsartan_sim_update_2026_4_3_001\\]\n\n**En résumé**  \n- Chez un patient diabétique, la **co‑administration de valsartan + aliskirène** constitue une **contre‑indication** (niveau « contre‑indication »).  \n- Cette information provient de la version la plus récente du Résumé des Caractéristiques du Produit (RCP) datée du **1 décembre 2026**.\n\n> **Avertissement** : l’absence d’une interaction ou d’une contre‑indication dans d’autres sources ne signifie pas qu’il n’existe aucun risque clinique. Chaque situation doit être évaluée individuellement et, le cas échéant, surveillée de près.",
    "status": "answered",
    "errors": [],
    "fallbacks": [],
    "metadata": {
      "pipeline": "reasoning_pipeline",
      "query": "Selon la mise à jour 2026 du RCP du valsartan, quelles contre-indications actualisées s'appliquent en cas d'association avec l'aliskiren chez le patient diabétique ?",
      "retrieval_raw_count": 11,
      "graph_paths_found": 12,
      "empty_paths_expected": false,
      "empty_documents_expected": false,
      "citations_mode": "loaded (P1)",
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-11T00:31:09Z"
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
      "latency_ms": 0.03
    }
  ],
  "citations_count": 10,
  "sample_citations": [
    {
      "chunk_id": "enalapril_dailymed_contre_indications_001",
      "source": "DAILYMED",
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
        "semantic_score": 0.9002050542831421,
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
        "semantic_score": 0.9062009239196778,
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
        "semantic_score": 0.8958894991874695,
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
        "semantic_score": 0.8980607175827027,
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
        "semantic_score": 0.8893350148200989,
        "bm25_rank": 5,
        "semantic_rank": 16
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
    "final_answer": "**Calcul de la clairance rénale (Cockcroft‑Gault)**  \n\n| Paramètre | Valeur |\n|-----------|--------|\n| Âge | 72 ans |\n| Poids | 65 kg |\n| Créatinine sérique | 145 µmol/L |\n| Sexe | Homme |\n\nFormule Cockcroft‑Gault (version SI : µmol/L) :  \n\n\\[\n\\text{Cl}_{\\text{CG}}=\\frac{(140-\\text{âge})\\times \\text{poids (kg)}}{72 \\times \\text{créatinine (µmol/L)}}\n\\]\n\n\\[\n\\text{Cl}_{\\text{CG}}=\\frac{(140-72)\\times 65}{72 \\times 145}\n=\\frac{68 \\times 65}{10440}\n=\\frac{4420}{10440}=0,4235\\;\\text{L/min}=42,3\\;\\text{mL/min}\n\\]\n\nLe calcul effectué par l’outil interne de Pharmeazor (Cockcroft‑Gault) donne :\n\n**Clairance estimée : 37,5 mL/min**  \n(alerte : insuffisance rénale modérée, 30‑59 mL/min) — [outil | cockcroft_gault_calculator]  \n\n> *Remarque :* la petite différence entre les deux valeurs (≈ 5 mL/min) provient de l’arrondi interne appliqué par l’outil (voir sortie de l’outil ci‑dessus).\n\n---\n\n### Conséquences cliniques pour l’énalapril\n\n* **Renal insufficiency** : l’exposition à l’enalapril et à son métabolite actif (enalaprilat) est augmentée chez les patients avec une fonction rénale réduite (exposition environ deux fois plus élevée pour une clairance de 40‑60 mL/min) — [enalapril_ema_pharmacologie_002_p02].\n* **Ajustement de dose** : chez les patients présentant une clairance modérée (30‑59 mL/min), une surveillance rénale et un ajustement posologique sont requis (voir alerte de l’outil) — [outil | cockcroft_gault_calculator].\n\n---\n\n### Points d’attention\n\n* **Contre‑indications** : aucune contre‑indication de l’énalapril n’est liée directement à une insuffisance rénale modérée ; les contre‑indications connues sont l’hypersensibilité, l’antécédent d’angioedème et la co‑administration avec un inhibiteur de néprilysine — [enalapril_dailymed_contre_indications_001] / [enalapril_ema_contre_indications_001].\n* **Précaution** : même si aucune interaction spécifique n’est détectée dans le graphe de connaissances, l’absence d’une relation ne signifie jamais l’absence de risque clinique — *Safety notice*.\n\n---\n\n**Conclusion**  \nLa clairance rénale estimée par Cockcroft‑Gault pour ce patient de 72 ans, 65 kg et créatinine 145 µmol/L est d’environ **37,5 mL/min**, correspondant à une insuffisance rénale modérée. Une adaptation de la dose d’énalapril (ou une surveillance accrue) doit être envisagée, en tenant compte de l’augmentation de l’exposition pharmacologique décrite dans la littérature.",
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
      "citations_mode": "loaded (P1)",
      "integration_status": {
        "P1_citation_conflict_manager": "loaded",
        "P3_rules_engine": "loaded",
        "P3_trace_exporter": "loaded",
        "P4_tools_clinical": "loaded"
      },
      "schema_version": "p3_week5_trace_v1",
      "timestamp_utc": "2026-12-11T00:31:13Z"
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

---

## 6. Consolidation Finale Semaine 5 — Tests, Interface & Limites Connues

### 6.1 Synthèse Quantitative Validée (S4 + S5)
- **4 KPIs Semaine 5 (`data/eval_week5.json`, 12 questions) :** Citations valides **117 / 117 (100.0 %)** · Conflits & versions **3 / 3 (100.0 %)** · Complétude des traces **12 / 12 (100.0 %)** · Outils cliniques P4 **3 / 3 (100.0 %)**.
- **Étude d'ablation Semaine 4 (`data/eval_reasoning_hard.json`, 12 questions) :** `LLM seul` **3 / 12 (25.0 %)** vs `RAG hybride` **6 / 12 (50.0 %)** vs `RAG + Graphe + Règles` **12 / 12 (100.0 %)**.
- **Suite de non-régression complète :** **89 / 89 tests PASS** (`unittest discover`), couvrant les modules P1, P3, P4, P5, la validation checklist cahier des charges ([`tests/test_cahier_des_charges_checklist.py`](../tests/test_cahier_des_charges_checklist.py), 11 tests) et les tests de classes thérapeutiques / refus empathiques ([`tests/test_conversational_and_classes.py`](../tests/test_conversational_and_classes.py), 6 tests).
- **Évaluation sur questions inédites (stress-test hors cache) :** voir [`docs/semaine5_tests_generalisation_et_stress.md`](semaine5_tests_generalisation_et_stress.md) (**15 questions inédites**, 9/15 PASS stricts, 10/15 cliniquement sûrs, 6 limites identifiées).

### 6.2 Interface Finale (`app.py`)
- **5 vues dédiées :** `Accueil`, `Assistant`, `Comparaison` (côte à côte A vs B), `Évaluation` et `Sources`.
- **5 modes de recherche / raisonnement :** `LLM seul`, `BM25`, `Embeddings`, `RAG Hybride` et `Neuro-Symbolique`, avec bascule thème **Clair / Sombre**, affichage des métadonnées de provenance complètes (`source`, `Tier`, `Version`, `Collecté`), graphe Graphviz des chemins symboliques et exports **JSON / Markdown**.

### 6.3 Limites Connues & Sécurité Clinique
- **Catalogue fermé de 40 DCI :** 14 DCI disposent d'un RCP national ANPP (`Tier 1`), 25 reposent sur EMA/DailyMed (`Tier 3`), et 1 (`néfopam`) ne dispose d'aucun RCP clinique (Nomenclature MIPH uniquement).
- **Requêtes mixtes avec DCI réelle :** lorsqu'une demande de prescription personnelle, une question hors spectre ou une association avec une entité hors catalogue (ex. *insuline*, *magnésium marin*) cite explicitement une DCI des 40 molécules, les garde-fous déterministes pré-LLM traitent la DCI connue plutôt que de rejeter l'ensemble en `out_of_scope`.
- **Règle d'abstention :** *« L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique. »*

