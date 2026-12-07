# Évaluation & Validation P5 — Semaine 4 (Raisonnement Neuro-Symbolique)

**Projet :** Pharmeazor (Module RCR)  
**Membre :** P5  
**Livrables couverts :** [`src/reasoning_pipeline.py`](../src/reasoning_pipeline.py), [`tests/test_reasoning_w4.py`](../tests/test_reasoning_w4.py), [`src/verify_nomenclature_p5.py`](../src/verify_nomenclature_p5.py), [`data/graph/triples_llm_antalgiques_p5.jsonl`](../data/graph/triples_llm_antalgiques_p5.jsonl), [`data/graph/triples_llm_antibiotiques_p5.jsonl`](../data/graph/triples_llm_antibiotiques_p5.jsonl)

---

## 1. Extraction LLM — Lot P5 (Redistribution P2 : 4 médicaments)

Extraction des relations `TRAITE` et `CONTRE_INDIQUE_DANS` depuis **DailyMed / EMA** via [`src/llm_extract.py`](../src/llm_extract.py) (`openai/gpt-oss-120b`, Groq) avec vérification verbatim des citations et validation par [`src/graph_engine.py`](../src/graph_engine.py).

| Fichier | Médicaments (DCI) | Chunks | Appels Groq | Triplets valides | Rejets |
| :--- | :--- | :---: | :---: | :---: | :---: |
| [`triples_llm_antalgiques_p5.jsonl`](../data/graph/triples_llm_antalgiques_p5.jsonl) | paracétamol, ibuprofène, diclofénac | 7 | 7 | **31** | **0** |
| [`triples_llm_antibiotiques_p5.jsonl`](../data/graph/triples_llm_antibiotiques_p5.jsonl) | cotrimoxazole | 3 | 3 | **16** | **0** |
| **Total Semaine 4 (P5)** | **3 antalgiques/AINS + 1 antibiotique** | **10** | **10** | **47** | **0** |

---

## 2. Pipeline Neuro-Symbolique (`src/reasoning_pipeline.py`)

Chaîne déterministe suivie d'une synthèse guidée par LLM (`openai/gpt-oss-120b`, avec cache disque et mode déterministe `use_llm=False`) :

1. **Résolution d'entités ([`drug_resolver.py`](../src/drug_resolver.py)) :** DCI FR/EN, marques algériennes/internationales, codes ATC, arabe, tolérance aux fautes et signalement explicite des ambiguïtés.
2. **Raisonnement symbolique :** traversées multi-sauts (2 à 3 sauts) + 4 familles de règles (`regle_heritage_classe`, `regle_doublon_dci`, `regle_classe_grossesse`, `regle_substitution_equivalent`).
3. **Contrat JSON commun :** `rule`, `path`, `conclusion`, `niveau_ansm`, `evidence` (`chunk_id`, `source`, `tier`, `version_date`, `citation`).
4. **Sécurité clinique :** conservation obligatoire du niveau ANSM sur `INTERAGIT_AVEC`, refus propre hors catalogue / RCP absent, et mention explicite *« L'absence d'une relation dans le graphe de connaissances Pharmeazor ne signifie jamais une absence de risque clinique. »* en cas de `no_conclusion`.
5. **Adaptateur dynamique :** détection automatique de `src/rules_engine.py` (P3), d'éventuels helpers multi-hop dans [`src/graph_engine.py`](../src/graph_engine.py) et de `data/graph/triples_nomenclature.jsonl` (P4) dès leur merge sur la branche courante, avec hydratation déterministe des preuves ANSM ([`ansm_entries.jsonl`](../data/records/ansm_entries.jsonl)) et MIPH ([`chunks.jsonl`](../data/chunks.jsonl)) en attendant.

---

## 3. Résultats des Tests d'Intégration & Non-Régression

**Commande exécutée :** `python -m unittest tests/test_reasoning_w4.py tests/test_name_resolver.py -v`  
**Résultat :** **`15 / 15 PASS`** (`OK` en `13.601s`) — `8/8` tests d'intégration Semaine 4 (exécutés en mode déterministe `use_llm=False`) + `7/7` tests de non-régression Semaine 3 (`resolve_name`).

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

### Exemple de sortie JSON structurée (`Voltarene` + `Cozaar`, `use_llm=False`)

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

*(Note : la sortie complète de `symbolic_findings[0]` contient également les preuves `ansm_classe_anti_inflammatoires_non_steroidiens_0004` et `ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0001`.)*

---

## 4. Contrôle Nomenclature MIPH (25 % P5 — `src/verify_nomenclature_p5.py`)

**Commande :** `python src/verify_nomenclature_p5.py`  
**Statut actuel :** `"status": "missing_input"` (*`data/graph/triples_nomenclature.jsonl` non encore présent sur `main`, en attente du merge P4*).  
Dès le merge de `data/graph/triples_nomenclature.jsonl`, la ré-exécution du script contrôlera le 4e quart des triplets (`CONTIENT` / `EQUIVALENT_DE`) et générera automatiquement `docs/verif_nomenclature_p5.md`.
