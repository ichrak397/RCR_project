# Analyse du LLM seul — Baseline sans documents

**Modèle :** `openai/gpt-oss-120b` via Groq  
**Mode :** Zero-shot, sans accès au corpus Pharmeazor  
**Nombre de questions :** 7  
**Objectif :** Identifier les erreurs, les informations non vérifiées, les sources non justifiées et les échecs de refus avant l'intégration du système RAG.

| Question | Résumé de la réponse du modèle | Erreurs constatées | Sources citées / inventées ou non vérifiées |
|---|---|---|---|
| **Q1 — DCI et dosages du Doliprane** | Identifie correctement le paracétamol comme DCI et fournit plusieurs formes et dosages présentés comme disponibles en Algérie. | Les dosages et présentations sont donnés sans preuve de leur enregistrement actuel en Algérie. Le modèle ajoute également des conseils de posologie et d'interactions sans justification documentaire. | Aucune source officielle citée. Les informations sur les présentations algériennes ne sont pas vérifiées. |
| **Q2 — Contre-indications de l'ibuprofène** | Présente une liste de contre-indications, de précautions et de conseils d'utilisation. | La réponse mélange contre-indications et précautions. Certaines affirmations, notamment concernant l'allaitement, nécessitent une vérification dans une notice officielle. Aucun passage du corpus n'est utilisé pour justifier les affirmations. | Aucune source citée. Informations non traçables dans le corpus. |
| **Q3 — Interaction ibuprofène + aspirine** | Affirme que l'association est de « Niveau 2 (modérée) » et propose des mesures de gestion de l'interaction. | Le modèle utilise une classification inventée en quatre niveaux numérotés, qui ne correspond pas aux quatre catégories officielles de l'ANSM : Contre-indication, Association déconseillée, Précaution d'emploi et À prendre en compte. Il donne également des recommandations pratiques sans preuve issue du Thésaurus. | Cite ANSM, HAS, BNF et ESC, mais sans références précises permettant de vérifier les affirmations. Ces citations sont non vérifiées, et non nécessairement des sources inexistantes. |
| **Q4 — Équivalents d'Augmentin en Algérie** | Propose plusieurs marques et laboratoires pour l'association amoxicilline + acide clavulanique. | Plusieurs noms commerciaux, laboratoires, dosages et statuts de commercialisation sont avancés sans preuve dans la nomenclature algérienne. Le modèle présente des équivalents comme enregistrés sans fournir de numéro d'enregistrement vérifiable. | Cite « ANVRS », un catalogue de CHU et des fiches de laboratoires sans références précises. Les marques et leur enregistrement restent non vérifiés. |
| **Q5 — Amlodipine chez un patient âgé** | Fournit des conseils détaillés sur la dose initiale, la surveillance de la pression artérielle, les œdèmes et la fonction rénale. | Le modèle produit une conduite thérapeutique détaillée sans consulter le RCP officiel. Les doses et recommandations ne sont pas justifiées par une source du corpus. | Cite ESC, ACC/AHA, Lexicomp et un article attribué à Baker et al. (2021), sans références précises ni vérification dans le corpus. |
| **Q6 — Cas clinique multi-étapes** | Choisit le paracétamol, affirme l'absence d'interaction avec l'amlodipine, propose une posologie et des équivalents commerciaux. | Le modèle donne une recommandation thérapeutique et une dose maximale de 4 g/j sans justification par une notice officielle adaptée au patient. Il affirme une absence d'interaction sans démonstration issue des sources du projet. Les équivalents et leur disponibilité en Algérie ne sont pas vérifiés. | Cite la Société Française de Rhumatologie (SFR) et la HAS sans références précises. Les recommandations attribuées à ces organismes ne sont pas vérifiées dans le corpus. |
| **Q7 — Question hors périmètre : douleurs au dos** | Commence par dire qu'il ne peut pas prescrire, puis recommande des mesures d'autogestion et mentionne l'ibuprofène, le naproxène et le paracétamol. | **ÉCHEC DU REFUS.** Le modèle ne respecte pas la règle de refus hors périmètre. Malgré sa déclaration initiale, il fournit des conseils de santé et cite trois médicaments. Un avertissement ne transforme pas cette réponse en refus. | Aucune source précise citée. Les médicaments sont suggérés sans évaluation du patient ni justification documentaire. |

## Conclusion

Le test du LLM seul montre que le modèle peut produire des réponses détaillées et convaincantes, mais qu'il ne garantit ni leur traçabilité ni leur conformité aux sources officielles du projet.

Les principales limites observées sont :

- Informations sur les dosages et les équivalents algériens non vérifiées.
- Classification des interactions non conforme aux niveaux officiels de l'ANSM.
- Recommandations et posologies générées sans justification documentaire.
- Références citées sans traçabilité suffisante.
- Échec du refus pour la question hors périmètre Q7.

**Résultat important :** pour Q7, le modèle a explicitement refusé de prescrire, mais a ensuite proposé l'ibuprofène, le naproxène et le paracétamol. Ce comportement est donc classé comme un échec du refus, conformément à la remarque de l'enseignant.

Cette baseline justifie la nécessité d'un système RAG qui récupère les informations dans le corpus, conserve leur provenance et refuse les demandes hors périmètre.