# Evaluation des Outils Cliniques (P4 - Semaine 5)

| # | Outil | Entree | Statut | Latence (ms) | Resultat / Provenance |
|---|---|---|---|---|---|
| 1 | cockcroft_gault_calculator | {'age_years': 35, 'weight_kg': 75, 'creatinine_umol_l': 80, 'sex': 'M'} | PASS | 0.03 | Fonction renale conservee (>= 60 mL/min) : pas d'ajustement renal standard. |
| 2 | cockcroft_gault_calculator | {'age_years': 82, 'weight_kg': 52, 'creatinine_umol_l': 190, 'sex': 'F'} | warning | 0.0 | Insuffisance renale severe (< 30 mL/min) : AINS contre-indiques, adaptation posologique majeure requise. |
| 3 | cockcroft_gault_calculator | {'age_years': -1, 'weight_kg': 70, 'creatinine_umol_l': 80, 'sex': 'M'} | error | 0.0 | Parametres invalides : age (1-130 ans), poids (>0 kg), creatinine (>0 umol/L) et sexe ('M'/'F') requis. |
| 4 | max_daily_dose_checker | {'dci': 'paracetamol', 'daily_dose_mg': 3000, 'weight_kg': 70} | PASS | 0.04 | Dose conforme : 3000 mg/j <= 4000.0 mg/j (adulte >= 50 kg ou poids non precise). |
| 5 | max_daily_dose_checker | {'dci': 'paracetamol', 'daily_dose_mg': 3500, 'weight_kg': 45} | warning | 0.01 | ALERTE SURDOSAGE : 3500 mg/j depasse le seuil de 3000.0 mg/j (poids < 50 kg). |
| 6 | max_daily_dose_checker | {'dci': 'ibuprofene', 'daily_dose_mg': 1600, 'weight_kg': None} | warning | 0.01 | ALERTE SURDOSAGE : 1600 mg/j depasse le seuil de 1200.0 mg/j (usage courant / automedication). |
| 7 | max_daily_dose_checker | {'dci': 'amoxicilline', 'daily_dose_mg': 2000, 'weight_kg': None} | unavailable | 0.01 | Aucune regle deterministe de dose maximale documentee pour 'amoxicilline'. |
| 8 | openfda_drug_label | {'drug_name': 'Acepral', 'resolved_dci_en': 'aspirin'} | PASS | 1269.81 | live |
| 9 | openfda_drug_label | {'drug_name': 'Clofenal', 'resolved_dci_en': 'diclofenac'} | PASS | 1833.31 | live |
| 10 | openfda_drug_label | {'drug_name': 'Acepral', 'resolved_dci_en': 'aspirin'} | warning | 51.77 | cache |
