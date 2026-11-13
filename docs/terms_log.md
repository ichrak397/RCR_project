## ANSM - Thésaurus des interactions médicamenteuses

- **Source**: ANSM (Agence nationale de sécurité du médicament et des produits de santé, France)
- **Documents**: référentiel national des interactions médicamenteuses, index des substances, index des classes thérapeutiques
- **URL**: https://ansm.sante.fr/documents/reference/thesaurus-des-interactions-medicamenteuses-1
- **Date de collecte**: 13/11/2026
- **Date de publication**: référentiel 07/06/2024 ; index des substances 15/09/2023 ; index des classes 15/09/2023 (dates différentes, publiées ainsi par l'ANSM)
- **Autorité**: niveau 3 (référence institutionnelle étrangère, complément, jamais substitut à la source algérienne)
- **Langue**: FR
- **Fichiers**: `thesaurus_ansm_2024-06.pdf`, `index_substances_ansm_2023-09.pdf`, `index_classes_ansm_2023-09.pdf`

### Conditions d'utilisation (page "Mentions légales", mise à jour le 29/05/2026, consultée le 13/11/2026)

- Réutilisation autorisée sous conditions (CRPA): informations non altérées, sens non dénaturé, source et date de dernière mise à jour mentionnées.
- Contenu protégé par le droit d'auteur.
- Logo ANSM: autorisation écrite requise, ne pas l'utiliser.
- Pas d'intégration (iframe) des pages ANSM dans un autre site.
- Aucune interdiction explicite de téléchargement ni de collecte automatique dans cette page.
- Avertissement ANSM: les informations du site améliorent, mais ne remplacent pas, la relation entre le patient et son médecin.

### robots.txt

- Consulté le 13/11/2026 (https://ansm.sante.fr/robots.txt): `User-agent: *` / `Allow: /`. Aucune interdiction pour les robots.
- Téléchargement fait manuellement (3 fichiers), donc pas de collecte automatique.

### Décision

- Téléchargement manuel de 3 fichiers PDF. Pas de logo ANSM.

### Conséquences pour le projet

- Conserver les phrases d'origine, ne pas reformuler les interactions.
- Afficher la source et la date de publication avec chaque interaction citée.
- Conserver le niveau de chaque interaction (contre-indication, association déconseillée, précaution d'emploi, à prendre en compte).
- Le Thésaurus est un guide d'aide à la prescription: il ne remplace pas la relation patient-médecin. Pharmeazor ne prescrit ni ne diagnostique.
- Dépôt Git privé, par précaution (contenu protégé par le droit d'auteur).

---

## DailyMed (NLM / NIH, États-Unis)

- **Source**: DailyMed, National Library of Medicine (NLM), NIH
- **Documents**: notices officielles américaines (labeling soumis à la FDA par les laboratoires)
- **URL**: https://dailymed.nlm.nih.gov/dailymed/
- **API**: https://dailymed.nlm.nih.gov/dailymed/services/v2/
- **Date de collecte**: 13/11/2026
- **Autorité**: niveau 3 (référence institutionnelle étrangère, complément, jamais substitut)
- **Langue**: EN

### Conditions d'utilisation (pages "Copyright" et "Disclaimers" de NLM, dernière révision 02/12/2024, consultées le 13/11/2026)

- Les œuvres du gouvernement américain ne sont pas protégées par le droit d'auteur aux États-Unis; mention demandée: « Source: National Library of Medicine ».
- Les contenus fournis par des entreprises ou tiers peuvent être protégés; la reproduction au-delà du fair use exige l'autorisation du détenteur. L'utilisateur est responsable de vérifier les restrictions.
- Les notices DailyMed sont soumises à la FDA par les laboratoires; le NLM ne les relit pas avant publication.
- Le texte « in use » sur DailyMed peut différer de la dernière version approuvée par la FDA (Drugs@FDA).
- DailyMed contient aussi des produits hors périmètre (compléments alimentaires, cosmétiques, dispositifs médicaux, produits vétérinaires, produits non approuvés): à écarter.
- Logo NLM: ne pas l'utiliser.
- Le NLM ne fournit pas de conseil médical.

### robots.txt

- Consulté le 13/11/2026: https://dailymed.nlm.nih.gov/robots.txt redirige vers la page d'accueil (https://dailymed.nlm.nih.gov/dailymed/index.cfm). Aucun fichier robots.txt lisible, donc aucune règle publiée pour les robots.

### API (page "Application Development Support: Web Services", consultée le 13/11/2026)

- Service REST officiel v2, lecture seule (GET), réponses JSON ou XML, sans clé.
- Téléchargement PDF documenté: `downloadpdffile.cfm?setId={setid}`; l'en-tête `X-DAILYMED-LABEL-LAST-UPDATED` donne la date de dernière mise à jour du label.
- Aucune limite de débit indiquée sur la page.

### Décision

- Collecte automatique via l'API officielle v2 uniquement (pas de scraping des pages HTML), pause de 2 secondes entre requêtes.
- Enregistrer pour chaque label la date `X-DAILYMED-LABEL-LAST-UPDATED` dans la feuille de provenance.
- Ne garder que les médicaments humains (rx ou OTC); écarter les autres types de produits.
- Médicaments sans label DailyMed: notés "aucun label trouvé" dans la feuille de provenance.

### Conséquences pour le projet

- Afficher « Source: National Library of Medicine (DailyMed) » avec la date de collecte pour toute information tirée de DailyMed.
- Signaler que la notice est américaine et peut différer de la notice algérienne; source de complément seulement.
- Dépôt Git privé; ne pas redistribuer les notices.