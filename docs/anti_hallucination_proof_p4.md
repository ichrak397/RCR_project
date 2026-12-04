# Anti-Hallucination Proof — LLM Extraction (P4: Antibiotics)

## 1. Exact Citation Substring Filter Statistics

| Metric | Triple Count |
| :--- | :---: |
| **Triples before filter** | **284** |
| Verified triples (exact substring match & semantic check) | **270** |
| Rejected triples (unverified / non-specific) | **14** |

## 2. Summary of Manual Audit (30 Random Triples)

| Category | Count | Percentage |
| :--- | :---: | :---: |
| **Correct** | **26** | **86.7%** |
| **Incomplete ground truth** (missing clinical qualifier) | **4** | **13.3%** |
| **Incorrect / Hallucination** | **0** | **0.0%** |

## 3. Detailed Audit Table (30 Triples)

| No | Subject | Predicate | Object | Chunk ID | Citation | Manual Verdict |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `DRUG_25_gentamicine` | `TRAITE` | `IND_gram_negative_infections` | `gentamicine_dailymed_indications_001_p02` | "Gentamicin injection may be considered as initial therapy in suspected or confirmed gram-negative infections" | Correct |
| 2 | `DRUG_19_clarithromycine` | `CONTRE_INDIQUE_DANS` | `CI_lomitapide_lovastatin_and_simvastatin` | `clarithromycine_dailymed_contre_indications_001` | "Lomitapide, lovastatin, and simvastatin ( 4.5)" | Correct |
| 3 | `DRUG_21_levofloxacine` | `TRAITE` | `IND_pneumonia` | `levofloxacine_dailymed_indications_001` | "Pneumonia: Nosocomial ( 1.1) and Community Acquired ( 1.2,  1.3)" | Correct |
| 4 | `DRUG_21_levofloxacine` | `TRAITE` | `IND_cellulitis` | `levofloxacine_dailymed_indications_008` | "cellulitis" | Correct |
| 5 | `DRUG_18_azithromycine` | `TRAITE` | `IND_acute_bacterial_sinusitis_in_adults` | `azithromycine_dailymed_indications_001` | "Acute bacterial sinusitis in adults" | Correct |
| 6 | `DRUG_22_doxycycline` | `TRAITE` | `IND_anthrax_including_inhalational_anthrax` | `doxycycline_dailymed_indications_001_p02` | "Anthrax due to Bacillus anthracis, including inhalational anthrax (post-exposure): to reduce the incidence or progression of disease following exposure to aerosolized Bacillus anthracis." | Correct |
| 7 | `DRUG_20_ciprofloxacine` | `TRAITE` | `IND_lower_respiratory_tract_infection_caused_by_pseudomonas_aeruginosa` | `ciprofloxacine_dailymed_indications_011` | "Ciprofloxacin is indicated in adult patients for treatment of lower respiratory tract infections caused by Escherichia coli, Klebsiella pneumoniae, Enterobacter cloacae, Proteus mirabilis, Pseudomonas aeruginosa, Haemophilus influenzae, Haemophilus parainfluenzae,or Streptococcus pneumoniae." | Correct |
| 8 | `DRUG_22_doxycycline` | `TRAITE` | `IND_yaws` | `doxycycline_dailymed_indications_001_p02` | "Yaws caused by Treponema pallidum subspecies pertenue." | Correct |
| 9 | `DRUG_22_doxycycline` | `TRAITE` | `IND_campylobacter_fetus_infection` | `doxycycline_dailymed_indications_001_p02` | "Campylobacter fetus infections caused by Campylobacter fetus." | Correct |
| 10 | `DRUG_18_azithromycine` | `TRAITE` | `IND_genital_ulcer_disease_in_men` | `azithromycine_dailymed_indications_001` | "Genital ulcer disease in men" | Correct |
| 11 | `DRUG_21_levofloxacine` | `TRAITE` | `IND_infections_due_to_streptococcus_pyogenes` | `levofloxacine_dailymed_indications_008` | "or Streptococcus pyogenes" | Incomplete ground truth |
| 12 | `DRUG_22_doxycycline` | `TRAITE` | `IND_trachoma` | `doxycycline_dailymed_indications_001_p01` | "Trachoma" | Correct |
| 13 | `DRUG_19_clarithromycine` | `TRAITE` | `IND_pharyngitis_tonsillitis` | `clarithromycine_dailymed_indications_001` | "Pharyngitis/Tonsillitis ( 1.4)" | Correct |
| 14 | `DRUG_21_levofloxacine` | `TRAITE` | `IND_acute_bacterial_exacerbation_of_chronic_bronchitis` | `levofloxacine_dailymed_indications_005` | "Acute bacterial exacerbation of chronic bronchitis" | Correct |
| 15 | `DRUG_25_gentamicine` | `TRAITE` | `IND_serious_staphylococcal_infections` | `gentamicine_dailymed_indications_001_p02` | "Gentamicin injection has also been shown to be effective in the treatment of serious staphylococcal infections" | Correct |
| 16 | `DRUG_25_gentamicine` | `TRAITE` | `IND_gastrointestinal_tract_infection_including_peritonitis` | `gentamicine_dailymed_indications_001_p01` | "gastrointestinal tract (including peritonitis)" | Correct |
| 17 | `DRUG_19_clarithromycine` | `CONTRE_INDIQUE_DANS` | `CI_hypersensitivity_to_clarithromycin_or_any_macrolide_drug` | `clarithromycine_dailymed_contre_indications_001` | "Hypersensitivity to clarithromycin or any macrolide drug ( 4.1)" | Correct |
| 18 | `DRUG_20_ciprofloxacine` | `TRAITE` | `IND_acute_sinusitis_caused_by_streptococcus_pneumoniae` | `ciprofloxacine_dailymed_indications_013` | "Ciprofloxacin is indicated in adult patients for treatment of acute sinusitis caused by Haemophilus influenzae, Streptococcus pneumoniae,or Moraxella catarrhalis." | Correct |
| 19 | `DRUG_25_gentamicine` | `CONTRE_INDIQUE_DANS` | `CI_hypersensitivity_to_gentamicin` | `gentamicine_dailymed_contre_indications_001` | "Hypersensitivity to gentamicin is a contraindication to its use." | Correct |
| 20 | `DRUG_13_amoxicilline` | `TRAITE` | `IND_infections_that_are_proven_or_strongly_suspected_to_be_caused_by_bacteria` | `amoxicilline_dailymed_indications_001` | "treat or prevent infections that are proven or strongly suspected to be caused by bacteria" | Incomplete ground truth |
| 21 | `DRUG_21_levofloxacine` | `CONTRE_INDIQUE_DANS` | `CI_known_hypersensitivity_to_levofloxacin_tablets_or_other_quinolones` | `levofloxacine_dailymed_contre_indications_001` | "Known hypersensitivity to levofloxacin tablets or other quinolones" | Correct |
| 22 | `DRUG_14_amoxicilline_acide_clavulanique` | `CONTRE_INDIQUE_DANS` | `CI_serious_hypersensitivity_reaction_to_amoxicillin_and_clavulanate_potassium_tablets_or_other_beta_lactams` | `amoxicilline_acide_clavulanique_dailymed_contre_indications_001` | "History of a serious hypersensitivity reaction (e.g., anaphylaxis or Stevens-Johnson syndrome) to amoxicillin and clavulanate potassium tablets or to other beta-lactams (e.g., penicillins and cephalosporins)." | Correct |
| 23 | `DRUG_22_doxycycline` | `TRAITE` | `IND_tick_fevers` | `doxycycline_dailymed_indications_001_p01` | "tick fevers" | Correct |
| 24 | `DRUG_25_gentamicine` | `TRAITE` | `IND_meningitis` | `gentamicine_dailymed_indications_001_p01` | "serious bacterial infections of the central nervous system (meningitis)" | Correct |
| 25 | `DRUG_21_levofloxacine` | `TRAITE` | `IND_infections_due_to_methicillin_susceptible_staphylococcus_aureus` | `levofloxacine_dailymed_indications_008` | "due to methicillin-susceptible Staphylococcus aureus" | Incomplete ground truth |
| 26 | `DRUG_13_amoxicilline` | `CONTRE_INDIQUE_DANS` | `CI_serious_hypersensitivity_reaction_to_amoxicillin_or_other_beta_lactams` | `amoxicilline_dailymed_contre_indications_001` | "History of a serious hypersensitivity reaction (e.g., anaphylaxis or Stevens-Johnson syndrome) to amoxicillin capsules or to other beta-lactams (e.g., penicillins or cephalosporins)." | Correct |
| 27 | `DRUG_18_azithromycine` | `TRAITE` | `IND_acute_bacterial_exacerbations_of_chronic_bronchitis_in_adults` | `azithromycine_dailymed_indications_001` | "Acute bacterial exacerbations of chronic bronchitis in adults" | Correct |
| 28 | `DRUG_18_azithromycine` | `TRAITE` | `IND_community_acquired_pneumonia` | `azithromycine_dailymed_indications_002` | "Community-acquired pneumonia due to Chlamydophila pneumoniae, Haemophilus influenzae, Mycoplasma pneumoniae, or Streptococcus pneumoniae in patients appropriate for oral therapy." | Incomplete ground truth |
| 29 | `DRUG_22_doxycycline` | `TRAITE` | `IND_brucellosis` | `doxycycline_dailymed_indications_001_p01` | "Brucellosis" | Correct |
| 30 | `DRUG_13_amoxicilline` | `TRAITE` | `IND_genitourinary_tract_infections` | `amoxicilline_dailymed_indications_002_p01` | "Infections of the Genitourinary Tract" | Correct |