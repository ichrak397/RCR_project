# P3 — Moteur de règles symboliques (rules_engine)

## Objectif
Ce document décrit l’implémentation P3 du moteur de règles symboliques de Pharmeazor (`src/rules_engine.py`). Le moteur applique des règles **déterministes** (IF-THEN explicites), **sans LLM**, pour produire des résultats **explicables et traçables**.

Chaque résultat de règle contient au minimum :
- **rule_id** et **rule_family**
- **if_condition** (condition IF évaluée, texte explicite)
- **then_decision** (décision THEN)
- **entities** (entités concernées)
- **evidence_source_ids** (IDs de preuves/sources)
- **explanation** (explication lisible)
- **status** : `PASS` | `FAIL` | `REVIEW`

Statuts (convention P3) :
- `PASS` : la règle est satisfaite selon les preuves/entrées fournies.
- `FAIL` : la règle est violée / la décision est interdite par la règle (ex. duplication substance, substitution invalide).
- `REVIEW` : information manquante, preuve insuffisante, conflit, ou cas ambigu → **aucune inférence non étayée**.

## Fichiers
- Implémentation : `src/rules_engine.py`
- Tests : `tests/test_rules_engine_p3.py`
- Documentation : `docs/p3_rules_engine.md`

## Familles de règles

### 1) Inheritance (Héritage)
Fonction : `check_inheritance_rule(...)`

**But** : vérifier qu’une entité enfant hérite uniquement des propriétés autorisées par l’ontologie/projet, sous un parent donné.

**IF (évalué)** :
- `child_id`, `parent_id`, `child_type`, `parent_type` sont fournis.
- Des contraintes sont fournies : `allowed_child_types_for_parent` (liste) et `permitted_properties` (liste).
- `child_properties` (propriétés proposées/héritées) est fourni (peut être vide).

**THEN** :
- `PASS` si `child_type` est autorisé pour `parent_type` **et** toutes les `child_properties` sont dans `permitted_properties`.
- `FAIL` si `child_type` non autorisé **ou** si une propriété non permise est présente.
- `REVIEW` si des entrées requises manquent (IDs/types) ou si l’allowlist/listes permises ne sont pas spécifiées alors que nécessaire.

**Sortie** : `RuleResult` (dict via `to_dict()`).

**Exemple (PASS)** :
- parent `DRUG_01_paracetamol` (type `DRUG`) autorise enfants `BRAND`
- propriétés permises `{dosage, form, registration_number}`, enfant propose `{dosage, form}` → `PASS`.

### 2) Duplicate DCI
Fonction : `check_duplicate_dci_rule(records=[...], evidence_sources=[...]) -> List[RuleResult]`

**But** : détecter les doublons de DCI. Éviter de créer des entités de substance active en double ; préserver les marques/enregistrements distincts si pertinent.

**Entrée `records` (dict)** (champs usuels) :
- `entity_id`, `entity_type` (`DRUG` | `BRAND` | `PRODUCT` | autre), `dci` ou `dci_fr`, `registration_number` (optionnel).

**IF (évalué)** :
- Regroupement par DCI normalisé (minuscules, espaces normalisés).
- Analyse par groupe : présence de plusieurs entités de type `DRUG` pour le même DCI ? présence de plusieurs enregistrements non-DRUG pour le même DCI ?

**THEN** :
- Si DCI manquant sur un/plusieurs enregistrements → `REVIEW` (P3-DDCI-001).
- Si **>=2** enregistrements `entity_type == DRUG` partagent le même DCI → `FAIL` (doublon d’entité substance active) (P3-DDCI-002).
- Si plusieurs enregistrements **non-DRUG** partagent le même DCI → `PASS` (même DCI attendu : marques/enregistrements distincts à préserver) (P3-DDCI-003).
- Si un seul enregistrement → `PASS` (P3-DDCI-004).
- Autres compositions ambiguës → `REVIEW` (P3-DDCI-005).

**Exemple (FAIL)** : deux `DRUG_*` avec le même DCI normalisé → `FAIL`.

### 3) Class/Pregnancy (Classe / Grossesse)
Fonction : `check_class_pregnancy_rule(...)`

**But** : appliquer des règles documentées de grossesse liées à une classe/substance **uniquement** sur preuves explicites. Ne jamais inventer de contre-indication, ne jamais déduire la sécurité d’une absence d’info.

**IF (évalué)** :
- `substance_id/substance_label`, `drug_class`, `pregnancy_status` (optionnel), `pregnancy_evidence` (liste), `conflicting_evidence` (bool), `evidence_sources`.

**THEN** :
- Si `pregnancy_evidence` vide/absent → `REVIEW` (aucune inférence). (P3-CPREG-001)
- Si `conflicting_evidence == True` → `REVIEW`.
- Si preuve explicite indique contre-indication grossesse (statut mappé ex. `contraindicated`) → `FAIL` (décision contre-indiquée **selon preuve**).
- Si preuve explicite indique autorisé/compatible (`allowed/permitted`) → `PASS` (avec rappel de respecter conditions de la source).
- Si preuve explicite indique prudence (`caution/warning`) → `REVIEW`.
- Si preuve présente mais statut manquant/non mappable → `REVIEW`.

**Important** : toute décision s’appuie sur `pregnancy_evidence`/`evidence_sources` fournis ; en cas de doute → `REVIEW`.

### 4) Substitution
Fonction : `check_substitution_rule(product_a, product_b, evidence_sources=[...])`

**But** : vérifier si deux produits enregistrés peuvent être considérés interchangeables **selon les règles du projet** (conservateur).

**Conditions minimales (toutes requises pour `PASS`)** :
1. Même DCI (normalisé)
2. Même dosage (normalisé)
3. Même forme pharmaceutique (normalisé)
4. Preuve d’enregistrement algérien **valide** pour **les deux** produits (ex. `registration_valid=True` **et** numéro d’enregistrement ou IDs de preuve d’enregistrement présents)

**IF (évalué)** : comparaison des champs extraits (`dci/dci_fr`, `dosage/dose`, `form/pharmaceutical_form/forme`, `registration_valid`, `registration_number/n_enregistrement`, preuves associées).

**THEN** :
- Si champs requis manquants/inconnus → `REVIEW`.
- Si DCI différent → `FAIL`.
- Si dosage différent → `FAIL`.
- Si forme différente → `FAIL`.
- Si preuve d’enregistrement valide insuffisante pour l’un ou l’autre → `FAIL` ou `REVIEW` selon le cas (pas d’interchangeabilité déclarée).
- Si toutes les conditions sont satisfaites → `PASS` (et les IDs d’enregistrement/preuves sont ajoutés dans `evidence_source_ids`).

**Rappel** : ne jamais déclarer des produits interchangeables si une condition n’est pas établie.

## Structure d’entrée/sortie (résumé)
- `RuleResult.to_dict()` retourne un dict JSON-serializable avec les champs ci-dessus.
- `evidence_source_ids` est construit à partir de dicts de preuves contenant par ex. `chunk_id`, `provenance_id`, `source_name/source`, `url`, `version_date`, `citation` (selon disponibilité).

## Traçabilité et explicabilité
- Chaque résultat inclut `if_condition` (ce qui a été évalué) et `explanation` (pourquoi PASS/FAIL/REVIEW).
- `evidence_source_ids` référence les preuves fournies (chunks, provenance, sources). L’absence de preuve conduit généralement à `REVIEW` (notamment grossesse, substitutions incomplètes).

## Couverture des tests (actuelle)
`tests/test_rules_engine_p3.py` couvre :
- **Inheritance** : positif, type interdit (négatif), info manquante (REVIEW), propriété non permise (FAIL).
- **Duplicate DCI** : pas de doublon (PASS), deux `DRUG` même DCI (FAIL), marques distinctes même DCI (PASS), DCI manquant (REVIEW).
- **Class/Pregnancy** : autorisé avec preuve (PASS), contre-indication explicite (FAIL), preuve absente (REVIEW), preuve contradictoire (REVIEW).
- **Substitution** : équivalence valide (PASS), dosage différent (FAIL), enregistrement invalide/insuffisant (FAIL/REVIEW), info manquante (REVIEW).

## Limites
- Les règles dépendent des **entrées structurées** fournies par l’appelant (pas d’extraction automatique depuis textes bruts dans ce module).
- Les mappings “statut grossesse” sont volontairement conservateurs et nécessitent des preuves explicites ; tout cas ambigu → `REVIEW`.
- Ce moteur ne remplace pas une validation réglementaire/clinique humaine : il fournit un support déterministe, explicable et traçable.
- La vérification du **batch nomenclature 25% P3** n’est pas réalisée ici si l’allocation exacte n’est pas fournie (hors périmètre tant que non établi).