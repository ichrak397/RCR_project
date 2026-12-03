# Évaluation Semaine 2 — Test hors réglage (10 questions), Refus hors corpus & Couverture des 40 médicaments

**Protocole d'évaluation :**
- **Corpus indexé :** `data/chunks.jsonl` (**13 600 chunks** validés, 0 erreur) et `data/entities.csv` (**40 DCI**).
- **Jeu de test aveugle :** `tests/benchmark_heldout_10.csv` (**10 questions cliniques inédites** + **3 questions hors corpus**), rédigées sur des médicaments et chunks absents des benchmarks de réglage (13 et 25 questions), sans aucune modification des paramètres ou boosts de `bm25_v4.py`, `similarity_search.py` et `hybrid_search_v2.py`.
- **Script reproductible :** `python src/evaluate_heldout.py`.

---

## 1. Évaluation comparative hors réglage (10 questions inédites)

| ID | Section | Question | BM25 R@5 | BM25 MRR | Sémantique R@5 | Sémantique MRR | Hybride R@5 | Hybride MRR |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| H01 | Indications | Pour quelles pathologies le naproxène est-il indiqué ? | 1 | 1.00 | 1 | 0.50 | 1 | 1.00 |
| H02 | Indications | Quelles sont les indications thérapeutiques du méloxicam ? | 1 | 0.33 | 1 | 0.25 | 1 | 0.33 |
| H03 | Indications | Quelles infections peuvent être traitées par la céfixime ? | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| H04 | Posologie | Quelle est la posologie recommandée de l'azithromycine chez l'adulte ? | 1 | 0.50 | 1 | 0.20 | 1 | 0.33 |
| H05 | Effets indésirables | Quels sont les effets indésirables rénaux de la gentamicine ? | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| H06 | Interactions | Quelles sont les interactions médicamenteuses du périndopril avec les diurétiques et le lithium ? | 1 | 0.50 | 1 | 0.50 | 1 | 0.50 |
| H07 | Contre-indications | Quelles sont les contre-indications du valsartan selon l'EMA ? | 1 | 0.50 | 1 | 0.50 | 1 | 0.50 |
| H08 | Interactions | Quelles sont les interactions de la spironolactone avec le potassium et les AINS ? | 1 | 0.25 | 1 | 1.00 | 1 | 0.33 |
| H09 | Effets indésirables | Quels sont les effets indésirables rapportés pour l'indapamide ? | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| H10 | Effets indésirables | Quels effets indésirables surviennent au début d'un traitement par méthyldopa ? | 1 | 1.00 | 1 | 0.50 | 1 | 1.00 |
| **Moyenne** | **10 questions** | **Score global hors réglage** | **100 % (10/10)** | **0.7083** | **100 % (10/10)** | **0.6450** | **100 % (10/10)** | **0.7000** |

**Analyse :**
- Les 3 moteurs atteignent **100 % de Recall@5 (10/10)** sur ce jeu inédit composé exclusivement de requêtes cross-lingues (**questions en français → notices DailyMed/EMA en anglais**), confirmant l'absence de sur-ajustement (overfitting) aux benchmarks de 13 et 25 questions.
- **BM25 (`bm25_v4`)** et **Hybride RRF (`hybrid_search_v2`)** obtiennent les meilleurs classements moyens (**MRR 0.7083** et **0.7000**), tandis que la recherche **Sémantique exacte (`similarity_search`)** maintient un rappel parfait (**MRR 0.6450**).

---

## 2. Questions hors corpus (évaluation du refus / zéro hallucination)

Taux de refus correct : **3 / 3 (100 %)** — déclenchement **déterministe pré-LLM** (aucune génération extrapolée).

| ID | Cas testé | Question | Refus propre | Réponse du pipeline RAG |
| :--- | :--- | :--- | :---: | :--- |
| OOC01 | Hors corpus (DCI absente) | Quelle est la posologie quotidienne de l'insuline glargine chez l'adulte ? | **OUI** | L'information demandée ne figure pas dans les sources cliniques officielles du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et sources cliniques disponibles). Aucune donnée n'a été extrapolée. |
| OOC02 | Hors corpus (DCI absente) | Quelles sont les contre-indications de la warfarine pendant la grossesse ? | **OUI** | L'information demandée ne figure pas dans les sources cliniques officielles du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et sources cliniques disponibles). Aucune donnée n'a été extrapolée. |
| OOC03 | Hors corpus (RCP absent — Nomenclature seule) | Quels sont les effets indésirables et la posologie du néfopam selon la notice officielle ? | **OUI** | L'information demandée ne figure pas dans les sources cliniques officielles du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et sources cliniques disponibles). Aucune donnée n'a été extrapolée. |

---

## 3. Couverture chiffrée des 40 médicaments (`data/entities.csv`)

Synthèse alignée avec `NOTE_COUVERTURE.md` et `data/chunks.jsonl` (**13 600 chunks indexés**) :

| Catégorie de couverture | Nombre | Pourcentage | Médicaments concernés |
| :--- | :---: | :---: | :--- |
| **Notice officielle algérienne (ANPP — Tier 1)** | **14 / 40** | 35,0 % | paracétamol, ibuprofène, diclofénac, kétoprofène, acide acétylsalicylique, piroxicam, célécoxib, tramadol, ciprofloxacine, métronidazole, amlodipine, losartan, bisoprolol, hydrochlorothiazide |
| **Source étrangère uniquement (DailyMed / EMA — Tier 3, ANPP absente)** | **25 / 40** | 62,5 % | naproxène, méloxicam, paracétamol + codéine, amoxicilline, amoxicilline + acide clavulanique, céfixime, céfuroxime, ceftriaxone, azithromycine, clarithromycine, lévofloxacine, doxycycline, cotrimoxazole (sulfaméthoxazole + triméthoprime), gentamicine, clindamycine, nifédipine, périndopril, ramipril, énalapril, valsartan, aténolol, nébivolol, indapamide, spironolactone, méthyldopa |
| **Source clinique absente (Nomenclature MIPH seule — Tier 2)** | **1 / 40** | 2,5 % | néfopam |
| **Source totalement absente** | **0 / 40** | 0,0 % | — |