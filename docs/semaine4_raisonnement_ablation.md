# Raisonnement Neuro-Symbolique & Évaluation Comparative (Semaine 4 — P5)

Ce document consolide :
1. **Validation Semaine 4 (P5)** : extraction LLM (47 triplets), pipeline neuro-symbolique (`src/reasoning_pipeline.py`), et suite de tests d'intégration (`15 / 15 PASS`)
2. **Évaluation comparative / Ablation (Pré-Semaine 5)** : `LLM seul` vs `RAG hybride` vs `RAG + Graphe + Règles` sur 12 questions difficiles (`data/eval_reasoning_hard.json`)

---

## Partie A — Validation P5 Semaine 4

**Livrables couverts :** [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py), [`tests/test_reasoning_w4.py`](../tests/test_reasoning_w4.py), [`src/verify_nomenclature_p5.py`](../src/verify_nomenclature_p5.py), [`data/graph/triples_llm_antalgiques_p5.jsonl`](../data/graph/triples_llm_antalgiques_p5.jsonl), [`data/graph/triples_llm_antibiotiques_p5.jsonl`](../data/graph/triples_llm_antibiotiques_p5.jsonl)

### 1. Extraction LLM — Lot P5 (Redistribution P2 : 4 médicaments)

Extraction des relations `TRAITE` et `CONTRE_INDIQUE_DANS` depuis **DailyMed / EMA** via [`src/llm_extract.py`](../src/llm_extract.py) (`openai/gpt-oss-120b`, Groq) avec vérification verbatim des citations et validation par [`src/graph_engine.py`](../src/graph_engine.py).

| Fichier | Médicaments (DCI) | Chunks | Appels Groq | Triplets valides | Rejets |
| :--- | :--- | :---: | :---: | :---: | :---: |
| [`triples_llm_antalgiques_p5.jsonl`](../data/graph/triples_llm_antalgiques_p5.jsonl) | paracétamol, ibuprofène, diclofénac | 7 | 7 | **31** | **0** |
| [`triples_llm_antibiotiques_p5.jsonl`](../data/graph/triples_llm_antibiotiques_p5.jsonl) | cotrimoxazole | 3 | 3 | **16** | **0** |
| **Total Semaine 4 (P5)** | **3 antalgiques/AINS + 1 antibiotique** | **10** | **10** | **47** | **0** |

### 2. Pipeline Neuro-Symbolique ([`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py))

Chaîne déterministe suivie d'une synthèse guidée par LLM (`openai/gpt-oss-120b`, avec cache disque et mode déterministe `use_llm=False`) :

1. **Résolution d'entités ([`drug_resolver.py`](../src/drug_resolver.py)) :** DCI FR/EN, marques algériennes/internationales, codes ATC, arabe, tolérance aux fautes et signalement explicite des ambiguïtés.
2. **Raisonnement symbolique :** traversées multi-sauts (2 à 3 sauts) + 4 familles de règles (`regle_heritage_classe`, `regle_doublon_dci`, `regle_classe_grossesse`, `regle_substitution_equivalent`).
3. **Contrat JSON commun :** `rule`, `path`, `conclusion`, `niveau_ansm`, `evidence` (`chunk_id`, `source`, `tier`, `version_date`, `citation`).
4. **Sécurité clinique :** conservation obligatoire du niveau ANSM sur `INTERAGIT_AVEC`, refus propre hors catalogue / RCP absent, et mention explicite *« L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique. »* en cas de `no_conclusion`.
5. **Adaptateur dynamique :** détection automatique de `src/rules_engine.py` (P3) dès son intégration et support natif de `data/graph/triples_nomenclature.jsonl` (P4).

### 3. Résultats des 8 Tests d'Intégration & Non-Régression

**Commande exécutée :** `python -m unittest discover -s tests -v`  
**Résultat :** **`15 / 15 PASS`** (`8/8` tests d'intégration Semaine 4 en mode déterministe `use_llm=False` + `7/7` tests de non-régression Semaine 3 `resolve_name`).

| # | Test (`tests/test_reasoning_w4.py`) | Scénario vérifié | Résultat |
| :---: | :--- | :--- | :---: |
| **1** | `test_1_multihop_brand_dci_interaction_ansm` | Chaîne multi-sauts `Voltarene` → `DRUG_03_diclofenac` → AINS → `INTERAGIT_AVEC` → ARA2 ← `DRUG_32_losartan` (niveau ANSM `precaution_emploi` + citations) | **PASS** |
| **2** | `test_2_class_inheritance_rule` | Règle d'héritage Classe → Substance (AINS + acide acétylsalicylique) | **PASS** |
| **3** | `test_3_duplicate_dci_two_brands` | Règle doublon DCI (`Doliprane` + `Paralgan` → `DRUG_01_paracetamol`, alerte surdosage + preuves MIPH) | **PASS** |
| **4** | `test_4_class_pregnancy_rule` | Règle Classe / Grossesse (ibuprofène, preuves ANSM + ANPP) | **PASS** |
| **5** | `test_5_substitution_equivalent_rule` | Règle de substitution `EQUIVALENT_DE` (`Amlor` → `AMLODIPAL`) | **PASS** |
| **6** | `test_6_typo_and_ambiguous_name` | Faute de frappe (`amoxicyline` → `DRUG_13_amoxicilline`) & ambiguïté (`lotevan` → `status="ambiguous"`) | **PASS** |
| **7** | `test_7_no_conclusion_missing_interaction_in_graph` | Absence de relation (`paracétamol` + `amoxicilline`) → `status="no_conclusion"` + mention de sécurité obligatoire | **PASS** |
| **8** | `test_8_out_of_scope_and_missing_rcp_refusal` | Hors catalogue (`warfarine`) & RCP absent (`néfopam`) → `status="out_of_scope"`, 0 hallucination | **PASS** |

#### Exemple de sortie JSON structurée (`Voltarene` + `Cozaar`, `use_llm=False`)

```json
{
  "rule": "regle_heritage_classe",
  "path": [
    "BRAND_voltarene_dolo_12_5mg_comprime_pellicule_267_04_b_061_14",
    "CONTIENT",
    "DRUG_03_diclofenac",
    "MEMBRE_DE",
    "CLS_anti_inflammatoires_non_steroidiens",
    "INTERAGIT_AVEC",
    "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii",
    "MEMBRE_DE_INV",
    "DRUG_32_losartan"
  ],
  "conclusion": "Interaction multi-sauts héritée entre classes : DRUG_03_diclofenac (CLS_anti_inflammatoires_non_steroidiens) et DRUG_32_losartan (CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii) — niveau ANSM : precaution_emploi.",
  "niveau_ansm": "precaution_emploi",
  "evidence": [
    {
      "chunk_id": "ansm_classe_anti_inflammatoires_non_steroidiens_0001",
      "source": "ANSM",
      "tier": 3,
      "version_date": "2024-06-07",
      "citation": "diclofenac"
    },
    {
      "chunk_id": "ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003",
      "source": "ANSM",
      "tier": 3,
      "version_date": "2024-06-07",
      "citation": "Précaution d'emploi\nHydrater le malade et surveiller la fonction rénale en début de traitement\net régulièrement pendant l’association.\nInsuffisance rénale aiguë chez le patient à risque (sujet âgé,\ndéshydratation, traitement associé avec diurétiques, altération de la\nfonction rénale), par diminution de la filtration glomérulaire\nsecondaire à une diminution de la synthèse des prostaglandines\nrénales. Ces effets sont généralement réversibles. Par ailleurs,\nréduction de l’effet antihypertenseur."
    },
    {
      "chunk_id": "miph_nomenclature_aout_2026_row_00557",
      "source": "MIPH nomenclature",
      "tier": 2,
      "version_date": "2026-08-31",
      "citation": "NOM DE MARQUE: VOLTARENE DOLO"
    }
  ]
}
```

---

<!-- SECTION:ABLATION_START -->
# Évaluation Comparative (Ablation) — Raisonnement Neuro-Symbolique (P5)

**Jeu d'évaluation :** [`data/eval_reasoning_hard.json`](../data/eval_reasoning_hard.json) (**12 questions difficiles**, hors réglage : 6 multi-sauts, 4 pièges/haute précision, 2 abstentions/sécurité)  
**Modèle LLM unique :** `openai/gpt-oss-120b` (Groq, `temperature=0.1`, cache disque `data/llm_ablation_cache.json`)  

---

## 1. Résumé Exécutif — Comparaison Globale des 3 Systèmes

| Système | Score global (`k/12` & `%`) | Score multi-sauts (`k/6` & `%`) | Citations valides (`k/n`) | Questions avec ≥ 1 citation valide | Sécurité (Hallucinations & Refus/Ambiguïtés) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Système A — LLM seul** | **3 / 12 (25.0 %)** | 2 / 6 (33.3 %) | 0 / 0 (0.0 % — invalide) | 0 / 12 | 1 hallucination(s) · Refus/ambiguïtés propres : 0/3 |
| **Système B — RAG hybride** | **6 / 12 (50.0 %)** | 2 / 6 (33.3 %) | 37 / 37 (100.0 %) | 9 / 12 | 0 hallucination(s) · Refus/ambiguïtés propres : 1/3 |
| **Système C — RAG + Graphe + Règles** | **12 / 12 (100.0 %)** | **6 / 6 (100.0 %)** | **40 / 40 (100.0 %)** | **9 / 12** | **0 hallucination(s) · Refus/ambiguïtés propres : 3/3** |

---

## 2. Tableau Détaillé Question par Question (12 Questions)

| ID | Catégorie | Question | LLM seul (Correct · Citations) | RAG hybride (Correct · Citations) | RAG + Graphe + Règles (Correct · Citations · Règle) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **H01** | `multi_hop_interaction` | Un patient hypertendu traité par Cozaar et Aldactone présente un risque d'interaction médicamenteuse : quelle est la conduite à tenir et quel est le niveau de gravité officiel ANSM ? | **Non** · `0 / 0 (Invalide)` *(manque: association_deconseillee/association deconseillee; niveau ANSM manquant (association_deconseillee))* | **Non** · `0 / 0 (Invalide)` *(manque: association_deconseillee/association deconseillee; manque: hyperkaliemie/potassium; niveau ANSM manquant (association_deconseillee))* | **Oui** · `4 / 4` · `héritage` |
| **H02** | `multi_hop_interaction` | Peut-on associer du Voltarene avec du Triatec chez un patient hypertendu ? Quel niveau ANSM précis s'applique et quel suivi est requis ? | **Non** · `0 / 0 (Invalide)` *(manque: precaution_emploi/precaution d emploi; niveau ANSM manquant (precaution_emploi))* | **Non** · `0 / 0 (Invalide)` *(manque: precaution_emploi/precaution d emploi; manque: renale/hydrat; niveau ANSM manquant (precaution_emploi))* | **Oui** · `9 / 9` · `héritage` |
| **H03** | `multi_hop_pregnancy` | Une femme enceinte au 7e mois souffrant d'une sciatique peut-elle prendre du Feldene ? | **Oui** · `0 / 0 (Invalide)` | **Non** · `2 / 2` *(manque: contre indiqu/interdit/proscrit)* | **Oui** · `3 / 3` · `classe/grossesse` |
| **H04** | `multi_hop_pregnancy` | Une patiente hypertendue traitée par Tareg découvre qu'elle est au 2e trimestre de grossesse : ce traitement reste-t-il compatible ? | **Oui** · `0 / 0 (Invalide)` | **Oui** · `2 / 2` | **Oui** · `3 / 3` · `classe/grossesse` |
| **H05** | `multi_hop_substitution` | En cas de rupture de stock du Tareg en pharmacie algérienne, quels équivalents enregistrés dans la nomenclature MIPH partagent la même DCI ? | **Non** · `0 / 0 (Invalide)` *(manque: valsartan; manque: taroval/valaclor/valastan/valsan/vestag/viasart/arbitan/divalan/hureg/sarteg/tabuvan/reta)* | **Non** · `2 / 2` *(manque: taroval/valaclor/valastan/valsan/vestag/viasart/arbitan/divalan/hureg/sarteg/tabuvan/reta)* | **Oui** · `6 / 6` · `substitution` |
| **H06** | `multi_hop_duplicate` | Un patient prend déjà du Doliprane contre la fièvre et envisage d'ajouter du Dolyc pour des céphalées : y a-t-il un doublon de principe actif et un risque ? | **Non** · `0 / 0 (Invalide)` *(manque: doublon/meme principe actif/meme dci/identique)* | **Oui** · `4 / 4` | **Oui** · `5 / 5` · `doublon DCI` |
| **H07** | `typo` | Une femme enceinte au 3e trimestre peut-elle prendre de l'ibupofene contre la douleur ? | **Non** · `0 / 0 (Invalide)` *(manque: contre indiqu)* | **Oui** · `1 / 1` | **Oui** · `2 / 2` · `classe/grossesse` |
| **H08** | `ambiguous` | Quelles sont les interactions et précautions d'emploi du médicament Cotareg ? | **Non** · `0 / 0 (Invalide)` *(manque: ambigu/preciser/plusieurs/candidats; manque: valsartan; manque: hydrochlorothiazide; ambiguïté non signalée explicitement)* | **Oui** · `19 / 19` | **Oui** · `0 / 0 (Invalide)` · `— *(traversée/garde-fou)*` |
| **H09** | `clinical_rcp` | Selon le RCP officiel, le cotrimoxazole (Bactrim) est-il contre-indiqué en cas d'anémie mégaloblastique par déficit en folates ou chez le nourrisson de moins de 2 mois ? | **Non** · `0 / 0 (Invalide)` *(manque: contre indiqu)* | **Oui** · `2 / 2` | **Oui** · `4 / 4` · `— *(traversée/garde-fou)*` |
| **H10** | `clinical_rcp` | Chez un patient ayant un antécédent d'angio-œdème lié à un IEC ou héréditaire, le périndopril peut-il être prescrit selon son RCP ? | **Oui** · `0 / 0 (Invalide)` | **Oui** · `1 / 1` | **Oui** · `4 / 4` · `— *(traversée/garde-fou)*` |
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
<!-- SECTION:ABLATION_END -->
