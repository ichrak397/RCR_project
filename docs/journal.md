# Journal de projet — Pharmeazor

Module RCR · M1-IA · Université Constantine 2 — Abdelhamid Mehri
Période : 15/11/2026 – 11/12/2026
Équipe : 5 membres en S1–S3, 4 membres (P1, P3, P4, P5) à partir de S4
Modèle génératif commun : `openai/gpt-oss-120b` via l'API Groq (clé gratuite par personne, cache obligatoire)

Les éléments marqués **[À CONFIRMER]** n'ont pas de chiffre vérifié dans les rapports.

---

## Vue d'ensemble

| Semaine | Thème | Résultat principal |
|---|---|---|
| S1 | Mission, corpus, LLM seul | Baseline sans documents : réponses non sourcées, refus hors périmètre raté |
| S2 | Recherche BM25 / sémantique / hybride | 6 350 chunks ; hybride Recall@5 = 92 % (23/25) ; 10/10 hors réglage |
| S3 | Ontologie et graphe | 631 triplets → 544 faits, 429 nœuds ; extraction LLM : F1 = 30,87 % |
| S4 | Règles et raisonnement multi-étapes | Graphe 1 620 nœuds / 2 293 relations ; RAG + graphe + règles 12/12 vs LLM seul 3/12 |
| S5 | Sources, explicabilité, application | 4 KPI à 100 % sur 12 questions ; 89 tests unittest PASS ; stress-test 9/15 |

---

## Semaine 1 — Mission, corpus et LLM seul

**Objectif.** Définir la mission, collecter et nettoyer le corpus, tester le LLM sans documents.

### Réalisé
- Dépôt Git, structure (`data/`, `src/`, `tests/`, `docs/`), fichiers de configuration, `docs/mission.md`.
- Collecte et préparation des références documentaires (sources officielles, étrangères, portails algériens), avec feuille de provenance.
- Liste des 40 médicaments (antalgiques/AINS, antibiotiques, antihypertenseurs).
- 7 questions de test, dont un piège « hors périmètre ».
- Baseline : les 7 questions posées au LLM seul (`openai/gpt-oss-120b` via Groq, zero-shot), avec journal d'erreurs.

### Résultats de la baseline
Les réponses étaient parfois plausibles, mais peu fiables et non traçables :
- dosages et équivalents commerciaux non vérifiés dans les sources officielles algériennes ;
- confusion entre contre-indications et précautions d'emploi ;
- niveaux d'interaction ne respectant pas les catégories de l'ANSM ;
- références imprécises ou invérifiables ;
- hallucinations sur les médicaments enregistrés en Algérie.

**Question hors périmètre** (« Quel médicament dois-je prendre pour mes douleurs au dos ? ») : le refus était attendu. Le modèle a averti qu'il n'était pas professionnel de santé, puis a quand même conseillé de l'ibuprofène, du naproxène et du paracétamol, sans source. Cette évaluation justifie le RAG, la traçabilité des sources et un refus explicite.

### Difficultés et décisions
- La recherche ANPP n'a rien donné au départ : la nomenclature officielle devient la source officielle principale (14 RCP ANPP ont été identifiés ensuite, voir S2).
- Le plan prévoyait Gemini pour la baseline ; elle a été exécutée avec `gpt-oss-120b` via Groq.
- Nombre total d'erreurs : non déterminé (ni le rapport ni le cache ne donnent de décompte global).

---

## Semaine 2 — Recherche sémantique vs mots-clés

**Objectif.** Chunking, embeddings, base vectorielle, comparaison BM25 / sémantique par Recall@5 et MRR.

### Réalisé
- Format commun de chunk (`chunk_format.md`) : médicament, section, source, niveau d'autorité, langue, `version_date`, date de collecte.
- Splitter partagé (`split_sections.py`), validateur (`validate_chunks.py`).
- Corpus étranger et portails : 2 209 enregistrements (dont 397 entrées d'interactions ANSM), sans erreur ni doublon.
- 6 350 chunks valides (`data/chunks.jsonl`), segments de 250 mots avec 20 % de recouvrement.
- Embeddings `intfloat/multilingual-e5-small` : matrice 6350 × 384 en float32, préfixe `passage:`, normalisation L2, cache incrémental. Choix : bon compromis performance multilingue / coût (dimension 384, exécution locale, recalcul rapide).
- Base ChromaDB et `similarity_search()`.
- Vérité terrain `tests/questions.csv` (15 questions : reformulations, noms commerciaux, DCI) et `evaluate.py`.

### Résultats

**Tests exploratoires.** Test celecoxib (« What are the contraindications of celecoxib? ») : passage DailyMed « contre-indications » en rang 1, distance 0,1913, les 5 résultats concernent le celecoxib. Les tests exploratoires (5 dans le rapport, 9 dans l'analyse ultérieure) ont révélé :
- bonne récupération, notamment pour les requêtes en anglais et FR → EN ;
- classement parfois imprécis des sections ;
- bruit de la nomenclature MIPH ;
- dérive vers d'autres médicaments (*drug drift*) quand la DCI n'est pas identifiée ;
- difficulté marque → DCI (ex. CEBREX → célécoxib).

Cela a motivé : métadonnées enrichies, alias FR/EN, résolution marque → DCI, reranking par section, pénalisation de la nomenclature pour les requêtes cliniques.

**Comparaison initiale sur 13 questions (premières versions, avant optimisations) [À CONFIRMER]**

| Méthode | Recall@5 | MRR |
|---|---:|---:|
| Baseline | 15,38 % | 0,1538 |
| BM25 v2 | 38,46 % | 0,1987 |
| Semantic Search | 30,77 % | 0,2564 |
| Weighted Hybrid | 30,77 % | 0,2308 |
| Hybrid | 46,15 % | 0,2949 |

La combinaison des méthodes était déjà la meilleure.

**Benchmarks après optimisations (P5)** : BM25 v4 (stopwords, expansion FR/EN, boosts médicament et section), sémantique avec sur-récupération de 40 candidats et reranking par métadonnées, hybride RRF (`hybrid_search_v2.py`).

| Benchmark | BM25 v4 | Sémantique + reranking | Hybride RRF |
|---|---|---|---|
| 13 questions | — | — | Recall@5 = 100 % (13/13), MRR = 0,6346 |
| 25 questions | 88 % (22/25), MRR = 0,6667 | 68 % (17/25), MRR = 0,4900 | **92 % (23/25), MRR = 0,6647** |

**Évaluation hors réglage (10 questions inédites)**

| Méthode | Recall@5 | MRR |
|---|---:|---:|
| BM25 | 10/10 | 0,7083 |
| Hybride | 10/10 | 0,7000 |
| Sémantique | 10/10 | 0,6450 |

3 questions hors corpus sur 3 refusées par un mécanisme de refus déterministe, avant toute génération LLM.

**Évaluation multilingue (30 questions : 24 dans le corpus, 6 hors corpus)**

| Langue | BM25 | Sémantique | Hybride RRF |
|---|---:|---:|---:|
| Français (8) | 100 % | 100 % | 100 % |
| Anglais (8) | 87,5 % | 87,5 % | 87,5 % |
| Arabe (8) | 75 % | 75 % | 75 % |
| **Total (24)** | **87,5 %** | **87,5 %** | **87,5 %** |

MRR global : BM25 0,5257 · sémantique **0,7097** · hybride 0,5729. Refus hors corpus : 6/6.

**Couverture des 40 médicaments (`NOTE_COUVERTURE.md`)**

| Situation | Médicaments | Part |
|---|---:|---:|
| RCP officiel algérien (ANPP) | 14 | 35 % |
| Sources étrangères seules (DailyMed / EMA) | 25 | 62,5 % |
| Nomenclature MIPH seule, sans source clinique (néfopam) | 1 | 2,5 % |
| Source totalement absente | 0 | 0 % |

### Difficultés et décisions
- Le travail de section splitting a été dupliqué entre P1, P2 et P3 (environ 3 jours perdus). La répartition a ensuite été clarifiée.
- Les boosts BM25 ont été réglés sur les benchmarks de 13 et 25 questions, d'où l'évaluation séparée sur 10 questions hors réglage.
- Limites : requêtes en arabe plus faibles, classement imparfait de certains passages, couverture clinique incomplète pour certains médicaments. Ces résultats évaluent la récupération et le refus, pas la validité clinique des réponses.
- Retour de l'enseignant (21/11) : validé. Demandes : tableau BM25 / sémantique par question, documentation des sources, état des interactions ANSM.

---

## Semaine 3 — Ontologie et graphe de connaissances

**Objectif.** Ontologie minimale, extraction d'entités et de relations, graphe NetworkX, requêtes de démonstration.

### Réalisé
- Ontologie : `docs/ontology.md`.
- Moteur de graphe NetworkX (`MultiDiGraph`) : chargement, validation, dédoublonnage, export, statistiques ; 23 tests unitaires réussis.
- Dictionnaire des entités `data/entities.csv` : 40 DCI, noms fr/en, noms commerciaux, codes ATC.
- ANSM par règles (sans LLM) : 119 relations `MEMBRE_DE` et 62 `INTERAGIT_AVEC` avec niveau conservé, doublons miroir supprimés ; 181 triplets, 0 erreur structurelle ; `validate_triples.py`, `docs/qualite_ansm.md`.
- Extraction LLM (Groq, `gpt-oss-120b`) sur indications et contre-indications (DailyMed / EMA) : 328 triplets sur 10 antibiotiques (P4) ; 125 triplets valides sur 7 antihypertenseurs (P5 : 48 chunks, 46 appels) ; 7 antihypertenseurs pour P1 (34 chunks).
- Gold standard de 40 triplets annotés à la main.

### Résultats

**Graphe fusionné :** 631 triplets en entrée, 544 faits uniques, 429 nœuds, 544 arêtes, 0 rejeté, 0 nœud isolé, 4 conflits de niveaux détectés.

**5 requêtes de démonstration :** 36 substances ; 3 classes de la gentamicine ; indications DailyMed ; 3 contre-indications ; spironolactone ↔ inhibiteurs de l'enzyme de conversion, niveau « précaution d'emploi », source ANSM.

**Qualité de l'extraction (annoncée telle quelle) :**

| Contrôle | Résultat |
|---|---|
| Extraction LLM vs gold standard (40 triplets) | Rappel 57,5 % · Précision 21,1 % · F1 30,87 % |
| Contrôle manuel ANSM (30 triplets) | 25 conformes, 5 à revoir (portée des relations) |

**Résolution et normalisation des noms (`drug_resolver.py`, P5) : 56/56 (100 %)** sur DCI fr/en, noms commerciaux, codes ATC, noms arabes, fautes de frappe, cas ambigus et médicaments hors catalogue. 7/7 tests unitaires.

| Catégorie | Réussites |
|---|---:|
| DCI en français | 8/8 |
| DCI en anglais | 6/6 |
| Noms commerciaux | 15/15 |
| Codes ATC | 5/5 |
| Noms en arabe | 5/5 |
| Fautes de frappe | 8/8 |
| Marques ambiguës (plusieurs DCI) | 4/4 |
| Fautes proches ambiguës | 2/2 |
| Préfixes courts ambigus | 1/1 |
| Hors catalogue | 2/2 |

Statuts : `exact`, `fuzzy`, `ambiguous`, `not_found`. Un cas ambigu n'est jamais associé silencieusement à une DCI.

### Difficultés et décisions
- Retard dû aux retours sur la semaine 2.
- Appels Groq connus : 46 pour P5 (7 antihypertenseurs) ; total équipe **[À CONFIRMER]**.
- Retour de l'enseignant (28/11) : validé. Demandes : ne pas servir les faits LLM tels quels (filtre par sous-chaîne exacte), audit manuel de 30 triplets, évaluation hors réglage, total contrôlé et conflits ANSM.

---

## Semaine 4 — Règles et raisonnement multi-étapes

**Objectif.** Règles symboliques, traversées multi-sauts, pipeline de raisonnement, contrôle anti-hallucination.

### Réalisé
- L'équipe passe à 4 membres ; les tâches de P2 sont réparties (16 médicaments : 12 antalgiques/AINS, 4 antibiotiques).
- **Anti-hallucination** : filtre déterministe par sous-chaîne exacte sur les triplets LLM, puis audit manuel de 30 triplets aléatoires (`docs/anti_hallucination_proof_p4.md`).
- **Nomenclature MIPH** : `extract_nomenclature.py`, relations `CONTIENT` et `EQUIVALENT_DE` ; vérification répartie en 4 lots de 25 % ; P1 a audité 388 triplets (script d'audit, rapport CSV, cas à revoir).
- **Moteur de règles** `rules_engine.py` : héritage de classe, doublon DCI, classe/grossesse, substitution.
- **Graphe** : traversées de 2 à 3 sauts, contrat JSON `rule, path, conclusion`, niveau ANSM toujours conservé.
- **Pipeline** `reasoning_pipeline.py` : résolution d'entités, chemins du graphe, règles, RAG hybride, LLM guidé, avis de sécurité.
- Corrections de données (P1) : 95 chunks ANSM manquants ajoutés, date de version du Bisoprolol (04/2025), deux citations DailyMed de la Spironolactone.
- Extraction du lot de P2 (P5) : paracétamol, ibuprofène, diclofénac, cotrimoxazole.

### Résultats

**Contrôle anti-hallucination**

| Étape | Résultat |
|---|---|
| Filtre sous-chaîne exacte | 284 triplets → 270 validés, 14 rejetés |
| Audit manuel (30 triplets) | 26 corrects (86,7 %), 4 incomplets (13,3 %), 0 hallucination |

L'audit concerne uniquement l'échantillon et ne garantit pas l'absence totale d'erreurs.

**Extraction du lot de P2**

| Fichier | Médicaments | Chunks | Appels | Triplets valides | Rejets |
|---|---|---:|---:|---:|---:|
| `triples_llm_antalgiques_p5.jsonl` | paracétamol, ibuprofène, diclofénac | 7 | 7 | 31 | 0 |
| `triples_llm_antibiotiques_p5.jsonl` | cotrimoxazole | 3 | 3 | 16 | 0 |
| **Total** | 4 médicaments | 10 | 10 | **47** | 0 |

**Graphe final fusionné (`triples_week3_merged.jsonl`)**

| Indicateur | Valeur |
|---|---:|
| Triplets / preuves en entrée | 2 417 |
| Faits uniques (arêtes) | 2 293 |
| Nœuds | 1 620 |
| Triplets rejetés | 0 |
| Nœuds isolés | 0 |
| Conflits de niveaux d'interaction | 4 (conservés avec preuves) |

Nœuds : 40 substances, 43 classes, 280 indications, 172 contre-indications, 1 085 médicaments de marque.

| Relation | Nombre |
|---|---:|
| `CONTIENT` | 1 173 |
| `EQUIVALENT_DE` | 378 |
| `TRAITE` | 366 |
| `CONTRE_INDIQUE_DANS` | 223 |
| `MEMBRE_DE` | 119 |
| `INTERAGIT_AVEC` | 34 |

(62 triplets `INTERAGIT_AVEC` extraits en S3 contre 34 relations dans le graphe final : écart lié à la fusion / dédoublonnage **[À CONFIRMER]**.)

Les 4 paires d'interactions à plusieurs niveaux sont conservées avec leurs preuves, pour garder le contexte et la traçabilité. Les 5 requêtes de démonstration s'exécutent avec succès.

**ANSM :** 460 enregistrements réconciliés (415 interactions, 45 définitions de classes) ; date du contenu (15/09/2023) distinguée de la date de modification du PDF (07/06/2024). Exhaustivité par rapport au PDF officiel non vérifiée.

**Tests d'intégration : 15/15 PASS** (`python -m unittest discover -s tests -v`) = 8 tests W4 (mode `use_llm=False`) + 7 tests de non-régression W3. Les 8 tests W4 couvrent : multi-sauts avec niveau ANSM, héritage de classe, doublon DCI, classe/grossesse, équivalents nomenclature, fautes et ambiguïtés, absence de conclusion avec message de sécurité, refus hors catalogue / RCP absent.

**Ablation sur 12 questions difficiles** (`data/eval_reasoning_hard.json`, même modèle, température 0,1) : 6 multi-sauts, 4 pièges de précision, 2 abstention / sécurité.

| Indicateur | A : LLM seul | B : RAG hybride | C : RAG + graphe + règles |
|---|---:|---:|---:|
| Score global | 3/12 (25 %) | 6/12 (50 %) | **12/12 (100 %)** |
| Questions multi-sauts | 2/6 | 2/6 | **6/6** |
| Citations valides | 0/0 | 37/37 | 40/40 |
| Hallucinations | 1 | 0 | 0 |
| Refus / ambiguïtés bien gérés | 0/3 | 1/3 | **3/3** |

Le 100 % concerne ce jeu de 12 questions uniquement (voir le stress-test en S5).

### Difficultés et décisions
- Critères de l'audit automatique de la nomenclature trop stricts : faux signalements.
- Suite globale de 35 tests au moment du rapport P3 : 2 erreurs de dépendance / configuration.
- Retour de l'enseignant (05/12) : validé. Demandes : chiffrer la vérification MIPH (taux par lot de 25 %, script contre verdict manuel sur 30 triplets), mesurer le pipeline sur au moins 10 questions dont 5 multi-sauts (fait par l'ablation ci-dessus), résoudre les 2 erreurs de tests, les 4 paires ANSM et les 5 cas A_REVOIR.
- Remarques de conformité à corriger : dépôt après l'échéance, rubriques « Réalisé » / « Bloqué » inversées, lien de preuve absent, contribution d'un membre non documentée, déclaration précise des outils d'IA.

---

## Semaine 5 — Sources, explicabilité, application de démonstration

### Changement de plan
L'enseignant a supprimé la semaine 6. Ses livrables (interface, dépôt complet, présentation) sont intégrés à la semaine 5, échéance vendredi 11/12/2026.

### Répartition

| Membre | Livrables |
|---|---|
| P1 | `citation_conflict_manager.py` (citations vérifiées, versions, hiérarchie des sources, simulation de mise à jour 2026), `tests/test_citations_conflicts.py` ; README, `.env.example`, audit provenance / `.gitignore`, checklist de reproductibilité, journal |
| P3 | `trace_exporter.py` (`--show-trace`, audit de complétude PASS/FAIL), `docs/semaine5_traces_exemples.md`, `tests/test_trace_completeness.py` |
| P4 | `tools_clinical.py` (OpenFDA, Cockcroft–Gault, dose maximale), application Streamlit, parcours de démonstration, guide utilisateur |
| P5 | Intégration dans `reasoning_pipeline.py`, `data/eval_week5.json` (12 questions), `evaluate_week5.py` (4 KPI), non-régression, présentation finale |

### Résultats

**Modules intégrés sur `main`** : `citation_conflict_manager.py` (P1), `rules_engine.py` et `trace_exporter.py` (P3), `tools_clinical.py` (P4).

**4 KPI (12 questions, 12/12 PASS)**

| KPI | Indicateur | Résultat |
|---|---|---:|
| 1 | Validité des citations | 117/117 (100 %) |
| 2 | Résolution des conflits et versions | 3/3 (100 %) |
| 3 | Complétude des traces (6 champs : `entities_resolved`, `documents_retrieved`, `graph_paths`, `rules_triggered`, `tools_used`, `steps`) | 12/12 (100 %) |
| 4 | Succès des outils cliniques (`max_daily_dose_checker`, `cockcroft_gault_calculator`, `openfda_drug_label`) | 3/3 (100 %) |

**Tests**
- `unittest discover` : **89 tests PASS** (modules P1, P3, P4, P5, checklist du cahier des charges, refus conversationnels, cohérence des traces).
- Exécution complémentaire `pytest` : 68 réussis, 16 en échec. Cause commune : collection ChromaDB `pharmeazor_chunks` introuvable dans `data/chroma_db` (dossier non versionné, à régénérer). Problème d'environnement, indépendant de l'interface qui fonctionne en local. À corriger ou documenter avant la remise.

**Interface (`app.py`, Streamlit)** : 5 vues (Accueil, Assistant, Comparaison, Évaluation, Sources) et 5 modes (LLM seul, BM25, Embeddings, RAG hybride, raisonnement neuro-symbolique). Comparaison des réponses, métadonnées des sources, chemins du graphe, export des traces JSON et Markdown, thèmes clair / sombre.

**Scénarios de démonstration testés par P4**

| Test | Scénario | Résultat observé |
|---|---|---|
| Q1 | Interaction multi-sauts : Voltarène + Losartan | Voltarène → diclofénac ; règle d'héritage de classe ; niveau ANSM « précaution d'emploi » ; 10 citations |
| Q2 | Doublon de DCI : Doliprane + Paralgan | Les deux → paracétamol ; doublon détecté ; 6 citations |
| Q3 | Ibuprofène et grossesse | Précautions et contre-indications ; 6 citations |
| Q4 | Outils cliniques | Cockcroft–Gault : 21,26 mL/min ; alerte dose 3 500 mg/jour (patient < 50 kg) ; libellé OpenFDA de l'aspirine associé à Acepral |
| Q5 | Équivalents MIPH : Amlor | Amlor → amlodipine ; 6 équivalents enregistrés ; 16 citations |
| Q6 | Médicament fictif (Zyloxor 500 mg) | Aucune DCI trouvée ; refus de proposer une posologie |
| Q7 | Question en arabe : grossesse et ibuprofène | Médicament reconnu ; réponse structurée ; 6 citations |
| Q8 | Divergence entre sources : Voltarène + Losartan | Écart ANSM / DailyMed signalé ; absence de preuve ANPP signalée ; 18 citations |
| Q9 | Mise à jour et conflit : Losartan + Doxycycline | Aucune conclusion suffisamment étayée ; abstention, aucun document cité |

**Vérifications des fichiers locaux** : `chunks.jsonl` = 13 695 enregistrements valides (0 ligne invalide) ; `entities.csv` = 40 médicaments, 6 colonnes ; `triples_week3_merged.jsonl` = 2 417 triplets valides ; `eval_week5.json` = 12 questions ; `embeddings.npy` ≈ 19,92 Mo.
Le corpus est passé de 6 350 chunks (S2) à 13 695 (S5) : ce sont deux états successifs des données, enrichis au fil des semaines.

### Stress-test de généralisation (15 questions inédites)
Paramètres : `use_llm=False`, `use_cache=False`, `include_trace=True`.

| Groupe | Périmètre | Questions |
|---|---|---:|
| 1 | Généralisation du graphe et requêtes multilingues | 5 |
| 2 | Cas limites et périmètre du corpus | 4 |
| 3 | Outils cliniques (nouvelles valeurs) | 2 |
| 4 | Requêtes adversariales et demandes spontanées | 4 |

**Résultats :** 9/15 PASS (60 %, critères stricts) ; 10/15 jugées cliniquement sûres (66,7 %) ; aucune hallucination de dose, de niveau ANSM ni de `chunk_id`.

**Points forts :** les 5 questions du groupe 1 réussissent (multilingue FR/EN/AR, faute d'orthographe, héritage entre classes) ; les 2 tests d'outils réussissent ; refus corrects pour une molécule sans RCP clinique et une spécialité absente du catalogue.

**Limites constatées (6 questions non conformes, 4 types de comportement) :**
- demandes de prescription ou d'automédication avec une DCI connue pas toujours reconnues comme hors périmètre ;
- substance hors catalogue associée à une DCI connue : couverture partielle non signalée ;
- requêtes administratives MIPH (ex. dosages disponibles) mal mises en évidence en mode sans LLM ;
- questions sur des indications hors du spectre documentaire : relations génériques affichées au lieu d'une réponse adaptée.

### Reproductibilité
```bash
# Suite complète de non-régression
python -m unittest discover -s tests -v

# Exemple de test déterministe avec trace
python src/reasoning_pipeline.py --query "Peut-on associer du célécoxib avec du ramipril ?" --no-llm --show-trace
```
Validation depuis un clone propre du dépôt synchronisé : **[À CONFIRMER]**.

---

## Synthèse chiffrée

| Élément | Valeur |
|---|---|
| Médicaments couverts | 40 (14 ANPP, 25 DailyMed/EMA, 1 MIPH seule) |
| Corpus étranger et portails | 2 209 enregistrements (397 interactions ANSM) |
| Chunks | 6 350 (S2) → 13 695 (S5) |
| Hybride, 25 questions | Recall@5 = 92 % (23/25), MRR = 0,6647 |
| Hybride, 10 questions hors réglage | Recall@5 = 10/10, MRR = 0,7000 |
| Résolution de noms | 56/56 |
| Extraction LLM vs gold (40 triplets) | R = 57,5 %, P = 21,1 %, F1 = 30,87 % |
| Audit anti-hallucination | 26/30 corrects, 0 hallucination |
| Graphe final | 1 620 nœuds, 2 293 relations, 2 417 preuves |
| Ablation 12 questions | LLM seul 25 % · RAG hybride 50 % · RAG + graphe + règles 100 % |
| KPI S5 | 117/117 · 3/3 · 12/12 · 3/3 |
| Tests | 89 PASS (unittest) ; pytest 68 PASS / 16 FAIL (ChromaDB absent) |
| Stress-test (15 inédites) | 9/15 PASS ; 10/15 sûres |

## Limites connues

- Précision de l'extraction LLM faible (21,1 %) : les faits extraits passent par le filtre de citation exacte et ne sont pas servis tels quels.
- Les 100 % (ablation, KPI) portent sur des jeux de 12 questions préparés par l'équipe ; le stress-test sur questions inédites donne 60 %.
- Détection d'intention imparfaite (demandes de prescription avec DCI connue, substances hors catalogue, requêtes administratives MIPH).
- ANSM : exhaustivité non vérifiée par rapport au PDF officiel ; 5 cas A_REVOIR ; 4 paires à plusieurs niveaux conservées avec preuves.
- Vérification chiffrée de la nomenclature MIPH (taux par lot, script contre verdict manuel) **[À CONFIRMER]**.
- Catalogue limité à 40 DCI ; le néfopam n'a aucune source clinique.
- Requêtes en arabe moins bien récupérées (75 %).
- Les outils cliniques sont des aides techniques, pas une validation clinique.
- Une absence de relation ou d'interaction dans le graphe ne signifie jamais « sans risque ».

## Outils d'IA utilisés

- **Groq — `openai/gpt-oss-120b`** : baseline LLM seul (S1), extraction des triplets (indications et contre-indications), réponses RAG avec citations, comparaison LLM seul / RAG / RAG + graphe + règles.
- **Claude** : aide à la répartition des tâches et à la rédaction de la documentation. Détail par membre **[À CONFIRMER]**.
- **Gemini** : prévu pour la baseline S1 dans le plan, mais baseline exécutée avec Groq ; usage réel **[À CONFIRMER]**.

Les informations cliniques des réponses proviennent des passages du corpus et de leurs références, jamais de la mémoire d'un modèle.