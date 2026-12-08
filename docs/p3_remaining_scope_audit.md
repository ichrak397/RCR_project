# P3 — Audit du périmètre restant (réconcilié 2026-12-08, corrigé)

**Dépôt :** `D:\RCR_project` — **Branche :** `p3-foreign`.
**Règles respectées :** pas de commit/push/reset/clean/checkout ; corrections limitées à la documentation P3 listée ; aucun fichier de graphe partagé/médicaments P4/P5 ni `src/`/tests ni données brutes Q2 modifiés par cette passe.

---

## 1) Allocation « 25 % nomenclature »
- Non documentée comme affectation P3 formelle dans le dépôt (recherches antérieures). Le lot extraction LLM des 4 médicaments est **attribué à P5** dans `docs/evaluation_reasoning_semaine4.md` — **ne pas** le présenter comme P3 sans preuve écrite.

## 2) Portée P3 confirmée (preuves)
- **ANSM :** `validate_triples.py` → **181/181 valides, 0 invalides** (`MEMBRE_DE` 119, `INTERAGIT_AVEC` 62) (enregistrements antérieurs).
- **Rules Engine :** `src/rules_engine.py`, `tests/test_rules_engine_p3.py`, doc `docs/p3_rules_engine.md`. Familles : Inheritance, Duplicate DCI, Class/Pregnancy, Substitution. `unittest -p test_rules_engine_p3.py` → **26 tests OK** (record). Suite complète `unittest discover -s tests -v` → **41 tests OK** (record).

## 3) Nomenclature Q2 (raw)
- `data/clean/official/nomenclature_miph_p3_25.jsonl` (non suivi Git dans l’état courant) : **1356** enregistrements JSON valides, indices **1357–2712** continus sans doublons, `p3_quarter="Q2_25pct"`. SHA256 vérifié : `1e7a02a7d1413dafa5743227387fbe90af963ffaab692da59b9c20962f7d6dbd`.

## 4) Graphe nomenclature — Q2 et Retraits (état réconcilié)
- **Groupe A — 105 `chunk_id` uniques listés dans `docs/p3_q2_105_gap_investigation.md` :** réconciliation **2026-12-08** (lecture seule) : chacun résoluble par `src.extract_nomenclature.resolve_all_canonical_drug_ids` vers ≥1 `DRUG_*` canonique ; pour chacun, la clé sémantique `(BRAND_*, CONTIENT, DRUG_*)` est **déjà présente** dans `data/graph/triples_nomenclature.jsonl`. **Aucun triple ajouté** dans `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` (fichier vide). La présence sémantique ne prouve pas seule une liaison de provenance ligne-par-ligne indépendante au-delà des enregistrements du graphe.
- **Groupe B — 8 `chunk_id` ampicilline (hors Groupe A) :** `miph_retraits_row_01698, 01699, 01703, 01705, 01732, 01734, 01736, 01737` (chunks `data/chunks.jsonl` AMPICILLINE / forme sodique). Résolveur actuel → **aucun `DRUG_*` mappé** (non résolus). Non comptés dans le Groupe A. Aucun triple inventé.
- **Anciennes formulations (remplacées) :** tout texte antérieur mentionnant « 8 non résolus parmi les 105 », « 96/97 déjà représentés » comme classification de ces 105 est **inexact** ; se référer à `docs/p3_q2_retraits_supplemental_report.md` et à ce document pour l’état actuel.

## 5) Documentation P3 (état)
- `docs/p3_rules_engine.md`, `docs/p3_final_report.md`, `docs/p3_q2_105_gap_investigation.md`, `docs/p3_q2_retraits_supplemental_report.md`, `README.md` (section P3) ont été **corrigés** le 2026-12-08 pour distinguer Groupe A / Groupe B et signaler la supersession des anciens comptes numériques contradictoires.
- `docs/rapport_preuve_ansm_week3.md` : référence ANSM antérieure ; cohérente avec validations re-exécutées précédemment (181/181).

## 6) Bloquants restants (hors P3 autonome sûr)
- Intégration éventuelle de relations manquantes dans le graphe partagé ou ajustement du pipeline (`src/extract_nomenclature.py`) : **autorisation propriétaire** et procédure sauvegarde/validation ; non fait.
- Groupe B : décision **ontologie/mapping métier** requise avant toute création de triplets (ne pas inventer).
- Toute revendication P3 sur les 4 médicaments : **NON VÉRIFIÉE** (P5 documenté).

## 7) Commandes de validation exécutées (rappels)
1. `python validate_triples.py` → OK (181/181) (antérieur).
2. `python -m unittest discover -s tests -p "test_rules_engine_p3.py" -v` → OK (26) (antérieur).
3. `python -m unittest discover -s tests -v` → OK (41) (antérieur).

**Note :** cette passe de correction n’a relancé que des vérifications de cohérence documentaire ciblées (scripts temporaires sous `%TEMP%`) et non une ré-exécution complète de la suite sauf si déjà documentée.