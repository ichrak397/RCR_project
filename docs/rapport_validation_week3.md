# Rapport de validation — Semaine 3

## 1. Objectif

L’objectif de cette étape est de fusionner les triples validés, de construire le graphe de connaissances et de vérifier son fonctionnement à travers les requêtes de démonstration.

## 2. Fusion des données

Les fichiers de triples sélectionnés ont été regroupés dans :

`data/graph/triples_week3_merged.jsonl`

La fusion contient **2 417 triples** provenant de plusieurs sources et fichiers.

## 3. Validation du graphe

Le moteur `graph_engine.py` a été exécuté avec succès.

Résultats obtenus :

- Triples en entrée : **2 417**
- Faits uniques après déduplication : **2 293**
- Doublons exacts : **0**
- Nœuds : **1 620**
- Arêtes : **2 293**
- Preuves : **2 417**
- Nœuds isolés : **0**
- Triples rejetés : **0**
- Conflits de niveaux d’interaction détectés : **4**

### Répartition des nœuds

- Substance : 40
- Classe : 43
- Indication : 280
- Contre-indication : 172
- Médicament : 1 085

### Répartition des relations

- MEMBRE_DE : 119
- TRAITE : 366
- CONTRE_INDIQUE_DANS : 223
- INTERAGIT_AVEC : 34
- CONTIENT : 1 173
- EQUIVALENT_DE : 378

## 4. Analyse des conflits d’interactions

Quatre paires d’interactions présentent plusieurs niveaux ANSM.

Après vérification des preuves, ces divergences correspondent à des différences de contexte, de sous-groupes de médicaments ou de conditions d’utilisation.

Ces cas sont considérés comme des divergences contextuelles à examiner et non comme des erreurs automatiquement supprimables. Les preuves et les niveaux ANSM sont conservés afin de préserver la traçabilité.

## 5. Tests des requêtes de démonstration

Les cinq requêtes de démonstration ont été exécutées avec succès :

1. Liste des substances présentes dans le graphe : 36 substances.
2. Recherche des classes associées à la spironolactone : 6 classes.
3. Recherche des indications de la spironolactone.
4. Recherche des contre-indications de la spironolactone.
5. Recherche des interactions de la spironolactone.

Les résultats contiennent les informations de provenance et les citations associées.

Des répétitions apparaissent dans certains résultats d’interactions. Elles constituent un point d’amélioration à examiner.

## 6. Conclusion

La validation technique du graphe de la Semaine 3 a été réalisée avec succès : les 2 417 triples ont été traités, aucune donnée n’a été rejetée et les cinq requêtes de démonstration ont retourné des résultats.

Les quatre conflits détectés ont été conservés après vérification de leur contexte. Le graphe et ses statistiques sont disponibles pour les étapes suivantes du projet.

Cette validation technique ne constitue pas une vérification exhaustive de l’exactitude médicale de toutes les informations.