# P3 — Moteur de règles symboliques (rules_engine)

## Objectif
Implémentation P3 dans `src/rules_engine.py` : règles **déterministes** (IF-THEN), sans LLM, résultats **explicables et traçables** (`RuleResult` / `to_dict()`).

Champs principaux : `rule_id`, `rule_family` (alias `family` dans `to_dict()` selon implémentation), `if_condition`, `then_decision`, `entities`, `evidence_source_ids`, `explanation`, `status` (`PASS` | `FAIL` | `REVIEW`).

## Fichiers
- `src/rules_engine.py`
- `tests/test_rules_engine_p3.py`
- `docs/p3_rules_engine.md`

## Familles (résumé)
1. **Inheritance (P3-INH-*)** — héritage sous contraintes (`allowed_child_types_for_parent`, `permitted_properties`).
2. **Duplicate DCI (P3-DDCI-*)** — regroupement par DCI normalisé ; doublons `DRUG` → `FAIL`, marques distinctes même DCI → `PASS` attendu, etc.
3. **Class/Pregnancy (P3-CPREG-*)** — uniquement sur preuves explicites ; absence/conflit/statut non mappable → `REVIEW`, contre-indication explicite → `FAIL`, autorisé explicite → `PASS`.
4. **Substitution (P3-SUB-*)** — conservateur (même DCI/dosage/forme + preuve enregistrement algérien valide suffisante) sinon `REVIEW`/`FAIL`.

## Contrat
- `RuleResult.to_dict()` produit un dict sérialisable (champs ci-dessus).
- **Aucun `data/**/*.jsonl`** du dépôt ne contient les clés `rule`, `path`, `conclusion` pour ce moteur ; le contrat `rule/path/conclusion` décrit dans `docs/evaluation_reasoning_semaine4.md` relève du **pipeline de raisonnement** (distinct).
- Triplés graphe bruts utilisent un schéma différent (ex. `subject,predicate,object,chunk_id,source,tier,version_date,citation…`).

## Validation (2026-12-08)
- `python -m unittest discover -s tests -p "test_rules_engine_p3.py" -v` → **26 tests OK**.
- `python validate_triples.py` → **181/181 valides, 0 invalides**.
- `python -m unittest discover -s tests -v` → **41 tests OK**.

## Limites
- Entrées structurées requises ; pas d’extraction texte intégrée ici.
- Grossesse et substitution prudentes (`REVIEW` si doute).
- Lot **4 médicaments** (3 antalgiques/AINS + 1 antibiotique) : **attribué à P5** dans `docs/evaluation_reasoning_semaine4.md` (ne pas déclarer P3 sans preuve écrite).
