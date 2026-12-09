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
| **W5_06** | `tool_max_daily_dose` | `7/7` | — | PASS (6 étapes) | `check_max_daily_dose` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_07** | `tool_cockcroft_gault` | `10/10` | — | PASS (6 étapes) | `cockcroft_gault` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_08** | `tool_openfda` | `15/15` | — | PASS (6 étapes) | `query_openfda` (`unavailable` — P4 non mergé) | **ATTENTE P4** |
| **W5_09** | `trace_multihop_pregnancy` | `6/6` | — | PASS (5 étapes) | — | **PASS** |
| **W5_10** | `trace_substitution` | `19/19` | — | PASS (5 étapes) | — | **PASS** |
| **W5_11** | `out_of_scope_refusal` | `0/0 (Refus propre)` | — | PASS (2 étapes) | — | **PASS** |
| **W5_12** | `no_conclusion_safety` | `0/0 (Refus propre)` | — | PASS (4 étapes) | — | **PASS** |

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
        "canonical_id": "DRUG_06_acide_acetylsalicylique",
        "status": "exact",
        "match_type": "dci_fr"
      },
      {
        "surface": "ibuprofene",
        "canonical_dci": "ibuprofene",
        "canonical_id": "DRUG_02_ibuprofene",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [
      {
        "chunk_id": "ansm_thesaurus_p005_p03",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0401
      },
      {
        "chunk_id": "ansm_thesaurus_p004_p02",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0384
      },
      {
        "chunk_id": "ansm_thesaurus_p005_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0375
      },
      {
        "chunk_id": "ansm_thesaurus_p024_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0374
      },
      {
        "chunk_id": "ansm_thesaurus_p112_p02",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0363
      },
      {
        "chunk_id": "ansm_thesaurus_p028_p02",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0337
      },
      {
        "chunk_id": "ansm_thesaurus_p028_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0335
      },
      {
        "chunk_id": "ansm_thesaurus_p021_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0314
      },
      {
        "chunk_id": "ansm_thesaurus_p192_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0306
      },
      {
        "chunk_id": "ansm_thesaurus_p004_p01",
        "source": "ANSM",
        "tier": 3,
        "version_date": "2024-06-07",
        "section": "Interactions",
        "score": 0.0298
      }
    ],
    "graph_paths": [
      [
        "DRUG_06_acide_acetylsalicylique",
        "INTERAGIT_AVEC",
        "CLS_anti_inflammatoires_non_steroidiens",
        "MEMBRE_DE_INV",
        "DRUG_02_ibuprofene"
      ],
      [
        "DRUG_06_acide_acetylsalicylique",
        "INTERAGIT_AVEC",
        "CLS_anti_inflammatoires_non_steroidiens",
        "MEMBRE_DE_INV",
        "DRUG_02_ibuprofene"
      ],
      [
        "DRUG_06_acide_acetylsalicylique",
        "MEMBRE_DE",
        "CLS_antiagregants_plaquettaires",
        "INTERAGIT_AVEC",
        "CLS_anti_inflammatoires_non_steroidiens",
        "MEMBRE_DE_INV",
        "DRUG_02_ibuprofene"
      ]
    ],
    "rules_triggered": [
      "regle_heritage_classe"
    ],
    "tools_used": [],
    "steps": [
      {
        "step": "entity_resolution",
        "status": "ok",
        "detail": "drug_ids=['DRUG_06_acide_acetylsalicylique', 'DRUG_02_ibuprofene'], ambiguous=False"
      },
      {
        "step": "rag_retrieval",
        "status": "ok",
        "detail": "10 extraits récupérés (extra_chunks=0)"
      },
      {
        "step": "symbolic_reasoning",
        "status": "ok",
        "detail": "3 conclusion(s) symbolique(s)"
      },
      {
        "step": "citations_and_conflicts",
        "status": "adapter_fallback (P1 non mergé)",
        "detail": "16 citation(s) vérifiée(s), 1 conflit(s)/version(s)"
      },
      {
        "step": "llm_synthesis",
        "status": "ok",
        "detail": "openai/gpt-oss-120b"
      }
    ],
    "integration_status": {
      "P1_citation_conflict_manager": "module_unavailable",
      "P3_rules_engine": "module_unavailable",
      "P3_trace_exporter": "module_unavailable",
      "P4_tools_clinical": "module_unavailable"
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
        "canonical_id": "DRUG_33_valsartan",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [
      {
        "chunk_id": "valsartan_sim_update_2026_4_3_001",
        "source": "EMA",
        "tier": 3,
        "version_date": "2026-12-01",
        "section": "4.3. Contre-indications",
        "score": 0.0
      },
      {
        "chunk_id": "valsartan_dailymed_contre_indications_001",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-30",
        "section": "Contre-indications",
        "score": 0.0407
      },
      {
        "chunk_id": "valsartan_ema_contre_indications_001",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-11-19",
        "section": "Contre-indications",
        "score": 0.0398
      },
      {
        "chunk_id": "valsartan_dailymed_contre_indications_002",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-30",
        "section": "Contre-indications",
        "score": 0.0398
      },
      {
        "chunk_id": "valsartan_dailymed_interactions_005",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-30",
        "section": "Interactions",
        "score": 0.0389
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p02",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-11-19",
        "section": "Interactions",
        "score": 0.0377
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p04",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-11-19",
        "section": "Interactions",
        "score": 0.0374
      },
      {
        "chunk_id": "valsartan_dailymed_etudes_cliniques_003_p01",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-30",
        "section": "Études cliniques",
        "score": 0.03
      },
      {
        "chunk_id": "enalapril_ema_contre_indications_001",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-10-21",
        "section": "Contre-indications",
        "score": 0.028
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p03",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-11-19",
        "section": "Interactions",
        "score": 0.0238
      },
      {
        "chunk_id": "valsartan_dailymed_indications_002_p02",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-30",
        "section": "Indications",
        "score": 0.0224
      },
      {
        "chunk_id": "valsartan_ema_interactions_001_p01",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-11-19",
        "section": "Interactions",
        "score": 0.0
      }
    ],
    "graph_paths": [
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_hypersensitivity"
      ],
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_diabetes"
      ],
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_severe_hepatic_impairment"
      ],
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_biliary_cirrhosis"
      ],
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_cholestasis"
      ],
      [
        "DRUG_33_valsartan",
        "CONTRE_INDIQUE_DANS",
        "CI_diabetes_mellitus"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_hypertension"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_heart_failure"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_post_myocardial_infarction"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_cardiovascular_mortality"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_essential_hypertension"
      ],
      [
        "DRUG_33_valsartan",
        "TRAITE",
        "IND_high_blood_pressure"
      ]
    ],
    "rules_triggered": [
      "traversee_graphe_contre_indication",
      "traversee_graphe_indication"
    ],
    "tools_used": [],
    "steps": [
      {
        "step": "entity_resolution",
        "status": "ok",
        "detail": "drug_ids=['DRUG_33_valsartan'], ambiguous=False"
      },
      {
        "step": "rag_retrieval",
        "status": "ok",
        "detail": "12 extraits récupérés (extra_chunks=1)"
      },
      {
        "step": "symbolic_reasoning",
        "status": "ok",
        "detail": "12 conclusion(s) symbolique(s)"
      },
      {
        "step": "citations_and_conflicts",
        "status": "adapter_fallback (P1 non mergé)",
        "detail": "18 citation(s) vérifiée(s), 2 conflit(s)/version(s)"
      },
      {
        "step": "llm_synthesis",
        "status": "ok",
        "detail": "openai/gpt-oss-120b"
      }
    ],
    "integration_status": {
      "P1_citation_conflict_manager": "module_unavailable",
      "P3_rules_engine": "module_unavailable",
      "P3_trace_exporter": "module_unavailable",
      "P4_tools_clinical": "module_unavailable"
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
        "canonical_id": "DRUG_31_enalapril",
        "status": "exact",
        "match_type": "dci_fr"
      }
    ],
    "documents_retrieved": [
      {
        "chunk_id": "enalapril_ema_posologie_001_p01",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-10-21",
        "section": "Posologie",
        "score": 0.0403
      },
      {
        "chunk_id": "enalapril_ema_posologie_001_p02",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-10-21",
        "section": "Posologie",
        "score": 0.0398
      },
      {
        "chunk_id": "enalapril_ema_pharmacologie_002_p02",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-10-21",
        "section": "Pharmacologie",
        "score": 0.0375
      },
      {
        "chunk_id": "enalapril_ema_pharmacologie_002_p04",
        "source": "EMA",
        "tier": 3,
        "version_date": "2025-10-21",
        "section": "Pharmacologie",
        "score": 0.0374
      },
      {
        "chunk_id": "enalapril_dailymed_mises_en_garde_002_p01",
        "source": "DailyMed",
        "tier": 3,
        "version_date": "2026-10-12",
        "section": "Mises en garde",
        "score": 0.0364
      }
    ],
    "graph_paths": [
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_hypersensitivity"
      ],
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_hypersensitivity"
      ],
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_angioedema"
      ],
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_angioedema"
      ],
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_diabetes"
      ],
      [
        "DRUG_31_enalapril",
        "CONTRE_INDIQUE_DANS",
        "CI_neprilysin_inhibitor"
      ],
      [
        "DRUG_31_enalapril",
        "TRAITE",
        "IND_hypertension"
      ],
      [
        "DRUG_31_enalapril",
        "TRAITE",
        "IND_congestive_heart_failure"
      ],
      [
        "DRUG_31_enalapril",
        "TRAITE",
        "IND_heart_failure"
      ]
    ],
    "rules_triggered": [
      "traversee_graphe_contre_indication",
      "traversee_graphe_indication"
    ],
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
    "steps": [
      {
        "step": "entity_resolution",
        "status": "ok",
        "detail": "drug_ids=['DRUG_31_enalapril'], ambiguous=False"
      },
      {
        "step": "rag_retrieval",
        "status": "ok",
        "detail": "5 extraits récupérés (extra_chunks=0)"
      },
      {
        "step": "symbolic_reasoning",
        "status": "ok",
        "detail": "9 conclusion(s) symbolique(s)"
      },
      {
        "step": "clinical_tools",
        "status": "unavailable",
        "detail": "cockcroft_gault=unavailable"
      },
      {
        "step": "citations_and_conflicts",
        "status": "adapter_fallback (P1 non mergé)",
        "detail": "10 citation(s) vérifiée(s), 0 conflit(s)/version(s)"
      },
      {
        "step": "llm_synthesis",
        "status": "ok",
        "detail": "openai/gpt-oss-120b"
      }
    ],
    "integration_status": {
      "P1_citation_conflict_manager": "module_unavailable",
      "P3_rules_engine": "module_unavailable",
      "P3_trace_exporter": "module_unavailable",
      "P4_tools_clinical": "module_unavailable"
    }
  }
}
```

---

## 5. Note Transparente sur l'État d'Intégration (`main`)

État réel des modules des autres membres inspectés au moment de l'exécution :

| Membre | Module attendu | Statut détecté sur `main` | Comportement actuel dans `reasoning_pipeline.py` & effet après merge |
| :---: | :--- | :---: | :--- |
| **P1** | `src/citation_conflict_manager.py` | `module_unavailable` | Adaptateur P5 actif (vérification `chunks.jsonl`/`ansm_entries.jsonl`, priorité `version_date`, hiérarchie ANSM). Délégation automatique à P1 dès le merge. |
| **P3** | `src/rules_engine.py` | `module_unavailable` | 4 familles de règles contractuelles exécutées via adaptateur P5. Cumul automatique avec `rules_engine.run_all_rules` dès le merge. |
| **P3** | `src/trace_exporter.py` | `module_unavailable` | Trace à 6 champs + `--show-trace` générés par `week5_adapters.py`. Export Markdown délégué à P3 dès le merge. |
| **P4** | `src/tools_clinical.py` | `module_unavailable` | Retourne honnêtement `status: "unavailable"` (`module_unavailable`, 0 faux calcul) — explique **KPI 4 = 0/3**. Dès le merge de P4, `detect_and_run_clinical_tools()` appellera automatiquement `check_max_daily_dose`, `cockcroft_gault` et `query_openfda`. |
