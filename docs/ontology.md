# Pharmeazor – Ontologie minimale et format des triplets (Semaine 3)

Version 1.0 – publiée le dim. 22/11/2026 par P1 (chef d'équipe).
**Ce document est le contrat commun de la semaine 3. Toute modification passe par P1.**

Périmètre : 40 médicaments (14 antihypertenseurs, 14 antibiotiques, 12 antalgiques/AINS).
Sources : DailyMed, EMA, ANSM, nomenclature officielle.

---

## 1. Types d'entités (nœuds)

| Type | Préfixe d'ID | Définition | Qui le produit |
|---|---|---|---|
| `Medicament` | `med:` | Produit enregistré : nom commercial + dosage + forme | P2 (nomenclature) |
| `Substance` | `sub:` | Substance active, identifiée par sa DCI | P4 (dictionnaire) |
| `Classe` | `cls:` | Groupe de substances (classe ATC ou classe ANSM) | P3 (ANSM), P4 (ATC) |
| `Indication` | `ind:` | Maladie ou symptôme pour lequel le médicament est autorisé | LLM |
| `ContreIndication` | `ci:` | Situation où le médicament ne doit pas être utilisé | LLM |

Choix volontaires :
- Pas de nœud « Source » : la source est une **preuve attachée au triplet**, pas une entité.
- Pas de nœud « EffetIndesirable » ni « Posologie » cette semaine (facultatif au cahier des charges, hors périmètre).
- Les indications et contre-indications se rattachent à la **Substance** (les notices DailyMed/EMA parlent de la substance). Si la notice est celle d'un produit précis (ex. Aqumeldi), on renseigne l'attribut `medicament` du triplet (voir §3).

### Propriétés des entités

**Medicament** (`med:`)
- `id`, `label` (nom commercial), `dosage`, `forme`, `voie`, `code_enregistrement`, `laboratoire` (optionnel), `aliases` (liste)

**Substance** (`sub:`)
- `id`, `label` (DCI française), `dci_en` (DCI anglaise), `atc` (code ATC le plus précis, 7 caractères), `classe_projet` (`antalgique_ains` | `antibiotique` | `antihypertenseur`), `aliases` (liste : noms commerciaux, variantes, fautes courantes)

**Classe** (`cls:`)
- `id`, `label`, `systeme` (`ATC` | `ANSM`), `code` (code ATC si `systeme = ATC`)

**Indication / ContreIndication**
- `id`, `label` (texte normalisé, en minuscules, dans la langue de la source), `language` (`fr` | `en`)

Les entités sont stockées dans `data/entities.csv` (colonnes : `id, type, label, language, props_json`), maintenu par P4.

---

## 2. Types de relations

| Relation | Sujet → Objet | Symétrique | Attributs obligatoires | Source de production |
|---|---|---|---|---|
| `CONTIENT` | Medicament → Substance | non | – | Nomenclature (P2) |
| `EQUIVALENT_DE` | Medicament ↔ Medicament | **oui** | – (même substance, dosage et forme) | Nomenclature (P2) |
| `INTERAGIT_AVEC` | Substance/Classe ↔ Substance/Classe | **oui** | **`niveau`** | ANSM par règles (P3) |
| `MEMBRE_DE` | Substance → Classe | non | – | ANSM (P3), ATC (P4) |
| `A_POUR_INDICATION` | Substance → Indication | non | – | LLM (DailyMed/EMA) |
| `A_POUR_CONTRE_INDICATION` | Substance → ContreIndication | non | – | LLM (DailyMed/EMA) |

### Valeurs autorisées pour `niveau` (INTERAGIT_AVEC)

Du plus grave au plus léger :

1. `contre_indication`
2. `association_deconseillee`
3. `precaution_emploi`
4. `a_prendre_en_compte`

Règles :
- `niveau` est **obligatoire** et ne doit **jamais** être perdu ni remplacé par une valeur vague.
- Si une même paire apparaît plusieurs fois avec des niveaux différents : on garde **un triplet par niveau et par preuve** ; le moteur de graphe affichera le plus grave en premier (ne jamais ne garder que le plus léger).
- **Absence de relation ≠ « sans risque »** : le graphe ne dit jamais cela.

### Attributs optionnels (sur n'importe quel triplet)

- `population` : `pediatric` | `adult` | `pregnancy` | `renal` | … (vide si non précisé). Ex. Aqumeldi → `pediatric`.
- `medicament` : ID `med:` si la notice concerne un produit précis.
- `dosage_note` : réservé (pas utilisé cette semaine).

### Relations symétriques : forme canonique

Pour `EQUIVALENT_DE` et `INTERAGIT_AVEC`, on n'écrit **qu'un seul sens** : `subject_id < object_id` (ordre alphabétique des chaînes). Le dédoublonnage des « interactions miroir » (A→B et B→A) consiste à garder la forme canonique en fusionnant les preuves.

---

## 3. Système d'identifiants unifié

Format : `<préfixe>:<slug>` – tout en minuscules, ASCII, sans accents, mots séparés par `_`.

| Type | Règle | Exemple |
|---|---|---|
| Substance | slug de la **DCI française** | `sub:paracetamol`, `sub:acide_acetylsalicylique`, `sub:amoxicilline` |
| Medicament | `med:<nom>__<dosage>__<forme>` (doubles underscores entre les 3 parties) ; en cas de collision, ajouter `__<code_enregistrement>` | `med:nom_de_marque__500mg__comprime` |
| Classe ATC | `cls:atc_<code en minuscules>` | `cls:atc_n02be` |
| Classe ANSM | `cls:ansm_<slug>` | `cls:ansm_ains` |
| Indication | `ind:<slug du label normalisé>` | `ind:hypertension` |
| ContreIndication | `ci:<slug du label normalisé>` | `ci:hypersensibilite` |
| Triplet | `t:<12 premiers hex du sha1>` | `t:3fa9c0b21d7e` |

**Les IDs ne sont jamais écrits « à la main » ni par le LLM** : ils sont calculés par le module commun `src/ids.py` (ci-dessous). Le LLM ne renvoie que le `label` ; le script calcule l'ID. Cela garantit que « Hypertension » et « hypertension » donnent le même nœud.

Les noms anglais (acetaminophen, acetylsalicylic acid…) et les marques sont des **alias** de la substance, résolus par le module de P5 : l'ID final est toujours celui de la DCI française.

### `src/ids.py` (à copier tel quel)

```python
import hashlib
import re
import unicodedata


def slugify(text: str) -> str:
    """Minuscules, sans accents, [a-z0-9_] uniquement."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", "_", text.lower())
    return text.strip("_")


def make_id(prefix: str, label: str) -> str:
    return f"{prefix}:{slugify(label)}"


def med_id(nom: str, dosage: str, forme: str, code: str = "") -> str:
    base = f"{slugify(nom)}__{slugify(dosage)}__{slugify(forme)}"
    return f"med:{base}" + (f"__{slugify(code)}" if code else "")


SYMMETRIC = {"EQUIVALENT_DE", "INTERAGIT_AVEC"}


def triple_id(subject_id, predicate, object_id, chunk_id, citation) -> str:
    if predicate in SYMMETRIC and subject_id > object_id:
        subject_id, object_id = object_id, subject_id
    key = "|".join([subject_id, predicate, object_id, chunk_id, citation.strip().lower()])
    return "t:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
```

---

## 4. Format unifié des triplets (JSONL)

Un objet JSON par ligne, UTF-8, **à plat** (pas d'objets imbriqués), pour faciliter validation, fusion et chargement dans NetworkX.

### Champs

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `triple_id` | str | oui | calculé par `triple_id()` |
| `subject_id` | str | oui | ID selon §3 |
| `subject_type` | str | oui | type d'entité (§1) |
| `subject_label` | str | oui | libellé lisible |
| `predicate` | str | oui | une des 6 relations (§2) |
| `object_id` | str | oui | ID selon §3 |
| `object_type` | str | oui | type d'entité |
| `object_label` | str | oui | libellé lisible |
| `niveau` | str | **si** `INTERAGIT_AVEC` | une des 4 valeurs du §2 ; vide sinon |
| `population` | str | non | voir §2 |
| `medicament` | str | non | ID `med:` éventuel |
| `chunk_id` | str | oui | ID du chunk de la semaine 2 |
| `source_name` | str | oui | `DailyMed` \| `EMA` \| `ANSM` \| `Nomenclature` |
| `tier` | int | oui | 1 à 4 (niveau d'autorité) |
| `url` | str | oui | adresse de la source |
| `version_date` | str | oui | `YYYY-MM-DD` (date du document) |
| `collected` | str | oui | `YYYY-MM-DD` (date de collecte) |
| `section` | str | oui | rubrique d'origine (ex. `4.3`, `4 CONTRAINDICATIONS`, ligne de tableau) |
| `language` | str | oui | `fr` \| `en` |
| `citation` | str | oui | phrase exacte copiée du passage, **non vide** |
| `method` | str | oui | `rule` \| `llm` \| `table` |
| `extractor` | str | oui | `P1`…`P5` |
| `model` | str | si `method = llm` | `openai/gpt-oss-120b` |

### Règles de qualité (appliquées par `validate_triples.py`)

1. Aucun triplet sans preuve : `chunk_id`, `source_name`, `tier`, `version_date` et `citation` sont toujours présents.
2. `citation` doit se retrouver **mot pour mot** dans le texte du chunk (après mise en minuscules et normalisation des espaces). Sinon le triplet est rejeté.
3. Le type du sujet et de l'objet doit correspondre à la relation (tableau du §2).
4. `INTERAGIT_AVEC` sans `niveau` valide est rejeté.
5. Relations symétriques en forme canonique (`subject_id < object_id`).
6. `triple_id` unique dans le fichier.
7. LLM : il n'extrait **que ce que le passage dit** (indications et contre-indications uniquement, DailyMed/EMA). Pas d'inférence, pas de connaissance externe.
8. Pas de LLM pour ANSM ni pour la nomenclature : règles uniquement.

### Exemples (illustratifs – les valeurs réelles viennent des sources)

```json
{"triple_id":"t:3fa9c0b21d7e","subject_id":"med:nom_de_marque__500mg__comprime","subject_type":"Medicament","subject_label":"NOM DE MARQUE","predicate":"CONTIENT","object_id":"sub:paracetamol","object_type":"Substance","object_label":"paracétamol","niveau":"","population":"","medicament":"","chunk_id":"nomenclature_0123","source_name":"Nomenclature","tier":1,"url":"https://…","version_date":"2025-01-01","collected":"2026-11-10","section":"ligne 123","language":"fr","citation":"NOM DE MARQUE | PARACETAMOL | 500 mg | comprimé","method":"table","extractor":"P2","model":""}
```

```json
{"triple_id":"t:b7e10c44a9d2","subject_id":"sub:ibuprofene","subject_type":"Substance","subject_label":"ibuprofène","predicate":"INTERAGIT_AVEC","object_id":"sub:methotrexate","object_type":"Substance","object_label":"méthotrexate","niveau":"association_deconseillee","population":"","medicament":"","chunk_id":"ansm_p045_b03","source_name":"ANSM","tier":3,"url":"https://…","version_date":"2025-06-01","collected":"2026-11-12","section":"page 45","language":"fr","citation":"<phrase exacte du tableau ANSM>","method":"rule","extractor":"P3","model":""}
```

```json
{"triple_id":"t:91d2ac07e5b8","subject_id":"sub:losartan","subject_type":"Substance","subject_label":"losartan","predicate":"A_POUR_INDICATION","object_id":"ind:hypertension","object_type":"Indication","object_label":"hypertension","niveau":"","population":"","medicament":"","chunk_id":"dailymed_losartan_s1_c0","source_name":"DailyMed","tier":3,"url":"https://…","version_date":"2024-09-15","collected":"2026-11-10","section":"1 INDICATIONS AND USAGE","language":"en","citation":"<phrase exacte du passage>","method":"llm","extractor":"P5","model":"openai/gpt-oss-120b"}
```

---

## 5. Fichiers et organisation

```
data/graph/
  triples_nomenclature.jsonl                 # P2
  triples_ansm.jsonl                         # P3
  triples_llm_antalgiques.jsonl              # P2
  triples_llm_antibiotiques_p2.jsonl         # P2
  triples_llm_antibiotiques_p4.jsonl         # P4
  triples_llm_antihypertenseurs_a.jsonl      # P5
  triples_llm_antihypertenseurs_b.jsonl      # P1
data/entities.csv                            # P4
src/ids.py                                   # P1 (module commun)
src/llm_extract.py                           # P5
validate_triples.py                          # P3
docs/ontology.md                             # ce document
tests/gold_triples.csv                       # P4
```

Répartition LLM (fixée) : 14 antihypertenseurs = P1 (7) + P5 (7) ; 14 antibiotiques = P4 (10) + P2 (4) ; 12 antalgiques/AINS = P2.
Chaque fichier doit passer `validate_triples.py` **avant** d'être envoyé à P1.

---

## 6. Rappels communs

- Modèle unique : `openai/gpt-oss-120b` (Groq). Une clé par personne, jamais dans Git (`.env` ignoré).
- Cache obligatoire, nombre d'appels noté dans le rapport, réessai limité (2 ou 3 fois) sur erreur 429.
- Quotas : ~50 appels par jour et par personne. Tester d'abord sur 3 médicaments, puis étaler mardi et mercredi.
- Une branche par membre, merge par pull request, commits réguliers.
- Textes envoyés au modèle : publics uniquement.

## 7. Calendrier

| Date | Étape |
|---|---|
| Dim 22/11 | Ontologie et format publiés (ce document) |
| Lun 23/11 | Test du runner (P5) ; test LLM sur 3 médicaments chacun |
| Mar 24/11 | P3 livre `triples_ansm.jsonl` et `validate_triples.py` ; extraction LLM, 1re moitié |
| Mer 25/11 | Extraction LLM, 2e moitié ; contrôle qualité ANSM ; gold standard terminé |
| Jeu 26/11 | Fusion et peuplement du graphe (P1) ; précision et rappel (P4) |
| Ven 27/11 | Validation finale ; rapport déposé par P1 |