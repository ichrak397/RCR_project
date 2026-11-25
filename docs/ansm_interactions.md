# ANSM - Extraction et contrôle qualité des interactions

## 1. Source

- Document : Thesaurus des interactions médicamenteuses - ANSM
- Édition du document : septembre 2023 (15 septembre 2023).
- Date de publication en ligne utilisée : 2024-06-07.
- PDF original : `data/raw/foreign/thesaurus_ansm_2026.pdf`
- Texte extrait : `data/text/foreign/thesaurus_ansm_2024-06.txt`
- Texte nettoyé : `data/clean/thesaurus_ansm_2026.txt`
- Script : `src/make_ansm_entries.py`

Le fichier texte source contient 18 754 lignes. Parmi elles, 3 218 lignes commencent par `+ ` dans l'ensemble du Thesaurus. Ce nombre concerne le document complet et ne représente pas uniquement les médicaments ciblés par Pharmeazor.

## 2. Périmètre de l'extraction

Le script identifie les blocs correspondant aux médicaments de la liste du projet et aux classes contenant ces médicaments.

Résultats du parsing :
- Blocs totaux détectés : 627
- Blocs retenus : 66
- Blocs de médicaments : 21
- Blocs de classes : 45

Les 21 blocs de médicaments correspondent à 19 médicaments distincts ayant un bloc propre. Les médicaments sans bloc propre sont couverts via leurs classes lorsque celles-ci sont identifiées.

## 3. Résultat de l'extraction

| Catégorie | Nombre d'interactions |
|---|---:|
| Blocs de médicaments | 106 |
| Blocs de classes | 265 |
| Total des interactions | 371 |
| Enregistrements de définition de classes | 45 |
| Total des enregistrements | 416 |

Un enregistrement d'interaction contient les informations suivantes :
- Substance A
- Substance B
- Niveau d'interaction
- Description

Les champs A, B et description sont dérivés respectivement du titre (`heading`) et du texte (`text`) de l'enregistrement. Le niveau est conservé dans le champ `niveau`.

## 4. Contrôle colonne par colonne

Le contrôle porte sur les 371 enregistrements de la section `Interactions`.

| Champ contrôlé | Valeurs renseignées | Valeurs manquantes |
|---|---:|---:|
| Substance A | 371/371 | 0 |
| Substance B | 371/371 | 0 |
| Niveau | 371/371 | 0 |
| Description | 371/371 | 0 |

Résultat : aucun champ manquant parmi les 371 interactions contrôlées.

## 5. Distribution des niveaux d'interaction

| Niveau | Nombre |
|---|---:|
| Contre-indication | 22 |
| Association déconseillée | 76 |
| Précaution d'emploi | 157 |
| À prendre en compte | 88 |
| Contre-indication / Association déconseillée / À prendre en compte | 3 |
| Association déconseillée / À prendre en compte | 5 |
| Association déconseillée / Précaution d'emploi | 14 |
| Contre-indication / Précaution d'emploi | 2 |
| Contre-indication / À prendre en compte | 1 |
| Contre-indication / Association déconseillée / Précaution d'emploi | 1 |
| Contre-indication / Association déconseillée | 2 |
| **Total** | **371** |

Les niveaux composites sont conservés tels qu'identifiés dans la source, sans leur attribuer arbitrairement un niveau unique.

## 6. Contrôle des paires répétées

Le contrôle des paires non ordonnées donne les résultats suivants :

| Indicateur | Résultat |
|---|---:|
| Enregistrements d'interactions | 371 |
| Paires uniques non ordonnées | 347 |
| Paires présentes deux fois | 24 |
| Enregistrements excédentaires | 24 |
| Paires ayant le même niveau | 24/24 |
| Paires ayant la même description | 24/24 |
| Paires présentant une différence | 0 |

Les 24 paires répétées correspondent à des représentations inversées du même couple (A+B et B+A). Les niveaux et les descriptions sont identiques dans les deux sens.

Ces enregistrements sont conservés afin de préserver la traçabilité de l'extraction. Une éventuelle normalisation des paires pourra être réalisée lors de la construction du graphe de connaissances.

## 7. Contrôle de cohérence du parsing et de la génération

Le contrôle automatisé par bloc a donné :

- Interactions détectées dans les blocs de médicaments : 106
- Interactions détectées dans les blocs de classes : 265
- Total attendu selon les blocs retenus : 371
- Interactions générées dans les enregistrements : 371
- Enregistrements de classes : 45
- Total généré : 416

Résultat :
`MATCH: True`

Le nombre d'interactions détectées dans les blocs retenus correspond au nombre d'enregistrements d'interactions générés.

## 8. Limites du contrôle

Le résultat `MATCH: True` vérifie la cohérence entre le parsing des blocs retenus et la génération des enregistrements. Il ne constitue pas, à lui seul, une preuve indépendante que toutes les interactions du PDF concernant les médicaments ciblés ont été détectées.

Le nombre de 3 218 lignes commençant par `+ ` concerne le Thesaurus complet. Il ne doit pas être comparé directement aux 371 interactions extraites, car le périmètre du projet est limité aux médicaments ciblés et à leurs classes identifiées.

Une comparaison indépendante avec l'intégralité des entrées pertinentes du PDF reste à effectuer.

## 9. Statut

- Extraction des interactions ciblées : réalisée.
- Contrôle des quatre champs : validé.
- Distribution des niveaux : vérifiée.
- Contrôle des paires répétées : validé.
- Cohérence parsing / génération : validée.
- Comparaison indépendante avec toutes les entrées pertinentes du PDF : à compléter.
