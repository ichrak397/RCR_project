# P3 Q2 — Rapport du livrable supplémentaire `triples_nomenclature_p3_q2_retraits_supplemental.jsonl`

**Date :** 2026-12-08 (corrigé après réconciliation ligne par ligne 2026-12-08)
**Fichier :** `data/graph/triples_nomenclature_p3_q2_retraits_supplemental.jsonl` (P3, séparé ; **non modifié dans cette correction**)
**Règles respectées :** aucun fichier partagé/modèle `data/graph/triples_nomenclature.jsonl`, `data/chunks.jsonl`, fichiers P4/P5, ni `src/extract_nomenclature.py` modifiés par cette correction documentaire.

## Avertissement important (remplace les comptes antérieurs contradictoires)
Les premières versions de ce rapport et de documents associés contenaient des chiffres **contradictoires** (ex. « 8 non résolus parmi les 105 », « 96/97 déjà représentés sémantiquement » appliqués à cet ensemble). **La réconciliation la plus récente (2026-12-08, lecture seule)**, effectuée en listant les **105 `chunk_id` uniques** mentionnés dans `docs/p3_q2_105_gap_investigation.md` et en appliquant le même résolveur que `src.extract_nomenclature.resolve_all_canonical_drug_ids` (avec `data/entities.csv`, règles actuelles) puis en vérifiant la présence des clés sémantiques `(subject=BRAND_*, predicate=CONTIENT, object=DRUG_*)` dans `data/graph/triples_nomenclature.jsonl`, **supersède** ces anciens comptes. Ne pas se fier aux anciens totaux.

## Groupe A — Les 105 `chunk_id` uniques documentés dans `docs/p3_q2_105_gap_investigation.md`
- **Liste (source documentaire) :** les 105 identifiants `miph_retraits_row_*` listés dans `docs/p3_q2_105_gap_investigation.md` (ensemble unique).
- **Résolution (règles actuelles) :** pour **chacun des 105**, résolution vers **≥1** `DRUG_*` canonique via le résolveur actuel (`src.extract_nomenclature`), à partir de `brand`/`dci` (et `catalogue_dci` si présent) dans `data/chunks.jsonl`.
- **Représentation sémantique dans le graphe partagé :** pour **chacun des 105**, la clé sémantique `(BRAND_*, "CONTIENT", DRUG_*)` correspondante est **déjà présente** dans `data/graph/triples_nomenclature.jsonl` (vérification par clé sémantique).
- **Conclusion Groupe A :** **105/105** relèvent de la catégorie « **clé sémantique CONTIENT déjà représentée dans le graphe partagé** » selon cette vérification. **Aucun** de ces 105 n’est classé « non résolu » par le résolveur actuel dans cette réconciliation. **Aucun triple n’a été ajouté** au supplément pour ces cas (et le supplément reste vide).

**Important — portée de la vérification sémantique :** la présence d’une clé sémantique `(subject, CONTIENT, object)` dans le graphe partagé indique qu’une relation de ce type existe quelque part dans le graphe ; cela **ne prouve pas à lui seul** une liaison de **provenance ligne-par-ligne** indépendante pour chaque `chunk_id` du Groupe A au-delà de ce qui est déjà enregistré. Les 105 cas du rapport d’investigation restent documentés comme un ensemble analysé (reproduction/traçabilité décrite dans `docs/p3_q2_105_gap_investigation.md`) ; la correction ci-dessus ne réinterprète pas l’historique, elle **corrige les totaux erronés** précédemment publiés.

## Groupe B — 8 `chunk_id` ampicilline (séparés, **non** dans les 105 du rapport d’investigation)
Les identifiants suivants sont **explicitement exclus** du Groupe A (ils ne figurent pas dans les 105 uniques de `docs/p3_q2_105_gap_investigation.md`) :

- `miph_retraits_row_01698` (GOBEMICINA / AMPICILLINE)
- `miph_retraits_row_01699` (AMIPAC / AMPICILLINE (SOUS FORME SODIQUE))
- `miph_retraits_row_01703` (ULTRACILLIN / AMPICILLINE)
- `miph_retraits_row_01705` (TOTAPEN / AMPICILLINE)
- `miph_retraits_row_01732` (STOPAN / AMPICILLINE)
- `miph_retraits_row_01734` (ANTIBIOPENE / AMPICILLINE)
- `miph_retraits_row_01736` (PAMECIL / AMPICILLINE)
- `miph_retraits_row_01737` (ANTIBIOPENE / AMPICILLINE)

**État actuel (règles/résolveur en vigueur, réconciliation 2026-12-08) :** pour ces 8, le résolveur `resolve_all_canonical_drug_ids` retourne une liste vide (aucun `DRUG_*` canonique mappé). Aucune relation `CONTIENT` inventée ; ces cas constituent un **groupe non résolu distinct** (décision métier/ontologie/mapping requise si une couverture est souhaitée). Ils ne doivent pas être comptés comme « 8 non résolus parmi les 105 ».

## Livrable supplémentaire (`triples_nomenclature_p3_q2_retraits_supplemental.jsonl`)
- **État :** fichier présent, **0 ligne / 0 triple `CONTIENT`** (inchangé). Aucun ajout effectué (et aucune relation n’a été inventée).
- **Justification actuelle :** pour le Groupe A, les clés sémantiques cibles sont déjà présentes dans le graphe partagé ; pour le Groupe B, absence de mapping canonique. Toute intégration supplémentaire dans le graphe partagé nécessiterait une décision/approbation propriétaire (hors périmètre de cette correction documentaire).

## Ce qui reste en suspens (hors périmètre P3 sûr)
1. Intégration éventuelle des cas du Groupe B (et tout ajustement de pipeline) dans `data/graph/triples_nomenclature.jsonl` / `src/extract_nomenclature.py` : **approbation propriétaire + sauvegarde + validation** requises ; non faite.
2. La question de la **provenance ligne-par-ligne** pour certains enregistrements du Groupe A (si exigée strictement au-delà de la présence sémantique) n’est pas tranchée par ce document seul ; elle relève d’un travail d’audit/merge explicite par le propriétaire du graphe si nécessaire.

## Référence
- Rapport d’investigation principal : `docs/p3_q2_105_gap_investigation.md`
- Graphe partagé : `data/graph/triples_nomenclature.jsonl`
- Chunks : `data/chunks.jsonl`
- Résolveur : `src/extract_nomenclature.py` (fonctions utilisées en réconciliation)
