# Pharmeazor – Ontologie et format des triplets (Semaine 3)

**Version 1.2 – remplace la v1.1.** Contrat commun : toute modification passe par P1.  
Périmètre : 40 médicaments (14 antihypertenseurs, 14 antibiotiques, 12 antalgiques/AINS).

## 1. Identifiants

Le **type d'une entité se déduit du préfixe** de son identifiant. Tout en minuscules sans accents après le préfixe (`[a-z0-9_]`), générés par `src/ids.py`, jamais écrits à la main.

| Préfixe | Type | Format | Exemple |
|---|---|---|---|
| `DRUG_` | Substance (DCI) | `DRUG_<01..40>_<dci>` | `DRUG_13_amoxicilline` |
| `BRAND_` | Médicament enregistré (nomenclature) | `BRAND_<nom>_<dosage>_<forme>_<n_enregistrement>` | `BRAND_artiz_10mg_comprime_pellicule_secable_352_01_a_003_06_22` |
| `CLS_` | Classe (ATC ou ANSM) | `CLS_<slug>` | `CLS_ains` |
| `IND_` | Indication | `IND_<slug>` | `IND_hypertension` |
| `CI_` | Contre-indication | `CI_<slug>` | `CI_hypersensibilite` |
| `EFF_` | Effet indésirable (optionnel) | `EFF_<slug>` | `EFF_nausee` |
| `POP_` | Population (optionnel) | `POP_<slug>` | `POP_enfant` |

- `DRUG_xx` désigne **la substance active**, numérotée selon la liste des 40 médicaments. La table officielle `data/entities.csv` (P4) est la **seule référence** : numéro ↔ DCI, noms commerciaux, code ATC. Les noms anglais et les marques sont des alias résolus vers `DRUG_xx` par le module de résolution de noms (P5).
- `resolve_drug_id(nom)` dans `src/ids.py` convertit tout nom ou champ `drug` de chunk en `DRUG_xx` ; `None` = inconnu ou ambigu, à signaler.
- Pour les `BRAND_`, le numéro provient du champ `N°ENREGISTREMENT` du chunk de nomenclature.
- Pour les `IND_`, `CI_`, `EFF_`, `POP_` : ne jamais inventer l'ID à la main ; utiliser `make_id("IND", "Hypertension")`.

## 2. Relations (prédicats autorisés)

| Prédicat | Sujet → Objet | Symétrique | Production |
|---|---|---|---|
| `CONTIENT` | `BRAND_` → `DRUG_` | non | Nomenclature (P2) |
| `EQUIVALENT_DE` | `BRAND_` ↔ `BRAND_` | **oui** | Nomenclature (P2) |
| `TRAITE` | `DRUG_` → `IND_` | non | LLM, DailyMed/EMA |
| `CONTRE_INDIQUE_DANS` | `DRUG_` → `CI_` | non | LLM, DailyMed/EMA |
| `PROVOQUE` | `DRUG_` → `EFF_` | non | *optionnel, non assigné cette semaine* |
| `INTERAGIT_AVEC` | `DRUG_`/`CLS_` ↔ `DRUG_`/`CLS_` | **oui** | ANSM par règles (P3) |
| `PRECAUTION_CHEZ` | `DRUG_` → `POP_` | non | *optionnel, non assigné cette semaine* |
| `MEMBRE_DE` | `DRUG_` → `CLS_` | non | ANSM (P3), ATC (P4) |

**Relations symétriques** : on n'écrit qu'un seul sens, `subject < object` (ordre alphabétique). Le moteur de graphe remet lui-même dans le bon sens et fusionne les miroirs.

**Niveaux d'interaction** (champ `niveau`, **obligatoire** pour `INTERAGIT_AVEC`, interdit ailleurs), du plus grave au plus léger :

`contre_indication` · `association_deconseillee` · `precaution_emploi` · `a_prendre_en_compte`

Le niveau n'est jamais perdu ni adouci. Si une même paire apparaît avec plusieurs niveaux, on garde chaque niveau avec sa preuve. **Absence de relation ≠ « sans risque ».**

## 3. Format JSONL (une ligne = un triplet)

Les 8 champs communs, dans cet ordre, puis `niveau` :

```text
subject, predicate, object, chunk_id, source, tier, version_date, citation, niveau
```

| Champ | Description |
|---|---|
| `subject`, `object` | identifiants selon §1 |
| `predicate` | un des 8 prédicats du §2 |
| `chunk_id` | chunk de la semaine 2 qui contient la preuve |
| `source` | valeur exacte de `source_name` du chunk (`DailyMed`, `EMA`, `ANSM`, `ANPP`, `MIPH nomenclature`) |
| `tier` | entier 1 à 4, copié du chunk |
| `version_date` | date du document au format `AAAA-MM-JJ`, copiée du chunk |
| `citation` | phrase **exacte** copiée du chunk, non vide |
| `niveau` | obligatoire et valide si `INTERAGIT_AVEC` ; pour les autres prédicats : absent ou `""` (toute autre valeur est rejetée) |

**Important pour `tier` et `version_date`** : ces champs sont copiés du chunk, jamais écrits par le LLM (`evidence_from_chunk`). Le moteur rejette toute différence avec le chunk.

Champs facultatifs : `population`, `extractor` (`P1`…`P5`), `model` (`openai/gpt-oss-120b` pour les triplets LLM).

Les autres métadonnées (url, section, langue, date de collecte) restent dans le chunk et se retrouvent via `chunk_id`.

**JSONL est le format de référence** (les citations contiennent virgules et guillemets). Un CSV peut être généré à partir du JSONL pour lecture, jamais l'inverse.

Exemple :

```json
{"subject":"DRUG_21_losartan","predicate":"TRAITE","object":"IND_hypertension","chunk_id":"losartan_dailymed_indications_001","source":"DailyMed","tier":3,"version_date":"2024-09-15","citation":"<phrase exacte du chunk>","niveau":"","extractor":"P5","model":"openai/gpt-oss-120b"}
```

## 4. Règles de validation (appliquées par le moteur et par `validate_triples.py`)

1. Les 8 champs communs sont présents et non vides ; aucun triplet sans preuve.
2. `citation` retrouvée mot pour mot dans le chunk (minuscules, espaces normalisés).
3. Types sujet/objet conformes au prédicat (déduits des préfixes) ; numéro `DRUG_` entre 01 et 40.
4. `INTERAGIT_AVEC` : `niveau` valide parmi les 4 niveaux ; pour les autres prédicats `niveau` est absent ou `""`, toute valeur non vide est rejetée.
5. `tier` ∈ {1, 2, 3, 4} ; `version_date` au format `AAAA-MM-JJ`.
6. Le LLM n'extrait **que ce que le passage dit**, uniquement `TRAITE` et `CONTRE_INDIQUE_DANS` sur DailyMed/EMA. ANSM et nomenclature : règles uniquement.
7. `source`, `tier`, `version_date` doivent être identiques à ceux du chunk.
8. Chunks ANPP (`version_date` nul) : pas de triplets cette semaine.

## 5. Rappels

- Modèle unique `openai/gpt-oss-120b` (Groq), une clé par personne (jamais dans Git), cache obligatoire, nombre d'appels noté, réessai limité (2-3 fois) sur erreur 429.
- ~50 appels/jour/personne : tester sur 3 médicaments, puis étaler mardi et mercredi.
- Une branche par membre, merge par pull request. Textes envoyés au modèle : publics uniquement.
- Fichiers à livrer : `data/graph/triples_*.jsonl` (voir répartition), `data/entities.csv` (P4).
