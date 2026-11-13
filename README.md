# Pharmeazor — Base de connaissances médicamenteuses

Projet 2 — Module RCR | M1-IA

## Objectif
Construire un assistant qui lit des documents sur les médicaments (notices, RCP, tableaux d'interactions),
les croise, repère les désaccords et répond aux questions de pharmacien avec citations exactes.

## Structure du dépôt
- `data/raw/official/`  : documents officiels algériens (ANPP, Nomenclature)
- `data/raw/foreign/`   : références institutionnelles étrangères (ANSM, DailyMed, EMA)
- `data/raw/portals/`   : portails professionnels algériens (Pharm'Net, MEDAlgérie, dzair-pharma)
- `data/clean/`         : textes nettoyés (un fichier .txt par document)
- `src/`                : code source (collecte, extraction, recherche, réponse)
- `tests/`              : scripts de test et réponses sauvegardées
- `docs/`               : mission, provenance, liste des médicaments, questions de test

## Règles
- Aucune clé API dans le dépôt (utiliser `.env`).
- Sources officielles d'abord ; pas de forums ni blogs.
- Modèle imposé : `openai/gpt-oss-120b` via Groq (le baseline de la semaine 1 utilise Gemini seul).

## Équipe
| Rôle | Nom |
|------|-----|
| Leader | ... |
| Sources officielles | ... |
| Sources étrangères | ... |
| Liste & portails & questions | ... |
| Baseline LLM | ... |