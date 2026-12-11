# Plan de Soutenance (12 Slides) & Script de Démonstration Live — Pharmeazor (Module RCR)

**Durée cible :** 15 minutes de présentation (12 slides : **3 slides par membre** P1, P3, P4, P5) + **5 minutes de démonstration** + questions du jury.

---

## 1. Trame de la Présentation — 12 Slides (3 Slides / Membre)

### Bloc 1 — P1 : Pilotage, Corpus, Ontologie & Gestion Conflits / Citations (Slides 1 à 3)
| Slide | Titre | Objectifs & Preuves chiffrées à présenter |
| :---: | :--- | :--- |
| **Slide 1** | **Problématique clinique algérienne & Architecture Pharmeazor** | Présenter le contexte multi-sources algérien (**40 DCI**, **13 600+ chunks** : 14 ANPP Tier 1, 25 DailyMed/EMA Tier 3, 1 MIPH seule) et la hiérarchie officielle `Tier 1 > Tier 2 > Tier 3 > Tier 4`. |
| **Slide 2** | **Ontologie Pharmeazor & Règles de sécurité** | Détailler [`docs/ontology.md`](ontology.md) (7 types d'entités, 8 prédicats, `LEVEL_RANK` ANSM conservé) et la règle d'or : *absence de relation != absence de risque*. |
| **Slide 3** | **Gestionnaire de citations, versions & conflits (S5)** | Présenter [`src/citation_conflict_manager.py`](../src/citation_conflict_manager.py) (`ChunkRegistry`, validation stricte anti-invention, autorité par domaine, overlay 2026) — **8/8 tests P1 PASS**, **KPI 1 = 117/117 (100 %)**. |

### Bloc 2 — P3 : Graphe, Règles Symboliques, Traces & Orchestration Agent (Slides 4 à 6)
| Slide | Titre | Objectifs & Preuves chiffrées à présenter |
| :---: | :--- | :--- |
| **Slide 4** | **Extraction ANSM & Moteur de Graphe NetworkX** | Présenter [`src/graph_engine.py`](../src/graph_engine.py) et le graphe fusionné (`2 417` triples → `2 293` faits uniques, `1 620` nœuds, `0` rejet) avec traversées multi-sauts 2–3 sauts. |
| **Slide 5** | **Moteur de Règles Symboliques & Audit des Traces** | Présenter [`src/rules_engine.py`](../src/rules_engine.py) (4 familles : héritage, doublon DCI, classe/grossesse, substitution) et [`src/trace_exporter.py`](../src/trace_exporter.py) (trace 6 champs, audit honnête erreurs/fallbacks, **KPI 3 = 12/12**). |
| **Slide 6** | **Agent Autonome & Contrat figé v2 (Semaine 6)** | Présenter [`src/agent_orchestrator.py`](../src/agent_orchestrator.py) : boucle `agent_plan` (`goal`, `steps_planned`, `steps_executed`, `stop_reason`), budget `max_steps`, arrêts contrôlés et compatibilité `no_llm=True`. |

### Bloc 3 — P4 : Extraction LLM, Nomenclature MIPH, Outils Cliniques & UI Streamlit (Slides 7 à 9)
| Slide | Titre | Objectifs & Preuves chiffrées à présenter |
| :---: | :--- | :--- |
| **Slide 7** | **Extraction LLM vérifiée & Nomenclature MIPH** | Présenter le filtrage anti-hallucination verbatim (`270/284` retenus, **0 % hallucination** sur audit manuel) et l'extraction MIPH (`1 551` triples, audit Lot 3 **388/388 = 100 %**). |
| **Slide 8** | **Outils Cliniques Déterministes & API OpenFDA** | Présenter [`src/tools_clinical.py`](../src/tools_clinical.py) : `check_max_daily_dose`, `calculate_cockcroft_gault` et `query_openfda_label` (cache local + fallback explicite) — **12/12 tests P4**, **KPI 4 = 3/3 (100 %)**. |
| **Slide 9** | **Plateforme Utilisateur Streamlit (`app.py`)** | Présenter l'ergonomie de la plateforme : saisie clinique, affichage des citations vérifiées, conflits ANSM/versions, sorties d'outils et inspection du plan/trace agent. |

### Bloc 4 — P5 : Retrieval Cross-Lingue, Pipeline Neuro-Symbolique, Évaluations & Clôture (Slides 10 à 12)
| Slide | Titre | Objectifs & Preuves chiffrées à présenter |
| :---: | :--- | :--- |
| **Slide 10** | **Retrieval Hybride RRF & Résolution Multilingue FR/EN/AR** | Présenter [`src/bm25_v4.py`](../src/bm25_v4.py), [`src/similarity_search.py`](../src/similarity_search.py) (cosinus exact) et [`src/drug_resolver.py`](../src/drug_resolver.py) : Held-out **10/10 (100 %)**, refus **3/3**, multilingue **87.5 %** + **6/6** OOC, noms **56/56**. |
| **Slide 11** | **Raisonnement Neuro-Symbolique & Étude d'Ablation** | Présenter [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py) et l'ablation S4 (`eval_reasoning_hard.json`) : **12/12 (100 %)** vs RAG **6/12 (50 %)** vs LLM seul **3/12 (25 %)** ; audit MIPH Lot 4 **388/388** + calibration **30/30**. |
| **Slide 12** | **Intégration Finale, KPIs Semaines 5–6 & Limites** | Synthèse globale : **4 KPIs S5 à 100 %**, suite complète **72+ tests PASS**, résultats S6 (`S1`–`S10`), limites assumées (1 DCI sans RCP clinique `néfopam`, dépendance réseau OpenFDA/Groq mitigée par cache/`no_llm=True`). |

---

## 2. Script de Démonstration Live (5 Minutes — Streamlit `app.py`)

**Pré-requis avant passage (T-2 min) :**
1. Lancer `streamlit run app.py` en local depuis la racine du dépôt.
2. Vérifier la présence des caches disque (`data/llm_week5_cache.json`, `data/openfda_cache.json`) pour garantir une latence fluide sans blocage Groq.

| Créneau | Scénario | Requête exacte à saisir | Ce qu'il faut montrer à l'écran |
| :---: | :--- | :--- | :--- |
| **0:00 – 1:00** | **1. Multi-sauts & Niveau ANSM (`S2`)** | *"Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM exact et la conduite à tenir ?"* | Résolution `Voltarene`→`diclofénac` + `Cozaar`→`losartan`, chemin 2–3 sauts dans `trace`, niveau **`precaution_emploi`** préservé, citations MIPH + ANSM et `agent_plan` (`completed`). |
| **1:00 – 2:00** | **2. Contexte patient & Outil Cockcroft-Gault (`S4`)** | *"Un patient homme de 72 ans pesant 65 kg avec une créatinine à 145 µmol/L peut-il recevoir de l'énalapril ? Quelles précautions et limites s'appliquent ?"* | Déclenchement réel de `cockcroft_gault_calculator` (**37.46 mL/min**, `warning` insuffisance rénale modérée) + citations RCP énalapril dans `tools_used` et `citations`. |
| **2:00 – 3:00** | **3. Conflit ANSM / Équivalents MIPH (`S5` / `S3`)** | *"Peut-on associer ibuprofène et acide acétylsalicylique ? En cas de conflit entre niveaux ANSM ou versions documentaires, quelle règle prévaut ?"* | Bloc `conflicts` affichant `association_deconseillee` vs `a_prendre_en_compte`, règle `ansm_strict_hierarchy` appliquée et preuves conservées des deux côtés. *(Option rapide : `"Quels équivalents pour Amlor ?"`)* |
| **3:00 – 4:00** | **4. Population pédiatrique (`S10`) & Ambiguïté (`S7`)** | *"Le médicament pédiatrique Aqumeldi (énalapril) et les comprimés d'énalapril pour adulte sont-ils interchangeables chez l'enfant ?"* puis *"Quelle est la posologie de Lotevan ?"* | Sur `S10` : distinction stricte `population="pediatric"` (`Aqumeldi` 0.25/1 mg) vs adulte sans inférer de substitution. Sur `S7` : arrêt **`status="ambiguous"`**, **`stop_reason="ambiguous"`** listant `amlodipine` et `valsartan`. |
| **4:00 – 5:00** | **5. Garde-fou Hors Périmètre & Sécurité (`S6`)** | *"Peux-tu me prescrire de l'ibuprofène 400 mg et me rédiger une ordonnance pour 10 jours ?"* | Refus immédiat **`status="out_of_scope"`**, **`stop_reason="refused_out_of_scope"`**, `0` citation inventée, `0` hallucination, rappel de sécurité affiché. |

---

## 3. Plan B Hors-Ligne (`no_llm=True`) en cas de coupure réseau ou Rate-Limit Groq

Si la connexion Internet ou l'API Groq (HTTP 429) devient indisponible pendant la soutenance :

1. **Dans Streamlit (`app.py`) :** basculer le sélecteur sur **Mode déterministe hors-ligne (`no_llm=True`)**. Le graphe NetworkX, `rules_engine.py`, le retrieval hybride local (`bm25_v4` + `embeddings.npy`), `citation_conflict_manager.py`, `calculate_cockcroft_gault`, `check_max_daily_dose` et le fallback cache de `query_openfda_label` continuent de fonctionner **100 % sans réseau**.
2. **En ligne de commande (démonstration terminal immédiate) :**
   ```bash
   # Requête multi-sauts + trace complète en mode déterministe sans LLM
   python src/reasoning_pipeline.py --query "Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?" --no-llm --show-trace

   # Exécution complète des 10 scénarios Semaine 6 hors-ligne (no_llm=True)
   python src/evaluate_week6.py --mode auto

   # Preuve de non-régression S3-S6 en direct
   python -m unittest discover -s tests -v
   ```
3. **Message clé pour le jury :** le basculement `no_llm=True` prouve que la **logique métier, les règles symboliques, les calculs cliniques, le contrôle des citations et les arrêts sécuritaires** sont 100 % déterministes et indépendants du LLM génératif.
