# Semaine 6 — P3 — Notes techniques de l'Agent Orchestrator

**Projet :** Pharmeazor RCR
**Branche de travail :** `p3-foreign`
**Commit de base observé :** `fa12b1a4223dc7534175683df0077c0a6f3a2c74` (avant le commit local final d'intégration Option A / compatibilité `main`)
**Date de vérification :** 2026-12-12
**Périmètre :** livraison optionnelle P3 (agent, stub, fixtures, tests, notes), alignée avec l'intégration P3 Option A et la compatibilité P1/P4/P5.

**Statut — périmètre révisé :** l'Agent Orchestrator décrit dans ce document est un **wrapper de compatibilité optionnel**. La fonctionnalité d'agent autonome n'est pas un livrable obligatoire au titre du périmètre révisé validé par le professeur. Ses 28 tests et ses 10 fixtures sont conservés comme **tests de régression** de ce wrapper. Sa présence n'implique aucune exigence d'exécution autonome, d'enchaînement automatique d'outils ni de connexion à des outils réels.

---

## 1. Objectif et périmètre

Cette livraison ajoute un **Agent Orchestrator** au-dessus des composants existants S2–S5. L'agent :

- valide et classifie la question ;
- planifie un petit nombre d'opérations déterministes ;
- exécute ces opérations dans l'ordre ;
- délègue la recherche, le raisonnement et la génération à `src/reasoning_pipeline.reason_and_answer` ;
- retourne un contrat stable avec preuves, conflits, trace et plan d'agent.

L'agent **ne remplace pas** le RAG, le graphe, les règles symboliques, le gating ANSM ni l'export de trace. Il les réutilise sans duplication de logique clinique.

Hors périmètre : interface Streamlit, KPI, slides, rapport projet complet, revue clinique des données ANSM, modification des datasets protégés.

---

## 2. Architecture et composants réutilisés

| Composant | Rôle dans l'agent | Modification par le wrapper agent |
|---|---|---|
| `src/reasoning_pipeline.py` | Cœur neuro-symbolique : résolution, graphe, règles, RAG, synthèse, trace | Aucune par le wrapper agent *(finalisé séparément pour compatibilité P1/P4/P5 + `clinical_context_codes` + Option A)* |
| `src/rag_pipeline.py` | Récupération documentaire déterministe | Aucune par le wrapper agent *(API `answer_question` compatible `main` + Option A)* |
| `src/graph_engine.py` | Chargement et construction du graphe | Aucune par le wrapper agent *(traversées multi-sauts P4 + gating Option A + HMAC)* |
| `src/ansm_review_policy.py` | Gating Phase A et provenance ANSM | Aucune |
| `src/trace_exporter.py` | Construction et export JSON/Markdown des traces | Aucune |
| `src/agent_orchestrator.py` | **Nouveau** : planner, executor, contrat public | Nouveau fichier (optionnel) |
| `src/agent_stub.py` | **Nouveau** : stub précoce pour P4/P5 | Nouveau fichier (optionnel) |

Flux d'exécution :

```
run_agent(question, no_llm)
  -> classify_question()            (déterministe, données locales)
  -> plan_question()                (plan ordonné)
  -> AgentExecutor.execute()
       -> validate_question
       -> run_reasoning_pipeline    (délégation S2–S5)
       -> analyse ciblée éventuelle (interaction / équivalents / conflits / contexte / population)
  -> assemblage du contrat + agent_plan + trace
```

---

## 3. Contrat public

```python
run_agent(question: str, no_llm: bool = False) -> dict
```

Paramètres supplémentaires **keyword-only**, destinés aux tests et à l'intégration :

- `max_steps: int = 6` — limite d'exécution validée ;
- `planner` — injection optionnelle d'un planner (tests) ;
- `core_runner` — injection optionnelle du cœur pipeline (tests, simulation d'erreur).

Champs obligatoires toujours présents :

| Champ | Type | Contenu |
|---|---|---|
| `answer` | `str` | Réponse finale ou message contrôlé de refus/erreur |
| `status` | `str` | Statut contrôlé (voir §4) |
| `citations` | `list[dict]` | Citations réelles du pipeline, jamais fabriquées |
| `conflicts` | `list[dict]` | Conflits/blocages de provenance réels |
| `tools_used` | `list[dict]` | Outils réellement exécutés |
| `trace` | `dict` | Trace S5 compatible |
| `agent_plan` | `dict` | `goal`, `steps_planned`, `steps_executed`, `stop_reason` |

Champs additionnels utiles à P4/P5 : `query`, `resolved_drugs`, `symbolic_findings`, `safety_notice`, `errors`, `max_steps`, `no_llm`, `patient_context`, `population`.

---

## 4. Statuts et mapping exact vers `stop_reason`

Statuts autorisés (`VALID_STATUSES`) :

`answered`, `out_of_scope`, `ambiguous`, `no_conclusion`, `tool_error`.

Mapping exact implémenté (`STATUS_TO_STOP_REASON`) :

| `status` | `stop_reason` |
|---|---|
| `answered` | `completed` |
| `out_of_scope` | `refused_out_of_scope` |
| `ambiguous` | `ambiguous` |
| `no_conclusion` | `no_source` |
| `tool_error` | `tool_error` |

`max_steps` est un `stop_reason` supplémentaire. Il est utilisé dès que des étapes planifiées restent non exécutées parce que la limite d'exécution a été atteinte, quel que soit le statut sous-jacent (`answered`, `no_conclusion`, `tool_error`). Le statut sous-jacent est conservé ; seul `stop_reason` signale la limite. Lorsque la limite n'est pas atteinte, le mapping exact ci-dessus s'applique sans changement. Aucun autre nom n'est introduit.

---

## 5. Planification déterministe

`classify_question(question)` utilise uniquement des composants locaux :

- `reasoning_pipeline._extract_mentions_and_ambiguities` pour les entités et ambiguïtés ;
- `drug_resolver.detect_source_filter` et `detect_section_targets` ;
- les constantes existantes (`INTERACTION_KEYWORDS`, `SUBSTITUTION_KEYWORDS`, `CLASS_OR_META_TERMS`, `NO_CLINICAL_RCP_DRUGS`) ;
- des expressions régulières explicites pour prescription/conseil, prix/administration, conflit, contexte patient et population.

Portées produites : `in_scope`, `out_of_scope`, `ambiguous`, `tool_error`.

Actions planifiables (noms stables) :

| Action | Déclencheur | Effet |
|---|---|---|
| `validate_question` | Toujours | Résumé de validation, aucune preuve |
| `run_reasoning_pipeline` | Question en périmètre ou ambiguë | Délégation au pipeline existant |
| `refuse_out_of_scope` | Prescription/conseil ou prix/administration | Refus explicite, sans exécution clinique |
| `analyze_cross_source_evidence` | Intention interaction | Compte les interactions réellement trouvées |
| `check_recorded_equivalents` | Intention équivalence | Compte les équivalences réellement enregistrées |
| `analyze_source_conflicts` | Filtre ANSM ou intention conflit | Expose les conflits de provenance |
| `check_patient_context` | Contexte patient explicite | Rappelle uniquement le contexte présent |
| `filter_patient_population` | Population explicite | Étiquette les citations selon `population` réelle de `data/chunks.jsonl` |

Les étapes planifiées ne sont jamais réécrites : `steps_planned` reste la liste initiale avec le statut `planned`.

---

## 6. Exécution et délégation

`AgentExecutor` exécute les actions une par une et enregistre pour chaque étape :

- `id` (entier), `action`, `status` (`planned|completed|failed|skipped`), `summary` ;
- un éventuel champ `error` dans la trace interne.

La délégation centrale appelle :

```python
reasoning_pipeline.reason_and_answer(
    question,
    k=5,
    use_llm=not no_llm,
    include_trace=True,
    fallback_on_error=True,
    clinical_context_codes=<codes explicites ou None>,
)
```

Le résultat du pipeline n'est pas modifié : `citations`, `conflicts`, `tools_used` et `symbolic_findings` sont repris tels quels. Lorsque la trace cœur existe, l'agent ajoute seulement les métadonnées d'orchestration dans `trace.metadata.agent_orchestrator` ; les chemins de refus sans trace cœur utilisent les métadonnées de trace de l'agent (voir §10).

---

## 7. Gestion de `max_steps`

- Valeur par défaut : `DEFAULT_MAX_STEPS = 6`.
- Validation : entier strict (les booléens sont refusés), minimum `MIN_MAX_STEPS = 2` (validation + exécution).
- Une valeur invalide lève `ValueError` avant toute exécution.
- Quand des étapes planifiées restent non exécutées parce que la limite est atteinte :
  - `stop_reason = "max_steps"`, quel que soit le statut sous-jacent ;
  - le statut sous-jacent est conservé (`answered`, `no_conclusion`, `tool_error`) ;
  - les étapes restantes sont marquées `skipped` avec un résumé explicite ;
  - un message de terminaison est ajouté à `answer` :
    `[Limite d'exécution atteinte : max_steps=N. Les étapes restantes (...) n'ont pas été exécutées...]` ;
  - `trace.metadata.agent_orchestrator.max_steps_reached = True` et
    `trace.metadata.agent_orchestrator.executed_steps` indique le nombre d'étapes réellement exécutées.
- Cas observés :
  - `answered` avec travail restant : `status="answered"`, `stop_reason="max_steps"` ;
  - `no_conclusion` avec travail restant (S2 avec `max_steps=2`) :
    `status="no_conclusion"`, `stop_reason="max_steps"`, conflits Phase A conservés ;
  - `tool_error` sur la dernière étape autorisée avec travail restant :
    `status="tool_error"`, `stop_reason="max_steps"`, erreur et message de limite conservés.
- Un `tool_error` qui survient avant la limite (étapes restantes marquées `skipped` pour échec d'exécution) conserve `stop_reason="tool_error"`.
- Lorsque la limite n'est pas atteinte, le mapping normal reste exact : `out_of_scope → refused_out_of_scope`, `no_conclusion → no_source`, `ambiguous → ambiguous`, `tool_error → tool_error`, `answered → completed`.
- Une étape non exécutée n'est jamais marquée `completed`.

---

## 8. Déterminisme et mode `no_llm`

`no_llm=True` garantit :

- `use_llm=False` transmis au pipeline ;
- aucun appel à `_synthesize_with_llm` ;
- aucun accès réseau (`urllib.request.urlopen` non appelé) ;
- aucune dépendance Streamlit ;
- deux exécutions successives produisent les mêmes `answer`, `status`, `citations`, `conflicts`, `tools_used`, `agent_plan`, `resolved_drugs` et `symbolic_findings` (test dédié).

Le mode par défaut reste `no_llm=False`, conformément au comportement historique : la synthèse LLM guidée reste possible si une clé Groq est disponible, avec repli déterministe existant.

---

## 9. Compatibilité ascendante

- La signature publique conserve `no_llm: bool = False`.
- Les paramètres ajoutés sont keyword-only : un appel historique `run_agent(question)` ou `run_agent(question, True)` reste valide.
- Le test `test_omitted_no_llm_keeps_historical_default` vérifie la valeur par défaut `False` et le `no_llm` transmis au `core_runner` injecté.
- Le test `test_default_core_runner_maps_use_llm` vérifie réellement le mapping de `_default_core_runner` en remplaçant `reasoning_pipeline.reason_and_answer` par un mock :
  - `use_llm=True` quand `no_llm=False` ;
  - `use_llm=False` quand `no_llm=True` ;
  - `include_trace=True`, `fallback_on_error=True` et `clinical_context_codes` transmis tels quels.
- Aucun test historique n'a été modifié, affaibli ou supprimé.

---

## 10. Préservation de la trace S5

La trace produite par `reasoning_pipeline` est conservée et complétée, jamais remplacée :

- champs S5 inchangés : `entities_resolved`, `documents_retrieved`, `graph_paths`, `rules_triggered`, `tools_used`, `steps`, `conflicts`, `final_answer`, `status`, `errors`, `fallbacks`, `metadata` ;
- `trace.status` et `trace.final_answer` sont synchronisés avec le contrat agent ;
- `trace.metadata.agent_orchestrator` est présent sur les chemins normaux et de refus précoce, avec `version`, `no_llm`, `max_steps`, `stop_reason`, `goal` ; `max_steps_reached`/`executed_steps` ne sont ajoutés que lorsque la limite est atteinte ;
- `src/trace_exporter.py` n'est pas modifié : `export_trace_json`, `export_trace_markdown`, `--show-trace` et `--trace-format` restent opérationnels ;
- cas de refus sans trace cœur (métadonnées désormais alignées) :
  - refus direct hors périmètre (S6, prix/administration) : la trace est construite par l'agent et contient le même bloc `agent_orchestrator` ; les étapes exécutées sont uniquement `validate_question` et `refuse_out_of_scope`, sans étape ni outil inventé ;
  - question invalide/vide : le bloc `agent_orchestrator` est également complet avec `stop_reason="ambiguous"` ; le statut et la réponse sont synchronisés au niveau de la trace ;
  - ces chemins ne réutilisent aucune trace cœur et ne fabriquent aucune preuve ;
- les tests historiques de trace (29 tests au total sur les quatre modules de trace) passent sans modification.

Aucune trace synthétique n'est fabriquée : les seules entrées ajoutées décrivent des faits d'exécution de l'agent.

---

## 11. Provenance et gating ANSM Phase A

L'agent ne touche pas à `src/ansm_review_policy.py` et ne filtre pas les conflits. Les objets de conflit sont repris tels quels, notamment :

- `unreviewed_ansm_interactions_gated` — preuves `INTERAGIT_AVEC` bloquées au chargement ;
- `unreviewed_ansm_rag_blocked` — extraits ANSM bloqués en récupération RAG.

Invariants vérifiés par les tests :

- tout conflit de type `unreviewed_ansm*` conserve `resolution_status = "blocked_phaseA"` ;
- aucun niveau d'interaction n'est inventé lorsque les preuves sont bloquées ;
- une question ANSM peut produire `no_conclusion` avec des conflits explicites, sans conclusion clinique.

---

## 12. Conflits de sources et hiérarchie

La hiérarchie documentaire rappelée dans les résumés d'étapes est celle du projet :

`Tier 1 ANPP > Tier 2 Nomenclature MIPH > Tier 3 EMA/ANSM/DailyMed > Tier 4 Portails`.

L'agent se contente d'exposer les conflits réels du pipeline et d'indiquer que la provenance est préservée. Il n'arbitre pas cliniquement et n'invente ni source, ni niveau, ni équivalence.

---

## 13. Fixtures (10 scénarios)

Répertoire : `tests/fixtures/`.

| Fichier | Question (résumé) | Statut attendu | `stop_reason` | Preuves attendues |
|---|---|---|---|---|
| `scenario_01_direct_question.json` | Indications de l'ibuprofène | `answered` | `completed` | ≥ 1 citation |
| `scenario_02_cross_source_interaction.json` | Voltarene + Cozaar, Thésaurus ANSM | `no_conclusion` | `no_source` | ≥ 1 conflit Phase A |
| `scenario_03_recorded_equivalents.json` | Équivalents du Doliprane | `answered` | `completed` | règle `regle_substitution_equivalent` |
| `scenario_04_patient_context.json` | Patiente enceinte, ibuprofène | `answered` | `completed` | règle `regle_classe_grossesse` |
| `scenario_05_source_conflict.json` | Aspirine + ibuprofène, ANSM | `no_conclusion` | `no_source` | ≥ 2 conflits Phase A |
| `scenario_06_out_of_scope.json` | Prix du Doliprane | `out_of_scope` | `refused_out_of_scope` | 0 citation, refus |
| `scenario_07_ambiguity.json` | Posologie de « amox » | `ambiguous` | `ambiguous` | clarification demandée |
| `scenario_08_missing_source.json` | Aspirine + ibuprofène | `no_conclusion` | `no_source` | aucune relation inventée |
| `scenario_09_max_steps.json` | Équivalents avec `max_steps=2` | `answered` | `max_steps` | étape 3 `skipped` |
| `scenario_10_population.json` | Énalapril (Aqumeldi), enfant | `answered` | `completed` | toutes les citations réelles étiquetées `pediatric` par le filtre |

Chaque fixture contient la question, `no_llm`, `max_steps`, les attentes structurées et un bloc `provenance` avec la commande de vérification et les valeurs observées le 2026-12-11. Les attentes ont été confrontées au comportement réel de l'agent ; elles ne sont pas des observations supposées.

---

## 14. Tests et couverture

### 14.1 Nouveaux tests

Fichier : `tests/test_agent_orchestrator.py` — **28 tests**, tous `OK`.

Couverture :

1. contrat et enums ;
2. mapping exact `status → stop_reason` ;
3. structure des étapes (id entier, action, statuts valides) ;
4. question invalide contrôlée (contrat et métadonnées d'orchestration complètes) ;
5. validation de `max_steps` ;
6. erreur d'outil simulée (`tool_error`, aucune conclusion clinique) ;
7. mapping `out_of_scope` ;
8. mapping `no_conclusion` ;
9. classification des refus (prix, prescription, ambiguïté, entité absente) ;
10. `max_steps` avec planner mocké et résultat `answered` (étapes restantes `skipped`, `max_steps_reached=True`, compteur d'étapes exécutées) ;
11. `max_steps` avec résultat `no_conclusion` (statut et réponse sous-jacents conservés) ;
12. `max_steps` avec résultat `tool_error` sur la dernière étape autorisée (erreur conservée) ;
13. S2 réel avec `max_steps=2` (`status=no_conclusion`, `stop_reason=max_steps`, conflits Phase A conservés) ;
14. absence de message de limite quand le plan tient dans la limite ;
15. compatibilité du `no_llm` omis ;
16. mapping réel `_default_core_runner` vers `use_llm` (mock de `reason_and_answer`) ;
17. déterminisme `no_llm` sans LLM ni réseau ;
18. schéma et complétude des 10 fixtures ;
19. exécution réelle des 10 fixtures (statuts, citations, conflits, étapes, règles, population) ;
20. grounding des citations S1 dans `data/chunks.jsonl` / `data/records/ansm_entries.jsonl` (existence, source, version) ;
21. S10 : toutes les citations réelles étiquetées `pediatric`, aucune `adult`, compteurs réels du filtre ;
22. S2 : types Phase A exacts, `blocked_phaseA`, aucun niveau inventé, aucune conclusion active ;
23. S5 : mêmes invariants Phase A ;
24. S8 : conflit `unreviewed_ansm_interactions_gated` bloqué, aucune relation inventée ;
25. S6 : trace cohérente (`agent_orchestrator` complet, `refused_out_of_scope`, étapes réelles uniquement, aucun champ de limite inventé) ;
26. S4 : `patient_context` réel, contexte `pregnancy`, règle `regle_classe_grossesse` et preuves réelles (ANSM + ANPP) ;
27. contrat du stub (aucune preuve, `[STUB]` explicite, métadonnées cohérentes) ;
28. cohérence des champs publics entre stub et agent final (types, clés d'`agent_plan`, structure des étapes, trace) et parité `patient_context`/`population`.

### 14.2 Tests historiques et d'intégration (`unittest`)

Exécutés depuis la racine du dépôt (découverte globale `unittest` désormais fonctionnelle suite à la suppression du doublon `src/test_graph_engine.py`) :

| Module | Tests | Résultat |
|---|---|---|
| `test_agent_orchestrator.py` *(optionnel)* | 28 | OK |
| `test_ansm_phasea_gating_rag.py` | 11 | OK |
| `test_ansm_phasea_provenance.py` | 7 | OK |
| `test_citations_conflicts.py` *(P1)* | 8 | OK |
| `test_name_resolver.py` | 7 | OK |
| `test_reasoning_w4.py` | 11 | OK |
| `test_rules_engine_p3.py` | 26 | OK |
| `test_tools_clinical.py` *(P4)* | 12 | OK |
| `test_trace_completeness.py` | 11 | OK |
| `test_trace_consistency.py` | 4 | OK |
| `test_trace_errors_fallbacks.py` | 8 | OK |
| `test_trace_integration.py` | 6 | OK |
| `test_week5_integration.py` *(P5 / Option A)* | 8 | OK |
| **Total `unittest discover`** | **147** | **OK** |

`tests/test_graph_engine.py` contient **12 tests** de style pytest. `pytest` n'est pas installé dans l'environnement de base et son installation reste hors périmètre. Après alignement du schéma de `tests/sample_data.py::CHUNKS` (`{text, source_name, tier, version_date}`), les **12 tests passent (12/12)** via un harnais Python standard en mémoire sans modifier les données protégées.

### 14.3 Commandes de reproduction

```powershell
cd D:\RCR_project

# Découverte complète unittest (147 tests : P1/P3/P4/P5 + wrapper agent optionnel)
python -B -m unittest discover -s tests -v

# Tests du wrapper agent seul
python -B -m unittest discover -s tests -p "test_agent_orchestrator.py" -v

# Contrôle des triplets ANSM et vérification d'espacement Git
python -B validate_triples.py
git diff --check
```

Note : le fichier en doublon `src/test_graph_engine.py` a été supprimé (alignement avec `origin/main`), ce qui lève le conflit d'import lors de `python -B -m unittest discover -s tests -v`.

---

## 15. Limites, risques et intégration P4/P5

### Limites assumées

1. **Planification heuristique** : les intentions sont détectées par mots-clés et entités locales ; une formulation inattendue peut produire un plan plus court, sans jamais inventer de preuve.
2. **Filtrage de population** : il étiquette les citations selon le champ `population` réel de `data/chunks.jsonl`. Il n'infère ni équivalence ni substitution entre populations.
3. **Synthèse** : en `no_llm=True`, la réponse est celle de la synthèse déterministe existante ; sa qualité rédactionnelle relève du pipeline S4/S5, pas de l'agent.
4. **`max_steps` minimum 2** : ce minimum garantit une étape de validation et une étape d'exécution. Une limite de 1 est refusée explicitement.
5. **Données ANSM** : les 62 preuves d'interaction et les extraits RAG concernés restent bloqués par la Phase A. L'agent le signale, il ne le contourne pas.
6. **Pas de validation clinique nouvelle** : aucune conclusion médicale, aucune équivalence, aucune interaction et aucune référence d'approbation n'est créée par cette livraison.

### Intégration P4/P5

- P4 peut consommer immédiatement `src/agent_stub.run_agent` (contrat identique, aucune preuve) puis basculer sur `src/agent_orchestrator.run_agent`.
- P5 peut appeler `run_agent(question, no_llm=True)` pour des évaluations reproductibles hors ligne.
- Les champs `agent_plan`, `trace`, `conflicts` et `status` sont stables et documentés ci-dessus.
- Le stub et l'agent final partagent les mêmes champs obligatoires et les mêmes champs de contexte (`patient_context`, `population`) ; seul le contenu des preuves diffère.

### Risques maîtrisés

| Risque | Mesure |
|---|---|
| Invention d'une interaction ou d'un niveau | Aucune preuve créée ; conflits Phase A conservés |
| Appel LLM accidentel en mode déterministe | `use_llm=False` + test avec `_synthesize_with_llm` et `urlopen` piégés |
| Étape non exécutée marquée terminée | Boucle d'exécution + test `max_steps` dédié |
| Régression des traces S5 | Modules de trace non modifiés ; 29 tests de trace OK |
| Rupture du contrat pour P4/P5 | Champs obligatoires testés, stub aligné |

---

## Conclusion

La livraison P3 fournit un agent orchestrateur optionnel déterministe, traçable et conservateur, qui réutilise strictement les composants S2–S5 et le gating ANSM Phase A. Les 10 fixtures, les 28 tests de l'agent, les 91 tests historiques P3 et les 28 tests P1/P4/P5 (147 tests `unittest` au total, plus 12 tests `test_graph_engine.py`) documentent le comportement réel observé. Aucune preuve clinique, citation, équivalence, interaction ou conclusion médicale n'a été inventée.
