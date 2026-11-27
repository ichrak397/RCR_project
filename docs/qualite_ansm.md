# Contrôle qualité des données ANSM

## 1. Périmètre

Le contrôle porte sur les données extraites du Thésaurus des interactions
médicamenteuses de l'ANSM.

Les données sources sont conservées dans :
- `data/records/ansm_entries.jsonl`
- `data/text/foreign/thesaurus_ansm_2024-06.txt`

Le périmètre des entités est limité aux médicaments et classes présents
dans les données de référence du projet. Aucun identifiant n'est inventé
pour les participants non reconnus.

## 2. Extraction des interactions

| Indicateur | Résultat |
|---|---:|
| Enregistrements ANSM d'interactions examinés | 415 |
| Triples d'interaction extraits | 62 |
| Chunks distincts représentés par ces triples | 54 |
| Enregistrements nécessitant une révision manuelle | 361 |
| Erreurs de preuve ou de métadonnées détectées parmi les 62 triples | 0 |

Les 361 enregistrements nécessitant une révision se répartissent ainsi :
- 357 : au moins un participant n'est pas reconnu dans les médicaments
  ou classes actuellement référencés.
- 4 : le titre contient plus de deux participants et nécessite une
  interprétation manuelle.

Les participants non reconnus ne sont pas convertis en identifiants
approximatifs. Cette règle évite de créer des relations incorrectes.

## 3. Vérification des preuves

Les 62 triples extraits ont été contrôlés automatiquement.

Les vérifications portent sur :
- l'existence du `chunk_id` dans les enregistrements sources ;
- la présence exacte de la citation dans le texte source ;
- la cohérence de la source ;
- la cohérence de la date de version ;
- la validité du niveau d'interaction.

Résultat : aucune erreur détectée sur ces contrôles.

Cette vérification confirme l'intégrité des preuves et des métadonnées.
Elle ne garantit pas, à elle seule, que toute relation au niveau d'une
classe soit suffisamment précise sur le plan sémantique.

## 4. Vérification manuelle d'un échantillon

Un échantillon de 30 triples a été examiné manuellement en comparant
chaque triple avec son texte source ANSM.

| Résultat | Nombre | Pourcentage |
|---|---:|---:|
| OK | 25 | 83,3 % |
| À revoir | 5 | 16,7 % |
| Total | 30 | 100 % |

Les cinq cas à revoir sont les numéros : 2, 10, 21, 24 et 29.

Le type de problème identifié est :
`PORTEE_DE_LA_RELATION`.

### Nature des cas à revoir

Trois contrôles concernent la relation entre les antagonistes des canaux
calciques et les inhibiteurs puissants du CYP3A4. La source distingue
la lercanidipine des autres antagonistes des canaux calciques :
l'association déconseillée concerne la lercanidipine, tandis que la
précaution d'emploi concerne les autres médicaments de cette classe.

Deux contrôles concernent les diurétiques épargneurs de potassium et
les inhibiteurs de l'enzyme de conversion ou les antagonistes des
récepteurs de l'angiotensine II. La précaution citée mentionne
spécifiquement la spironolactone à certaines doses et l'éplérénone
dans le traitement de l'insuffisance cardiaque.

Dans ces cinq cas, la citation extraite correspond au texte source.
La réserve concerne la généralisation de la relation à toute une classe
pharmacologique. Il s'agit donc d'une limite de portée sémantique,
et non d'une erreur de citation.

## 5. Relations de classe : MEMBRE_DE

L'extraction des appartenances aux classes a produit :

| Indicateur | Résultat |
|---|---:|
| Triples MEMBRE_DE | 119 |
| Paires médicament-classe uniques | 119 |
| Doublons | 0 |
| Chunk IDs invalides | 0 |
| Erreurs de citation | 0 |

Les identifiants de classes sont générés à partir des intitulés ANSM
avec la fonction `make_id("CLS", heading)`.

## 6. Niveaux d'interaction

Les niveaux ANSM sont normalisés selon les valeurs prévues par l'ontologie :

- `contre_indication`
- `association_deconseillee`
- `precaution_emploi`
- `a_prendre_en_compte`

Aucun triple `contre_indication` n'a été extrait dans les 62 triples
actuellement mappés. Le diagnostic effectué indique qu'aucun
enregistrement portant des métadonnées de contre-indication n'a été
entièrement mappé avec les identifiants disponibles.

Cela ne signifie pas que le Thésaurus ANSM ne contient pas de
contre-indications. Ces relations peuvent se trouver parmi les
enregistrements non mappés qui nécessitent une révision.

## 7. Limites et précautions

- Le périmètre actuel repose sur les 40 médicaments et les classes
  référencés dans le projet.
- Les participants absents du référentiel ne sont pas associés à des
  identifiants inventés.
- Les titres comportant plus de deux participants nécessitent une
  interprétation manuelle.
- Certaines relations de classe peuvent masquer des conditions
  particulières portant sur une molécule, une dose ou une indication.
- Les preuves provenant de chunks différents sont conservées même
  lorsqu'elles décrivent une relation identique.
- Les relations symétriques sont représentées dans une seule direction
  canonique afin d'éviter les doublons miroir.

## 8. Conclusion

L'extraction actuelle fournit 62 triples d'interaction et 119 relations
d'appartenance aux classes.

Les contrôles automatiques des preuves et métadonnées n'ont détecté
aucune erreur parmi les 62 triples d'interaction et les 119 relations
`MEMBRE_DE`.

La vérification manuelle de 30 triples a identifié 25 cas conformes
et 5 cas nécessitant une attention particulière sur la portée des
relations de classe.

Les données non mappées et les relations dont la portée est trop large
doivent rester identifiées comme nécessitant une révision avant toute
utilisation dans les réponses du système.
