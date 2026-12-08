# Rapport de preuve — ANSM, semaine 3

**Objet :** preuve vérifiable de la couverture de l'extraction ANSM, des quatre paires à niveaux multiples et des cinq triplets de portée (`A_REVOIR`).

**Date du rapport :** 2026-12-05  
**Dépôt :** `D:\RCR_project`  
**Branche :** `p3-foreign`  
**HEAD :** `a71d276f4045d947f2787f982c52220adbd36e16`  
**Portée :** documentation et vérification uniquement. Aucun fichier de données, aucun triplet JSONL et aucun des 119 `MEMBRE_DE` n'a été modifié. Aucun identifiant n'a été créé. Le périmètre des 40 médicaments est inchangé.

---

## 1. Méthode et fichiers contrôlés

Les vérifications ont été faites directement dans les fichiers et le code actuels, sans régénérer les sorties de production :

| Élément contrôlé | Fichier / code |
|---|---|
| Texte source ANSM | `data/text/foreign/thesaurus_ansm_2024-06.txt` |
| Texte nettoyé utilisé par le parseur | `data/clean/thesaurus_ansm_2026.txt` |
| Parseur ANSM | `src/make_ansm_entries.py` |
| Enregistrements ANSM | `data/records/ansm_entries.jsonl` |
| Triplets d'interaction | `data/graph/triples_ansm_interactions.jsonl` |
| Triplets d'appartenance | `data/graph/triples_ansm.jsonl` |
| Revue des interactions non mappées | `data/graph/ansm_interactions_review.jsonl` |
| Échantillon de revue manuelle | `data/graph/ansm_manual_review_30.jsonl` |
| Entités | `data/entities.csv` |
| Contrat ontologique | `docs/ontology.md` |
| Validation | `validate_triples.py`, `src/graph_engine.py` |
| Documentation existante | `docs/ansm_interactions.md`, `docs/qualite_ansm.md`, `docs/terms_log.md` |

Le parseur a été exécuté **en mémoire** (import du module, appels à `parse()` et `build()`, sans passer par `__main__`). Les 460 enregistrements obtenus sont identiques, dans l'ordre et dans le contenu, à `data/records/ansm_entries.jsonl`. Aucun fichier de sortie n'a été écrit.

---

## 2. Tableau 1 — Total contrôlé : attendues contre extraites

| Indicateur | Valeur vérifiée | Définition / unité de comptage | Preuve |
|---|---:|---|---|
| Interactions attendues dans la source officielle, pour le périmètre exact du projet (41 entrées `NAMES` / 40 médicaments cibles + classes les contenant, règles du parseur) — vérification indépendante (texte nettoyé) | **415** (indépendamment recompté) | Recompte séparé appliquant les mêmes règles algorithmiques que `src/make_ansm_entries.py` (détection de blocs, `own_slug`/`class_members`, entrées `+ partenaire`) sur `data/clean/thesaurus_ansm_2026.txt` ; **non** un décompte manuel page par page du PDF brut | `docs/ansm_interactions.md` §9 ; exécution d’un script de recompte séparé (règles documentées) : 623 blocs détectés, 66 retenus (21+45), 415 interactions (106+309), 19 slugs propres. |
| Lignes commençant par `+ ` dans tout le Thésaurus | **3 218** | Entrées « partenaire » du document complet, tous périmètres confondus | Comptage direct dans le texte brut et dans le texte nettoyé ; `docs/ansm_interactions.md` ligne 13 (historique) |
| Blocs détectés par le parseur | **623** | Blocs de titres détectés dans tout le document | Recompte indépendant §9 / exécution en mémoire antérieure ; `docs/ansm_interactions.md` §9 |
| Blocs retenus | **66** | 21 blocs de médicaments + 45 blocs de classes | Idem |
| Médicaments distincts ayant un bloc propre | **19** | 21 blocs de médicaments se regroupent en 19 slugs distincts | Idem |
| Interactions extraites (dépôt) | **415** | Un enregistrement par entrée `+ partenaire` dans les 66 blocs retenus (`section="Interactions"`) | `data/records/ansm_entries.jsonl` ; cohérent avec recompte §9 |
| — interactions issues des blocs de médicaments | **106** | Sous-ensemble des 415 | `docs/ansm_interactions.md` §9 |
| — interactions issues des blocs de classes | **309** | Sous-ensemble des 415 | `docs/ansm_interactions.md` §9 |
| Enregistrements de définition de classes | **45** | Un enregistrement par bloc de classe retenu | `data/records/ansm_entries.jsonl` |
| Total des enregistrements ANSM | **460** | 415 interactions + 45 définitions de classes | `data/records/ansm_entries.jsonl` |
| Interactions effectivement mappées en triples | **54 enregistrements source** | Enregistrements distincts dont le `chunk_id` apparaît dans les 62 triples | `data/graph/triples_ansm_interactions.jsonl` |
| Triplets `INTERAGIT_AVEC` produits | **62** | Plusieurs triples peuvent provenir d'un même enregistrement (deux directions, deux niveaux) | `data/graph/triples_ansm_interactions.jsonl` |
| Paires non ordonnées distinctes représentées par les 62 triples | **30** | Paire `{sujet, objet}` indépendante de l'ordre | Calcul sur les 62 triples |
| Chunks distincts ayant produit des triples | **54** | Un `chunk_id` peut produire plusieurs triples | Calcul sur les 62 triples |
| Interactions envoyées en revue manuelle | **361** | Enregistrements non mappés en triples | `data/graph/ansm_interactions_review.jsonl` |
| — dont participant non reconnu | **357** | Au moins un participant absent du référentiel | Champ `reason` |
| — dont titre à nombre de participants différent de 2 | **4** | Interprétation manuelle nécessaire | Champ `reason` |
| Interactions non couvertes ou non expliquées dans la réconciliation interne | **0** | `54 + 361 = 415` | Calcul direct |
| Couverture exhaustive par rapport au PDF officiel (audit manuel page par page intégré) | **NOT VERIFIED** | Le recompte indépendant ci-dessus porte sur `thesaurus_ansm_2026.txt` (texte nettoyé du dépôt), pas sur un comptage manuel exhaustif du PDF brut | `docs/ansm_interactions.md` §9 ; `data/raw/foreign/thesaurus_ansm_2026.pdf` |

### 2.1 Équations de réconciliation vérifiées

```text
415 interactions extraites = 106 (blocs médicaments) + 309 (blocs classes)
460 enregistrements totaux = 415 interactions + 45 définitions de classes
415 interactions extraites = 54 enregistrements mappés + 361 enregistrements en revue
62 triples INTERAGIT_AVEC = 16 triples multi-niveaux + 46 autres triples
54 chunks distincts        = 8 chunks multi-niveaux + 46 autres chunks
30 paires non ordonnées    = 4 paires multi-niveaux + 26 autres paires
181 triples P3             = 62 INTERAGIT_AVEC + 119 MEMBRE_DE
```

### 2.2 Pourquoi 62 triples ne sont pas 62 interactions source

Les 62 triples proviennent de **54 enregistrements source** :

- 8 chunks portent une paire avec **deux niveaux** ; chacun produit 2 triples, soit 16 triples ;
- les 46 autres chunks produisent chacun 1 triple, soit 46 triples ;
- une paire peut aussi être présente dans les deux monographies (médicament et classe), avec la même preuve textuelle ; les deux preuves sont conservées.

Il ne faut donc jamais écrire « 62 interactions extraites ». L'unité d'extraction est l'enregistrement `ansm_*` (415), tandis que l'unité de preuve mappée est le triplet (62), et l'unité de comparaison clinique est la paire non ordonnée (30).

### 2.3 Limite explicite sur les « attendues »

Le nombre d'interactions **attendues** dans la source officielle, pour le périmètre exact du projet, ne peut pas être établi à partir des fichiers actuels :

- les 3 218 lignes `+ ` couvrent tout le Thésaurus, pas seulement les 40 médicaments et leurs classes ;
- les 415 enregistrements sont obtenus par le même parseur que celui utilisé pour produire les triples ; les contrôles actuels vérifient la cohérence interne, pas l'exhaustivité externe ;
- `docs/ansm_interactions.md` le dit explicitement aux lignes 117-121 et 159-161.

**Conclusion du Tableau 1 :** la réconciliation interne est complète (`54 + 361 = 415`, `415 + 45 = 460`), mais l'exhaustivité par rapport au PDF ANSM officiel reste **NOT VERIFIED**.

---

## 3. Tableau 2 — Les quatre paires à niveaux multiples

Règle de référence, toujours présente dans `docs/ontology.md` ligne 44 :

> « Le niveau n'est jamais perdu ni adouci. Si une même paire apparaît avec plusieurs niveaux, on garde chaque niveau avec sa preuve. Absence de relation ≠ “sans risque”. »

Cette règle est aussi appliquée par le moteur : `src/graph_engine.py` lignes 259-267 inclut le `niveau` dans la clé du fait, et lignes 360-367 signale les paires multi-niveaux **sans supprimer aucun niveau**.

| # | Paire concernée (IDs) | Niveaux exacts | Chunks et lignes source | Citations (extraits exacts) | Conditions présentes dans la source | Version applicable | Règle retenue |
|---|---|---|---|---|---|---|---|
| 1 | `CLS_anti_inflammatoires_non_steroidiens` ↔ `DRUG_06_acide_acetylsalicylique` | `association_deconseillee` + `a_prendre_en_compte` | `ansm_acide_acetylsalicylique_0004` : lignes 143-153 ; `ansm_classe_anti_inflammatoires_non_steroidiens_0003` : lignes 1527-1537 | « Association déconseillée avec : … doses anti-inflammatoires … doses antalgiques ou antipyrétiques » ; « A prendre en compte avec : … doses antiagrégantes (de 50 mg à 375 mg par jour) » | Deux niveaux **dépendants de la dose d'acide acétylsalicylique** : ASDEC pour doses anti-inflammatoires ou antalgiques/antipyrétiques ; APEC pour doses antiagrégantes | Contenu 15/09/2023 ; `version_date` des records = 2024-06-07 | Conserver les deux niveaux et leurs deux preuves. Ne pas choisir un niveau unique. |
| 2 | `CLS_antagonistes_des_canaux_calciques` ↔ `CLS_inhibiteurs_puissants_du_cyp3a4` | `association_deconseillee` + `precaution_emploi` | `ansm_classe_antagonistes_des_canaux_calciques_0004` : lignes 1131-1141 ; `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` : lignes 9878-9888 | « Association déconseillée: - avec la lercanidipine. » ; « Précaution d'emploi: - avec les autres antagonistes des canaux calciques. » | Deux niveaux **dépendants de la substance** : ASDEC pour la lercanidipine seulement ; PE pour les « autres » antagonistes calciques, avec surveillance clinique et adaptation posologique | Contenu 15/09/2023 ; `version_date` des records = 2024-06-07 | Conserver les deux niveaux et leurs preuves ; la portée du niveau ASDEC reste à qualifier (cas #10 et #21). |
| 3 | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` ↔ `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `association_deconseillee` + `precaution_emploi` | `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0004` : lignes 1175-1186 ; `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` : lignes 5802-5813 | « Association déconseillée : - si l'association est justifiée, contrôle strict de la kaliémie et de la fonction rénale. » ; « Précaution d'emploi : - pour la spironolactone à des doses comprises entre 12,5 mg et 50 mg/jour, et pour l’éplérénone utilisées dans le traitement de l'insuffisance cardiaque » | Deux niveaux **conditionnels** : ASDEC si l'association est justifiée (surveillance stricte) ; PE pour la spironolactone à dose précise et l'éplérénone dans l'insuffisance cardiaque, ou en cas d'hypokaliémie | Contenu 15/09/2023 ; `version_date` des records = 2024-06-07 | Conserver les deux niveaux ; la portée du niveau PE reste à qualifier (cas #29). |
| 4 | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` ↔ `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `association_deconseillee` + `precaution_emploi` | `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` : lignes 5824-5835 ; `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0005` : lignes 9369-9380 | « Association déconseillée : - si l'association est justifiée, contrôle strict de la kaliémie et de la fonction rénale. » ; « Précaution d'emploi : - pour la spironolactone à des doses comprises entre 12,5 mg et 50 mg/jour, et pour l’éplérénone utilisées dans le traitement de l'insuffisance cardiaque » | Mêmes conditions que la paire 3 : association justifiée ; spironolactone 12,5-50 mg/jour ; éplérénone dans l'insuffisance cardiaque ; hypokaliémie | Contenu 15/09/2023 ; `version_date` des records = 2024-06-07 | Conserver les deux niveaux ; la portée du niveau PE reste à qualifier (cas #24), notamment la condition de dose de spironolactone (12,5–50 mg/jour). |

### 3.1 Détail des preuves et des lignes

#### Paire 1 — AINS ↔ acide acétylsalicylique

- **Triples concernés :** lignes 2, 3, 18 et 19 de `data/graph/triples_ansm_interactions.jsonl`.
- **Chunk médicament :** `ansm_acide_acetylsalicylique_0004`.
  - Titre : `data/text/foreign/thesaurus_ansm_2024-06.txt` ligne 106 (`ACIDE ACETYLSALICYLIQUE`).
  - Partenaire : ligne 143 (`+ ANTI-INFLAMMATOIRES NON STÉROÏDIENS`).
  - Niveaux : ligne 144 (`ASDEC - APEC`).
  - Citations : lignes 145-149 (ASDEC) et 150-153 (APEC).
- **Chunk classe :** `ansm_classe_anti_inflammatoires_non_steroidiens_0003`.
  - Titre : ligne 1519 (`ANTI-INFLAMMATOIRES NON STÉROÏDIENS`).
  - Partenaire : ligne 1527 (`+ ACIDE ACETYLSALICYLIQUE`).
  - Niveaux : ligne 1528 (`ASDEC - APEC`).
  - Citations : lignes 1529-1533 (ASDEC) et 1534-1537 (APEC).
- **Condition source :** le niveau dépend de la dose d'acide acétylsalicylique. ASDEC pour les doses anti-inflammatoires (≥ 1 g par prise et/ou ≥ 3 g par jour) ou antalgiques/antipyrétiques (≥ 500 mg par prise et/ou < 3 g par jour) ; APEC pour les doses antiagrégantes (50 à 375 mg par jour).
- **Décision :** conserver les deux niveaux. Cette décision est directement appuyée par `docs/ontology.md` ligne 44 ; aucune décision d'enseignant n'est nécessaire pour la conservation.

#### Paire 2 — antagonistes des canaux calciques ↔ inhibiteurs puissants du CYP3A4

- **Triples concernés :** lignes 7, 8, 56 et 57 de `data/graph/triples_ansm_interactions.jsonl`.
- **Chunk antagoniste calcique :** `ansm_classe_antagonistes_des_canaux_calciques_0004`.
  - Titre : ligne 1112 (`ANTAGONISTES DES CANAUX CALCIQUES`).
  - Partenaire : ligne 1131 (`+ INHIBITEURS PUISSANTS DU CYP3A4`).
  - Niveaux : ligne 1132 (`ASDEC - PE`).
  - Citations : lignes 1133-1134 (ASDEC) et 1135-1141 (PE).
- **Chunk CYP3A4 :** `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006`.
  - Titre : ligne 9845 (`INHIBITEURS PUISSANTS DU CYP3A4`).
  - Partenaire : ligne 9878 (`+ ANTAGONISTES DES CANAUX CALCIQUES`).
  - Niveaux : ligne 9879 (`ASDEC - PE`).
  - Citations : lignes 9880-9881 (ASDEC) et 9882-9888 (PE).
- **Condition source :** le niveau dépend de la substance. ASDEC pour la **lercanidipine** uniquement ; PE pour les **autres** antagonistes calciques, avec surveillance clinique et adaptation posologique.
- **Décision :** conserver les deux niveaux et leurs preuves. La conservation est appuyée par l'ontologie ; la portée du niveau ASDEC est une question distincte, traitée aux cas #10 et #21.

#### Paire 3 — ARA II ↔ diurétiques épargneurs de potassium

- **Triples concernés :** lignes 11, 12, 41 et 42 de `data/graph/triples_ansm_interactions.jsonl`.
- **Chunk ARA II :** `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0004`.
  - Titre : ligne 1151 (`ANTAGONISTES DES RÉCEPTEURS DE L'ANGIOTENSINE II`).
  - Partenaire : ligne 1175 (`+ DIURÉTIQUES ÉPARGNEURS DE POTASSIUM (SEULS OU ASSOCIÉS)`).
  - Niveaux : ligne 1176 (`ASDEC - PE`).
  - Citations : lignes 1177-1179 (ASDEC) et 1180-1186 (PE).
- **Chunk épargneur de potassium :** `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003`.
  - Titre : ligne 5794 (`DIURÉTIQUES ÉPARGNEURS DE POTASSIUM (SEULS OU ASSOCIÉS)`).
  - Partenaire : ligne 5802 (`+ ANTAGONISTES DES RÉCEPTEURS DE L'ANGIOTENSINE II`).
  - Niveaux : ligne 5803 (`ASDEC - PE`).
  - Citations : lignes 5804-5806 (ASDEC) et 5807-5813 (PE).
- **Condition source :** ASDEC si l'association est justifiée, avec contrôle strict de la kaliémie et de la fonction rénale ; PE pour la spironolactone à 12,5-50 mg/jour, l'éplérénone dans l'insuffisance cardiaque, ou en cas d'hypokaliémie.
- **Décision :** conserver les deux niveaux. La conservation est appuyée par l'ontologie ; la portée du niveau PE est traitée au cas #29.

#### Paire 4 — épargneurs de potassium ↔ IEC

- **Triples concernés :** lignes 44, 45, 52 et 53 de `data/graph/triples_ansm_interactions.jsonl`.
- **Chunk épargneur de potassium :** `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006`.
  - Titre : ligne 5794.
  - Partenaire : ligne 5824 (`+ INHIBITEURS DE L'ENZYME DE CONVERSION`).
  - Niveaux : ligne 5825 (`ASDEC - PE`).
  - Citations : lignes 5826-5828 (ASDEC) et 5829-5835 (PE).
- **Chunk IEC :** `ansm_classe_inhibiteurs_de_l_enzyme_de_conversion_0005`.
  - Titre : ligne 9339 (`INHIBITEURS DE L'ENZYME DE CONVERSION`).
  - Partenaire : ligne 9369 (`+ DIURÉTIQUES ÉPARGNEURS DE POTASSIUM (SEULS OU ASSOCIÉS)`).
  - Niveaux : ligne 9370 (`ASDEC - PE`).
  - Citations : lignes 9371-9373 (ASDEC) et 9374-9380 (PE).
- **Condition source :** mêmes conditions que la paire 3.
- **Décision :** conserver les deux niveaux. La conservation est appuyée par l'ontologie ; la portée du niveau PE est traitée au cas #24.

### 3.2 Vérification de la règle ontologique

- `docs/ontology.md` ligne 44 contient toujours la règle « Le niveau n'est jamais perdu ni adouci… ».
- Les 62 triples contiennent bien les deux niveaux pour les quatre paires : aucun niveau n'a été supprimé.
- `src/graph_engine.py` lignes 259-267 conserve le `niveau` dans la clé du fait ; lignes 360-367 signale les paires multi-niveaux sans les fusionner.
- Aucune résolution automatique d'un niveau par un autre n'a été trouvée dans les données.

**Précision de portée :** conserver deux niveaux dans le graphe ne signifie pas que chaque niveau s'applique automatiquement à tous les médicaments membres des classes. La conservation garantit qu'aucune preuve ni aucun niveau n'est perdu ; elle ne dispense pas de qualifier la portée réelle de chaque niveau (substance visée, dose, indication). Cette distinction est traitée aux cas #2, #10, #21, #24 et #29.

---

## 4. Version du Thésaurus applicable

| Élément | Valeur vérifiée | Preuve | Statut |
|---|---|---|---|
| Date de l'édition du contenu | **15/09/2023** | `data/text/foreign/thesaurus_ansm_2024-06.txt` lignes 1-6 : `SEPTEMBRE 2023`, `15 septembre 2023` ; métadonnée PDF `CreationDate = 2023-09-15` | Confirmé |
| Occurrences de « 2024 » dans le texte source | **0** | Comptage direct sur les 18 754 lignes | Confirmé |
| Occurrences de « 2023 » dans le texte source | **2** | Comptage direct | Confirmé |
| Date de modification / publication du PDF | **07/06/2024** | Métadonnée PDF `ModDate = 2024-06-07` ; `docs/terms_log.md` ligne 7 | Confirmé |
| `version_date` utilisée dans les records | **2024-06-07** | 460/460 enregistrements ; 181/181 triples | Confirmé |
| Existence d'une édition distincte du Thésaurus datée du 07/06/2024 | **NOT VERIFIED** | Aucun fichier d'édition 2024 distinct dans le dépôt ; le PDF existant est `thesaurus_ansm_2026.pdf` | Non vérifié |
| Convention retenue | **À confirmer** | Le contenu est daté 2023 ; le projet utilise 2024-06-07 comme `version_date` | Décision en attente |

**Formulation correcte :** le contenu contrôlé est l'édition du **15/09/2023**. Le **07/06/2024** est la date de modification/publication du PDF, et non la preuve d'une édition 2024 distincte. Les records utilisent `2024-06-07` comme `version_date` ; cette convention doit être confirmée par l'équipe.

Fichiers concernés par l'écart de provenance, sans modification dans ce rapport :

- `docs/Provenance.csv` ligne 179 : URL ANSM de **2020** (`.../2020/10/27/...20102020.pdf`) et chemin `data/raw/foreign/thesaurus_ansm_2024-06.pdf` **absent** ;
- `docs/Provenance.csv` lignes 161-162 : chemins `index_classes_ansm_2023-09.pdf` et `index_substances_ansm_2023-09.pdf` **absents** ;
- fichiers réellement présents : `data/raw/foreign/thesaurus_ansm_2026.pdf`, `index_classes_ansm_2026.pdf`, `index_substances_ansm_2026.pdf`.

---

## 5. Tableau 3 — Les cinq triplets de portée (`A_REVOIR`)

Les cinq cas sont dans `data/graph/ansm_manual_review_30.jsonl` : **#2, #10, #21, #24 et #29**. Leur `error_type` est `PORTEE_DE_LA_RELATION` et leur `manual_result` est `A_REVOIR`. La correspondance avec les lignes de `data/graph/triples_ansm_interactions.jsonl` a été vérifiée par égalité exacte des champs `subject`, `predicate`, `object`, `niveau`, `chunk_id` et `citation`.

Les propositions ci-dessous sont des **recommandations techniques** ; aucune n'est approuvée à ce stade. Les cas #2, #10, #21, #24 et #29 restent en attente de validation explicite par l'enseignant/l'équipe.

| Cas | Triple (sujet → objet) | Niveau | Citation exacte et chunk source | Classe ou substance ? | Substance dans `data/entities.csv` ? | Valide pour les membres du périmètre ? | Recommandation proposée (non approuvée) | Justification / à confirmer par |
|---|---|---|---|---|---|---|---|---|
| **#2** (ligne 8) | `CLS_antagonistes_des_canaux_calciques` → `CLS_inhibiteurs_puissants_du_cyp3a4` | `precaution_emploi` | « Précaution d'emploi: - avec les autres antagonistes des canaux calciques. » — `ansm_classe_antagonistes_des_canaux_calciques_0004` ; lignes 1135-1141 | Classe (« autres antagonistes »), avec exclusion implicite de la lercanidipine | Oui pour amlodipine et nifédipine ; non pour lercanidipine | **Oui** pour `DRUG_27_amlodipine` et `DRUG_28_nifedipine` : ce sont des « autres » antagonistes calciques | **Recommander de conserver avec avertissement** | La PE est matériellement correcte pour les deux membres du périmètre ; ajouter une note sur l'exclusion de la lercanidipine. Recommandation en attente de validation par l'enseignant ou l'équipe. |
| **#10** (ligne 7) | `CLS_antagonistes_des_canaux_calciques` → `CLS_inhibiteurs_puissants_du_cyp3a4` | `association_deconseillee` | « Association déconseillée: - avec la lercanidipine. » — `ansm_classe_antagonistes_des_canaux_calciques_0004` ; lignes 1133-1134 | Substance précise : **lercanidipine** | **Non** : lercanidipine absente de `data/entities.csv` | **Non** : ni amlodipine ni nifédipine ne sont la lercanidipine | **Recommander la mise en quarantaine** (conserver la preuve et le statut `A_REVOIR`) | Le niveau ASDEC ne s'applique pas aux membres du périmètre. Ne pas remplacer l'ID de classe par un ID de substance. Recommandation en attente de validation par l'enseignant ou l'équipe. |
| **#21** (ligne 56) | `CLS_antagonistes_des_canaux_calciques` → `CLS_inhibiteurs_puissants_du_cyp3a4` | `association_deconseillee` | « Association déconseillée: - avec la lercanidipine. » — `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006` ; lignes 9880-9881 | Substance précise : **lercanidipine** | **Non** : lercanidipine absente | **Non** : le seul membre CYP3A4 du périmètre est `DRUG_19_clarithromycine`, pas la lercanidipine | **Recommander la mise en quarantaine** (même unité de preuve que #10) | Même problème que #10, dans le sens inverse. Traiter #10 et #21 ensemble. Recommandation en attente de validation par l'enseignant ou l'équipe. |
| **#24** (ligne 45) | `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` → `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `precaution_emploi` | « Précaution d'emploi : - pour la spironolactone à des doses comprises entre 12,5 mg et 50 mg/jour, et pour l’éplérénone utilisées dans le traitement de l'insuffisance cardiaque… » — `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006` ; lignes 5829-5835 | Substances précises : **spironolactone** (dose) et **éplérénone** (insuffisance cardiaque) | Oui pour spironolactone (`DRUG_39_spironolactone`) ; **non** pour éplérénone | **Oui, mais uniquement pour la spironolactone à 12,5–50 mg/jour** : la dose n'est pas portée par le triple, donc la portée de la relation doit rester conditionnée par cette dose | **Recommander de conserver avec avertissement** | Le triple de classe est matériellement une alerte spironolactone ; conserver la preuve et documenter explicitement la condition de dose (12,5–50 mg/jour). Recommandation en attente de validation par l'enseignant ou l'équipe. |
| **#29** (ligne 42) | `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` → `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `precaution_emploi` | « Précaution d'emploi : - pour la spironolactone à des doses comprises entre 12,5 mg et 50 mg/jour, et pour l’éplérénone utilisées dans le traitement de l'insuffisance cardiaque… » — `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003` ; lignes 5807-5813 | Substances précises : **spironolactone** (dose) et **éplérénone** (insuffisance cardiaque) | Oui pour spironolactone ; **non** pour éplérénone | **Oui avec réserve** : losartan et valsartan sont dans le périmètre, spironolactone aussi ; la condition de dose n'est pas portée par le triple | **Recommander de conserver avec avertissement** | Le triple de classe est matériellement une alerte spironolactone ; aucun triple substance-substance spironolactone + ARA II n'existe. Recommandation en attente de validation par l'enseignant ou l'équipe. |

### 5.1 Détail des cinq cas

#### Cas #2 — ligne 8 — PE pour les « autres » antagonistes calciques

- **Chunk :** `ansm_classe_antagonistes_des_canaux_calciques_0004`.
- **Citation exacte :**
  > Précaution d'emploi:
  > - avec les autres antagonistes des canaux calciques.
  > Surveillance clinique et adaptation posologique pendant le traitement
  > par l’inhibiteur enzymatique et après son arrêt.
  > Majoration des effets indésirables de l’antagoniste des canaux
  > calciques, le plus souvent à type d'hypotension et d'oedèmes,
  > notamment chez le sujet âgé.
- **Lignes source :** 1135-1141.
- **Membres du périmètre :** `DRUG_27_amlodipine`, `DRUG_28_nifedipine`. Tous deux sont des « autres » antagonistes calciques ; la lercanidipine est exclue par le texte.
- **Recommandation technique (en attente de validation) :** recommander de conserver avec avertissement. Le triple est valide pour les deux membres du périmètre ; il faut seulement documenter l'exclusion de la lercanidipine.

#### Cas #10 — ligne 7 — ASDEC pour la lercanidipine seule

- **Chunk :** `ansm_classe_antagonistes_des_canaux_calciques_0004`.
- **Citation exacte :**
  > Association déconseillée:
  > - avec la lercanidipine.
- **Lignes source :** 1133-1134.
- **Membres du périmètre :** `DRUG_27_amlodipine`, `DRUG_28_nifedipine` ; aucun n'est la lercanidipine.
- **Recommandation technique (en attente de validation) :** recommander la mise en quarantaine de l'assertion ASDEC au niveau de la classe, en conservant la preuve et le statut `A_REVOIR`. Ne pas créer d'ID `lercanidipine` ; ne pas transformer l'ID de classe en ID de substance.

#### Cas #21 — ligne 56 — même ASDEC, sens inverse

- **Chunk :** `ansm_classe_inhibiteurs_puissants_du_cyp3a4_0006`.
- **Citation exacte :**
  > Association déconseillée:
  > - avec la lercanidipine.
- **Lignes source :** 9880-9881.
- **Membres du périmètre :** `DRUG_19_clarithromycine` est le seul membre CYP3A4 ; ce n'est pas la lercanidipine.
- **Recommandation technique (en attente de validation) :** recommander la mise en quarantaine, dans la même unité de preuve que #10. Ne pas modifier #10 sans #21, ni l'inverse.

#### Cas #24 — ligne 45 — PE spironolactone/éplérénone, sens K → IEC

- **Chunk :** `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0006`.
- **Citation exacte :**
  > Précaution d'emploi :
  > - pour la spironolactone à des doses comprises entre 12,5 mg et 50
  > mg/jour, et pour l’éplérénone utilisées dans le traitement de
  > l'insuffisance cardiaque, ainsi qu'en cas d'hypokaliémie : contrôle strict
  > de la kaliémie et de la fonction rénale.
  > Risque d'hyperkaliémie (potentiellement létale) surtout en cas
  > d'insuffisance rénale (addition des effets hyperkaliémiants).
- **Lignes source :** 5829-5835.
- **Membres du périmètre :** `DRUG_39_spironolactone` (seul membre de la classe K) ; `DRUG_29_perindopril`, `DRUG_30_ramipril`, `DRUG_31_enalapril` (classe IEC). Éplérénone est hors périmètre.
- **Triples substance plus précis déjà présents :** lignes 55 et 62, `CLS_inhibiteurs_de_l_enzyme_de_conversion` → `DRUG_39_spironolactone`, niveau `precaution_emploi`.
- **Recommandation technique (en attente de validation) :** recommander de conserver avec avertissement. Le triple de classe reste une alerte conservatrice pour la spironolactone ; la condition de dose doit être documentée. La portée de la relation doit rester conditionnée par la dose de spironolactone (12,5–50 mg/jour) ; hors de cette dose, la PE ne doit pas être appliquée automatiquement. Ne pas créer de nouvelle relation substance-substance.

#### Cas #29 — ligne 42 — PE spironolactone/éplérénone, sens ARA II → K

- **Chunk :** `ansm_classe_diuretiques_epargneurs_de_potassium_seuls_ou_assoc_0003`.
- **Citation exacte :**
  > Précaution d'emploi :
  > - pour la spironolactone à des doses comprises entre 12,5 mg et 50
  > mg/jour, et pour l’éplérénone utilisées dans le traitement de
  > l'insuffisance cardiaque, ainsi qu'en cas d'hypokaliémie : contrôle strict
  > de la kaliémie et de la fonction rénale.
  > Risque d'hyperkaliémie (potentiellement létale) surtout en cas
  > d'insuffisance rénale (addition des effets hyperkaliémiants).
- **Lignes source :** 5807-5813.
- **Membres du périmètre :** `DRUG_32_losartan`, `DRUG_33_valsartan` (ARA II) et `DRUG_39_spironolactone` (K). Éplérénone est hors périmètre.
- **Triples substance-substance existants :** aucun triple `spironolactone` + `losartan`/`valsartan` n'existe ; seuls les triples de classe des lignes 11, 12, 41 et 42 existent.
- **Recommandation technique (en attente de validation) :** recommander de conserver avec avertissement. Ne pas déduire automatiquement un triple substance-substance à partir du bloc de classe ; une extraction séparée serait nécessaire, avec une citation qui justifie exactement cette relation.

### 5.2 Vérification des appartenances utilisées

| Classe | Membres présents dans `data/entities.csv` | Nombre |
|---|---|---:|
| `CLS_antagonistes_des_canaux_calciques` | `DRUG_27_amlodipine`, `DRUG_28_nifedipine` | 2 |
| `CLS_inhibiteurs_puissants_du_cyp3a4` | `DRUG_19_clarithromycine` | 1 |
| `CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii` | `DRUG_32_losartan`, `DRUG_33_valsartan` | 2 |
| `CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes` | `DRUG_39_spironolactone` | 1 |
| `CLS_inhibiteurs_de_l_enzyme_de_conversion` | `DRUG_29_perindopril`, `DRUG_30_ramipril`, `DRUG_31_enalapril` | 3 |

- **Lercanidipine :** absente de `data/entities.csv`.
- **Éplérénone :** absente de `data/entities.csv`.
- **Spironolactone :** présente sous `DRUG_39_spironolactone`.

---

## 6. Synthèse des neuf cas : décisions ontologiques et recommandations en attente

### 6.1 Catégories utilisées

- **Ontologie :** décision directement appuyée par `docs/ontology.md` ligne 44.
- **Recommandation technique :** proposition d'ingénierie ou de documentation, non approuvée.
- **Validation enseignant/équipe :** décision de portée ou de périmètre qui nécessite une confirmation explicite.

### 6.2 Tableau de synthèse des neuf cas

Les recommandations de portée #2, #10, #21, #24 et #29 ne sont pas approuvées et nécessitent une validation explicite de l'enseignant/l'équipe. Les conservations de niveaux des paires 1 à 4 sont appuyées par `docs/ontology.md` ligne 44.

| Cas | Position proposée | Catégorie | Justification | À confirmer par | Statut d'approbation |
|---|---|---|---|---|---|
| Paire 1 — AINS ↔ AAS | Conserver les deux niveaux | Ontologie | Deux niveaux dépendants de la dose, chacun avec sa preuve | — | Appuyé par l'ontologie ; pas d'approbation supplémentaire nécessaire pour conserver |
| Paire 2 — calcium ↔ CYP3A4 | Conserver les deux niveaux ; ASDEC à qualifier | Ontologie + recommandation technique | Deux niveaux dépendants de la substance ; le niveau ASDEC est lercanidipine-only | Enseignant/équipe pour la portée | Conservation appuyée ; portée non approuvée |
| Paire 3 — ARA II ↔ K | Conserver les deux niveaux ; PE à qualifier | Ontologie + recommandation technique | Deux niveaux conditionnels (association justifiée, dose, indication) | Enseignant/équipe pour la portée | Conservation appuyée ; portée non approuvée |
| Paire 4 — K ↔ IEC | Conserver les deux niveaux ; PE à qualifier | Ontologie + recommandation technique | Deux niveaux conditionnels (association justifiée, dose, indication) | Enseignant/équipe pour la portée | Conservation appuyée ; portée non approuvée |
| #2 — PE autres antagonistes calciques | Conserver avec avertissement | Recommandation technique | La PE est correcte pour amlodipine et nifédipine ; lercanidipine exclue | Enseignant/équipe | Non approuvé |
| #10 — ASDEC lercanidipine | Mettre en quarantaine | Recommandation technique | L'ASDEC ne s'applique à aucun membre du périmètre | Enseignant/équipe | Non approuvé |
| #21 — ASDEC lercanidipine, sens inverse | Mettre en quarantaine | Recommandation technique | Même unité de preuve que #10 | Enseignant/équipe | Non approuvé |
| #24 — PE spironolactone/éplérénone, K → IEC | Conserver avec avertissement | Recommandation technique | Matériellement spironolactone ; dose et éplérénone non représentées | Enseignant/équipe | Non approuvé |
| #29 — PE spironolactone/éplérénone, ARA II → K | Conserver avec avertissement | Recommandation technique | Matériellement spironolactone ; aucun triple substance-substance existant | Enseignant/équipe | Non approuvé |

### 6.3 Ce qui est certain et ce qui reste à décider

**Certain :**

- les quatre paires ont bien deux niveaux chacune et 4 triples par paire (2 directions × 2 niveaux) ;
- les 16 triples multi-niveaux sont présents et valides ;
- les cinq cas `A_REVOIR` sont bien #2, #10, #21, #24 et #29, et correspondent aux lignes 8, 7, 56, 45 et 42 ;
- les citations sont exactes ;
- aucune ID de substance n'a été substituée à une ID de classe ;
- la lercanidipine et l'éplérénone sont absentes de `data/entities.csv`.

**À valider / décider :**

- la convention de date (`version_date` = date de contenu ou date de publication) ;
- la règle de portée pour une relation de classe dont la source vise une substance, une dose ou une indication ;
- le maintien en quarantaine ou la reformulation de #10/#21 ;
- le maintien avec avertissement de #2/#24/#29 ;
- l'éventuelle extension du périmètre à la lercanidipine et/ou à l'éplérénone (hors P3).

---

## 7. Éléments `NOT VERIFIED` et limites

1. **Décompte manuel exhaustif sur le PDF original (page par page) pour le périmètre exact :** `NOT VERIFIED` comme artefact intégré. Un **recompte indépendant** par script séparé (mêmes règles que `src/make_ansm_entries.py`) sur `data/clean/thesaurus_ansm_2026.txt` donne **415** interactions dans le périmètre projet (voir `docs/ansm_interactions.md` §9, §2 ci‑dessus) ; cela ne constitue pas un audit manuel du PDF brut.
2. **Existence d'une édition distincte du Thésaurus datée du 07/06/2024 :** `NOT VERIFIED`. Aucun fichier d'édition 2024 distinct n'est présent.
3. **Désignation officielle des cinq cas `A_REVOIR` par l'enseignant :** `NOT VERIFIED`. Les cinq cas sont traités ici comme les cinq triplets de portée indiqués dans la demande, mais aucun document d'approbation n'a été trouvé.
4. **Méthode de sélection de l'échantillon de 30 triples :** `NOT VERIFIED`. Aucun script de tirage ni graine n'a été trouvé.
5. **Périmètre futur de la lercanidipine et de l'éplérénone :** `NOT VERIFIED`. Décision P4/enseignant requise.
6. **Exhaustivité des 119 `MEMBRE_DE` :** `NOT VERIFIED`. Les 119 paires sont valides, mais rien ne prouve que les blocs de classes ANSM constituent des listes exhaustives d'appartenance.
7. **Reproductibilité d'un clone propre :** `NOT VERIFIED` à ce stade, car `src/drug_resolver.py` et `data/chunks.jsonl` sont non suivis localement. Ce point est hors du périmètre du présent rapport.

### 7.1 Constat de couverture des classes (distinct de la réconciliation 415)

- **7/40 médicaments n'ont aucun `MEMBRE_DE` :** `DRUG_01_paracetamol`, `DRUG_11_paracetamol_codeine`, `DRUG_14_amoxicilline_acide_clavulanique`, `DRUG_15_cefixime`, `DRUG_16_cefuroxime`, `DRUG_17_ceftriaxone`, `DRUG_23_cotrimoxazole`.
- **5/40 médicaments sont totalement isolés** (aucune appartenance et aucune interaction) : `DRUG_11_paracetamol_codeine`, `DRUG_14_amoxicilline_acide_clavulanique`, `DRUG_15_cefixime`, `DRUG_16_cefuroxime`, `DRUG_23_cotrimoxazole`.
- `DRUG_01_paracetamol` et `DRUG_17_ceftriaxone` ont une interaction mais aucune appartenance.

Ces constats ne changent pas les 415 interactions ni les 62 triples ; ils concernent la couverture des classes et doivent être documentés séparément.

---

## 8. Preuve de non-modification des données

Les empreintes SHA-256 suivantes ont été relevées avant la rédaction de ce rapport. Aucun fichier de données ni triplet n'a été modifié pendant la rédaction.

```text
9735d07828d243ce45e0dbcca2256a7e4615c73ca874c0c18d2f315827848137  data/graph/triples_ansm.jsonl
71c80eebfbce6c9868fc0c1a3705715f1aba77342b7b9d150abb405b4f7442c7  data/graph/triples_ansm_interactions.jsonl
14ad65093ca6ee956f48550ab3c3f2135b048b9f552db9a9a587825f86831ac4  data/records/ansm_entries.jsonl
6ae4d73b5f0277f739798f029a67bc8fb6342bca1fb78f18b1737ead6d0f9b32  data/graph/ansm_interactions_review.jsonl
b895ee3106fe9599fda57e1bb6e874074b308607ad8d16dcab809b76c7059dcd  data/graph/ansm_manual_review_30.jsonl
496bac3afb72e3abd6eedef65fdb97c79b7c06c498f8d8556895471b726826f7  data/graph/validation_ansm_errors.txt
```

### 8.1 Validation courante

- `validate_triples.py` (fonctions importées, sans `main()`, donc sans écriture du fichier d'erreurs) : **181/181 triples valides, 0 erreur**.
- `src/graph_engine.validate_triple` (sans chunks) : **181/181 triples valides, 0 erreur**.
- 62/62 citations d'interaction sont des sous-chaînes exactes de leur enregistrement source.
- 119/119 citations `MEMBRE_DE` sont des sous-chaînes exactes de leur enregistrement source.
- Aucun des 119 `MEMBRE_DE` ne contient de clé `niveau`.
- Aucune violation d'ordre canonique dans les 62 triples.
- Aucune preuve dupliquée dans les 62 triples.

### 8.2 Artefact obsolète

`data/graph/validation_ansm_errors.txt` contient **134 lignes non vides**, toutes de la forme « médicament absent de entities.csv ». Les 35 identifiants `DRUG_` cités sont tous présents dans `data/entities.csv`. Ce fichier ne représente donc **pas** l'état actuel : les validateurs actuels rapportent 0 erreur. Il ne doit pas être présenté comme la validation courante ; il doit être régénéré ou archivé après décision.

---

## 9. Conclusion

La réconciliation interne de l'extraction ANSM est vérifiée :

- **415** interactions extraites ;
- **460** enregistrements avec les **45** définitions de classes ;
- **54** enregistrements source mappés en **62** triples ;
- **30** paires non ordonnées ;
- **361** enregistrements en revue ;
- **119** relations `MEMBRE_DE` ;
- **181** triples P3 valides, **0** erreur.

Les quatre paires à niveaux multiples sont conformes à `docs/ontology.md` ligne 44 : **chaque niveau est conservé avec sa preuve**. Cette conservation ne signifie pas que chaque niveau s'applique automatiquement à tous les membres des classes. Les cinq cas `A_REVOIR` sont bien des problèmes de **portée sémantique**, pas des erreurs de citation. Les recommandations de portée (#2, #10, #21, #24, #29) et la convention de date restent en attente de validation par l'enseignant ou l'équipe.

La date du contenu (**15/09/2023**) reste distincte de la date de modification du PDF (**07/06/2024**) ; cette dernière n'est pas la preuve d'une édition 2024 distincte.

Pour le périmètre exact du projet, un **recompte indépendant** (script séparé, mêmes règles que `src/make_ansm_entries.py`) sur `data/clean/thesaurus_ansm_2026.txt` aboutit à **415** interactions (106+309, 66 blocs retenus), cohérent avec `ansm_entries.jsonl`. Un **audit manuel exhaustif page par page du PDF original** n’est pas consigné ici comme artefact distinct : l’exhaustivité vis-à-vis de l’édition PDF brute reste donc **non vérifiée** par cette méthode manuelle, tandis que la cohérence interne et la traçabilité (preuves/citations/blocs) sont établies.
