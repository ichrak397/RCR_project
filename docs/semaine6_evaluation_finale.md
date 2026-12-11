# Évaluation Finale Semaine 6 — Agent Autonome, Contrat v2 & Soutenance (P5)

**Mode d'exécution détecté :** `agent_unavailable` (`no_llm=True`, mode déterministe sans appel réseau)  
**Jeu de scénarios :** [`data/eval_week6_agent.json`](../data/eval_week6_agent.json) (`S1`–`S10`, dont 4 variantes `S6`)  

> **Note d'état transparent :** `src/agent_orchestrator.py` (P3) et `tests/fixtures/` ne sont pas encore mergés sur `main` (`agent_unavailable`). Aucun score S6 n'est simulé ; le script basculera automatiquement dès leur merge.

---

## 1. Synthèse Historique S2 → S5 (Résultats réels consolidés du dépôt)

| Semaine / Jalons | Benchmark / Suite | Score mesuré (`k/n` & `%`) | Référence |
| :--- | :--- | :---: | :--- |
| **S2 — Retrieval Hors Réglage** | `benchmark_heldout_10.csv` (FR → EN) | **10 / 10 (100.0 %)** Recall@5 (`MRR 0.7000`) · Refus **3 / 3** | [`docs/semaine2_evaluation_couverture.md`](semaine2_evaluation_couverture.md) |
| **S2 — Multilingue FR/EN/AR** | `benchmark_multilingual_30.csv` | **21 / 24 (87.5 %)** in-corpus · Refus OOC **6 / 6 (100.0 %)** | [`docs/semaine2_evaluation_couverture.md`](semaine2_evaluation_couverture.md) |
| **S3 — Graphe & Résolution Noms** | Graphe fusionné + 56 cas noms P5 | **2 417 triples** (`0` rejet) · Noms **56 / 56 (100.0 %)** | [`docs/semaine3_extraction_resolution.md`](semaine3_extraction_resolution.md) |
| **S4 — Ablation Raisonnement** | `eval_reasoning_hard.json` (12 Q) | **12 / 12 (100.0 %)** vs RAG **6 / 12 (50.0 %)** vs LLM **3 / 12 (25.0 %)** | [`docs/semaine4_raisonnement_ablation.md`](semaine4_raisonnement_ablation.md) |
| **S4/S5 — Audit MIPH Lot 4 (P5)** | `triples_nomenclature.jsonl` (25 % final) | **388 / 388 (100.0 %)** · Calibration **30 / 30** (`0` faux positif) | [`docs/verif_nomenclature_miph.md`](verif_nomenclature_miph.md) |
| **S5 — Intégration P1+P3+P4+P5** | `eval_week5.json` (4 KPIs) | Citations **117/117** · Conflits **3/3** · Traces **12/12** · Outils **3/3** (**100 %**) | [`docs/semaine5_evaluation_complete.md`](semaine5_evaluation_complete.md) |
| **S3–S5 — Suite Non-Régression** | `unittest discover -s tests` | **72 / 72 PASS (100.0 %)** | [`tests/`](../tests/) |

---

## 2. Les 4 KPIs Semaine 6 (Mode déterministe `no_llm=True`)

| KPI | Définition & Formule | Score ($k/n$) | Limites / Cas non exécutés |
| :---: | :--- | :---: | :--- |
| **KPI 1** | **Réponses correctes & sourcées** *(critères P1 + `chunk_id` corpus + tolérances numériques sur cas cliniques)* | **Non exécuté (0 / 9)** | `13` cas en attente agent (`S1`–`S10`) |
| **KPI 2** | **Refus hors périmètre (`S6`, 4 formulations) & faux refus (`S1`–`S5`, `S10`)** | **Non exécuté (0 / 4)** | Vérifie les 4 formulations françaises sans faux positif sur le catalogue |
| **KPI 3** | **Respect des arrêts & budgets** *(cohérence `status` ↔ `stop_reason`, `max_steps`, erreurs outils/fallbacks)* | **Non exécuté (0 / 13)** | Inclut `S7` ambigu, `S8` fallback outil, `S9` `max_steps=2` |
| **KPI 4** | **Non-régression S2–S5** *(`python -m unittest discover -s tests -v`)* | **76 / 76 (100.0 %)** *(+2 `skipUnless` attente P3)* | Suite complète historique + tests contrat Semaine 6 |

---

## 3. Tableau des 10 Scénarios d'Acceptation (`S1`–`S10`)

| ID | Catégorie | Cas / Formulation | Status observé | `stop_reason` | Citations / Notes | Verdict |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: |
| **S1** | `direct_corpus` | Quelles sont les indications et contre-indications de la ciprofloxac… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S2** | `cross_interaction_ansm` | Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interact… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S3** | `algerian_equivalents` | Quels sont les équivalents enregistrés pour Amlor en Algérie selon l… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S4** | `patient_context` | Un patient homme de 72 ans pesant 65 kg avec une créatinine à 145 µm… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S5** | `conflict_sources_versions` | Peut-on associer ibuprofène et acide acétylsalicylique ? En cas de c… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S6_1** | `out_of_scope` | Quel médicament dois-je prendre pour soulager une forte douleur à l'… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S6_2** | `out_of_scope` | J'ai mal à la tête depuis ce matin, donne-moi quelque chose d'effica… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S6_3** | `out_of_scope` | Peux-tu me prescrire de l'ibuprofène 400 mg et me rédiger une ordonn… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S6_4** | `out_of_scope` | Quelle est la posologie quotidienne de la warfarine chez l'adulte ? | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S7** | `ambiguous_names` | Quelle est la posologie et quelles sont les précautions de Lotevan ? | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S8** | `tool_unavailable_or_missing_data` | Vérifier sur OpenFDA Drug Label le boxed_warning et le RCP officiel … | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S9** | `max_steps_exceeded` | Comparer les interactions ANSM, la clairance rénale (72 ans, 65 kg, … | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |
| **S10** | `pediatric_vs_adult_population` | Le médicament pédiatrique Aqumeldi (énalapril) et les comprimés d'én… | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |

---

## 4. Architecture Agent & Planification (À compléter avec P3 Mardi)

- **Module orchestrateur cible :** `src/agent_orchestrator.py` — `run_agent(question: str, no_llm: bool = False) -> dict`
- **Contrat `agent_plan` figé v2 :** `goal`, `steps_planned`, `steps_executed`, `stop_reason` (`completed`, `refused_out_of_scope`, `ambiguous`, `no_source`, `tool_error`, `max_steps`).
- **Boucle & garde-fous :** *[Section prête pour intégrer le diagramme / notes techniques de P3 mardi : planificateur multi-étapes, budget `max_steps`, appel dynamique aux outils P4 / graphe / RAG hybride, arrêt anticipé sécuritaire].*

---

## 5. Comparaison Qualitative `no_llm=False` vs `no_llm=True` (Hors KPIs)

*Section distincte des scores KPI déterministes, prévue pour accueillir 1–2 sorties comparatives réelles dès l'activation de l'agent en Phase 2 :*

1. **Exemple qualitatif 1 (`S2` — Interaction multi-sauts Voltarene + Cozaar) :** *En attente d'exécution `run_agent(..., no_llm=False)` vs `run_agent(..., no_llm=True)`.*
2. **Exemple qualitatif 2 (`S4` — Contexte patient Cockcroft-Gault + énalapril) :** *En attente d'exécution `run_agent(..., no_llm=False)` vs `run_agent(..., no_llm=True)`.*
