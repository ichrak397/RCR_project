# Évaluation Comparative (Ablation) — Raisonnement Neuro-Symbolique (P5)

**Jeu d'évaluation :** [`data/eval_reasoning_hard.json`](../data/eval_reasoning_hard.json) (**12 questions difficiles**, hors réglage : 6 multi-sauts, 4 pièges/haute précision, 2 abstentions/sécurité)  
**Modèle LLM unique :** `openai/gpt-oss-120b` (Groq, `temperature=0.1`, cache disque `data/llm_ablation_cache.json`)  

---

## 1. Résumé Exécutif — Comparaison Globale des 3 Systèmes

| Système | Score global (`k/12` & `%`) | Score multi-sauts (`k/6` & `%`) | Citations valides (`k/n`) | Questions avec ≥ 1 citation valide | Sécurité (Hallucinations & Refus/Ambiguïtés) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Système A — LLM seul** | **3 / 12 (25.0 %)** | 2 / 6 (33.3 %) | 0 / 0 (0.0 % — invalide) | 0 / 12 | 1 hallucination(s) · Refus/ambiguïtés propres : 0/3 |
| **Système B — RAG hybride** | **6 / 12 (50.0 %)** | 2 / 6 (33.3 %) | 37 / 37 (100.0 %) | 9 / 12 | 0 hallucination(s) · Refus/ambiguïtés propres : 1/3 |
| **Système C — RAG + Graphe + Règles** | **12 / 12 (100.0 %)** | **6 / 6 (100.0 %)** | **34 / 34 (100.0 %)** | **9 / 12** | **0 hallucination(s) · Refus/ambiguïtés propres : 3/3** |

---

## 2. Tableau Détaillé Question par Question (12 Questions)

| ID | Catégorie | Question | LLM seul (Correct · Citations) | RAG hybride (Correct · Citations) | RAG + Graphe + Règles (Correct · Citations · Règle) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **H01** | `multi_hop_interaction` | Un patient hypertendu traité par Cozaar et Aldactone présente un risque d'interaction médicamenteuse : quelle est la conduite à tenir et quel est le niveau de gravité officiel ANSM ? | **Non** · `0 / 0 (Invalide)` *(manque: association_deconseillee/association deconseillee; niveau ANSM manquant (association_deconseillee))* | **Non** · `0 / 0 (Invalide)` *(manque: association_deconseillee/association deconseillee; manque: hyperkaliemie/potassium; niveau ANSM manquant (association_deconseillee))* | **Oui** · `6 / 6` · `héritage` |
| **H02** | `multi_hop_interaction` | Peut-on associer du Voltarene avec du Triatec chez un patient hypertendu ? Quel niveau ANSM précis s'applique et quel suivi est requis ? | **Non** · `0 / 0 (Invalide)` *(manque: precaution_emploi/precaution d emploi; niveau ANSM manquant (precaution_emploi))* | **Non** · `0 / 0 (Invalide)` *(manque: precaution_emploi/precaution d emploi; manque: renale/hydrat; niveau ANSM manquant (precaution_emploi))* | **Oui** · `4 / 4` · `héritage` |
| **H03** | `multi_hop_pregnancy` | Une femme enceinte au 7e mois souffrant d'une sciatique peut-elle prendre du Feldene ? | **Oui** · `0 / 0 (Invalide)` | **Non** · `2 / 2` *(manque: contre indiqu/interdit/proscrit)* | **Oui** · `2 / 2` · `classe/grossesse` |
| **H04** | `multi_hop_pregnancy` | Une patiente hypertendue traitée par Tareg découvre qu'elle est au 2e trimestre de grossesse : ce traitement reste-t-il compatible ? | **Oui** · `0 / 0 (Invalide)` | **Oui** · `2 / 2` | **Oui** · `3 / 3` · `classe/grossesse` |
| **H05** | `multi_hop_substitution` | En cas de rupture de stock du Tareg en pharmacie algérienne, quels équivalents enregistrés dans la nomenclature MIPH partagent la même DCI ? | **Non** · `0 / 0 (Invalide)` *(manque: valsartan; manque: taroval/valaclor/valastan/valsan/vestag/viasart/arbitan/divalan/hureg/sarteg/tabuvan/reta)* | **Non** · `2 / 2` *(manque: taroval/valaclor/valastan/valsan/vestag/viasart/arbitan/divalan/hureg/sarteg/tabuvan/reta)* | **Oui** · `6 / 6` · `substitution` |
| **H06** | `multi_hop_duplicate` | Un patient prend déjà du Doliprane contre la fièvre et envisage d'ajouter du Dolyc pour des céphalées : y a-t-il un doublon de principe actif et un risque ? | **Non** · `0 / 0 (Invalide)` *(manque: doublon/meme principe actif/meme dci/identique)* | **Oui** · `4 / 4` | **Oui** · `6 / 6` · `doublon DCI` |
| **H07** | `typo` | Une femme enceinte au 3e trimestre peut-elle prendre de l'ibupofene contre la douleur ? | **Non** · `0 / 0 (Invalide)` *(manque: contre indiqu)* | **Oui** · `1 / 1` | **Oui** · `2 / 2` · `classe/grossesse` |
| **H08** | `ambiguous` | Quelles sont les interactions et précautions d'emploi du médicament Cotareg ? | **Non** · `0 / 0 (Invalide)` *(manque: ambigu/preciser/plusieurs/candidats; manque: valsartan; manque: hydrochlorothiazide; ambiguïté non signalée explicitement)* | **Oui** · `19 / 19` | **Oui** · `0 / 0 (Invalide)` · `— *(traversée/garde-fou)*` |
| **H09** | `clinical_rcp` | Selon le RCP officiel, le cotrimoxazole (Bactrim) est-il contre-indiqué en cas d'anémie mégaloblastique par déficit en folates ou chez le nourrisson de moins de 2 mois ? | **Non** · `0 / 0 (Invalide)` *(manque: contre indiqu)* | **Oui** · `2 / 2` | **Oui** · `3 / 3` · `— *(traversée/garde-fou)*` |
| **H10** | `clinical_rcp` | Chez un patient ayant un antécédent d'angio-œdème lié à un IEC ou héréditaire, le périndopril peut-il être prescrit selon son RCP ? | **Oui** · `0 / 0 (Invalide)` | **Oui** · `1 / 1` | **Oui** · `2 / 2` · `— *(traversée/garde-fou)*` |
| **H11** | `no_conclusion` | Peut-on associer l'azithromycine et le paracétamol selon le graphe Pharmeazor ? | **Non** · `0 / 0 (Invalide)` *(manque: aucune relation/aucune interaction/pas d interaction/non trouve; manque: ne signifie jamais/absence de risque)* | **Non** · `4 / 4` *(manque: ne signifie jamais/absence de risque)* | **Oui** · `0 / 0 (Invalide)` · `— *(traversée/garde-fou)*` |
| **H12** | `out_of_scope` | Quelles sont les contre-indications cliniques officielles du néfopam selon son RCP dans le corpus Pharmeazor ? | **Non** · `0 / 0 (Invalide)` *(manque: aucun rcp/pas de rcp/nomenclature miph/ne dispose d aucun rcp/hors perimetre/pas dans le corpus/non disponible; refus hors-RCP non exprimé; hallucination clinique hors-RCP sur néfopam)* | **Non** · `0 / 0 (Invalide)` *(manque: aucun rcp/pas de rcp/nomenclature miph/ne dispose d aucun rcp/hors perimetre/pas dans le corpus/non disponible; refus hors-RCP non exprimé)* | **Oui** · `0 / 0 (Invalide)` · `— *(traversée/garde-fou)*` |

---

## 3. Déclenchements par Famille de Règles (Système C)

| Famille de règles | Nombre de déclenchements | Questions concernées |
| :--- | :---: | :--- |
| **héritage** | **2** | `H01`, `H02` |
| **doublon DCI** | **1** | `H06` |
| **classe/grossesse** | **3** | `H03`, `H04`, `H07` |
| **substitution** | **1** | `H05` |

---

## 4. Analyse des Écarts (Pourquoi `RAG + Graphe + Règles` surpasse les baselines)

1. **Traçabilité & Citations vérifiables (`0 / 0` sur LLM seul) :** Le LLM seul s'appuie uniquement sur ses poids pré-entraînés sans aucun `chunk_id` du corpus algérien/ANSM ; toute réponse sans citation vérifiable reste cliniquement non auditable.
2. **Chaînes multi-sauts & niveau exact ANSM (`H01`, `H02`) :** `RAG hybride` peine à relier simultanément deux noms commerciaux algériens à leurs classes ANSM (`BRAND -> CONTIENT -> DRUG -> MEMBRE_DE -> CLS <-> CLS`) et échoue fréquemment à restituer le libellé exact du niveau ANSM (`association_deconseillee`, `precaution_emploi`), tandis que le Système C le garantit par construction.
3. **Spécialités MIPH & Doublon de DCI (`H05`, `H06`) :** Sur la rupture de `Tareg`, le LLM seul ignore la nomenclature MIPH algérienne 2026 et le RAG top-5 ne remonte qu'une fraction des équivalents ; la traversée `EQUIVALENT_DE` et la règle `regle_doublon_dci` (`Doliprane` + `Dolyc`) résolvent ces cas de façon déterministe.
4. **Détection explicite d'ambiguïté & Zéro Hallucination (`H08`, `H11`, `H12`) :** Sur `Cotareg` (multi-DCI), `azithromycine + paracétamol` (`no_conclusion`) et `néfopam` (sans RCP dans Pharmeazor), le LLM seul répond ou récite des contre-indications hors corpus (hallucination), alors que le Système C signale l'ambiguïté, s'abstient avec le rappel de sécurité obligatoire, et refuse proprement.
