# Évaluation Multilingue Pharmeazor (FR / EN / AR — 30 questions)

Jeu de test : [`tests/benchmark_multilingual_30.csv`](../tests/benchmark_multilingual_30.csv) (24 questions in-corpus : 8 FR, 8 EN, 8 AR + 6 questions hors corpus : 2 FR, 2 EN, 2 AR).

## 1. Synthèse par langue (Recall@5 & MRR)

| Langue | Questions | BM25 R@5 | BM25 MRR | Sémantique R@5 | Sémantique MRR | Hybride R@5 | Hybride MRR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Français (FR) | 8 | 100.0% (8/8) | 0.5625 | 100.0% (8/8) | 0.9167 | 100.0% (8/8) | 0.6875 |
| Anglais (EN) | 8 | 87.5% (7/8) | 0.6875 | 87.5% (7/8) | 0.6250 | 87.5% (7/8) | 0.6875 |
| Arabe (AR) | 8 | 75.0% (6/8) | 0.3271 | 75.0% (6/8) | 0.5875 | 75.0% (6/8) | 0.3438 |
| **Total global** | **24** | **87.5% (21/24)** | **0.5257** | **87.5% (21/24)** | **0.7097** | **87.5% (21/24)** | **0.5729** |

## 2. Détail par question in-corpus

| ID | Langue | Section | Question | BM25 R@5 (MRR) | Sémantique R@5 (MRR) | Hybride R@5 (MRR) |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: |
| M_FR01 | FR | Posologie | Quelle est la posologie recommandée du Doliprane suspension buvable chez l'enfant à partir de 3 mois ? | 1 (0.50) | 1 (0.33) | 1 (0.50) |
| M_FR02 | FR | Contre-indications | Dans quelles situations le Voltarène est-il contre-indiqué ? | 1 (0.50) | 1 (1.00) | 1 (1.00) |
| M_FR03 | FR | Effets indésirables | Quels effets indésirables cutanés sont rapportés avec Profénid ? | 1 (0.33) | 1 (1.00) | 1 (0.50) |
| M_FR04 | FR | Indications | Pour quelles douleurs le Xamadol (tramadol) est-il indiqué selon le RCP algérien ? | 1 (1.00) | 1 (1.00) | 1 (1.00) |
| M_FR05 | FR | Contre-indications | Quelles sont les contre-indications du Bactrim (cotrimoxazole) ? | 1 (1.00) | 1 (1.00) | 1 (1.00) |
| M_FR06 | FR | Contre-indications | Quelles réactions d'hypersensibilité contre-indiquent l'Augmentin (amoxicilline + acide clavulanique) ? | 1 (0.33) | 1 (1.00) | 1 (0.50) |
| M_FR07 | FR | Contre-indications | Quelles sont les contre-indications d'Esidrex (hydrochlorothiazide) ? | 1 (0.33) | 1 (1.00) | 1 (0.50) |
| M_FR08 | FR | Contre-indications | Quelles sont les contre-indications de l'énalapril selon l'EMA ? | 1 (0.50) | 1 (1.00) | 1 (0.50) |
| M_EN01 | EN | Indications | What microbiological precaution is recommended before initiating ceftriaxone therapy? | 0 (0.00) | 0 (0.00) | 0 (0.00) |
| M_EN02 | EN | Interactions | What drug interaction occurs between doxycycline and anticoagulant therapy? | 1 (1.00) | 1 (1.00) | 1 (1.00) |
| M_EN03 | EN | Contre-indications | What are the contraindications of levofloxacin tablets? | 1 (0.50) | 1 (0.50) | 1 (0.50) |
| M_EN04 | EN | Indications | Which serious bacterial infections is clindamycin indicated to treat? | 1 (1.00) | 1 (1.00) | 1 (1.00) |
| M_EN05 | EN | Contre-indications | In which cardiac conditions is atenolol contraindicated? | 1 (1.00) | 1 (1.00) | 1 (1.00) |
| M_EN06 | EN | Effets indésirables | What are the most common adverse reactions reported with nebivolol? | 1 (1.00) | 1 (0.50) | 1 (1.00) |
| M_EN07 | EN | Indications | What are the therapeutic indications of losartan in the ANPP leaflet? | 1 (0.50) | 1 (0.50) | 1 (0.50) |
| M_EN08 | EN | Contre-indications | What are the contraindications of bisoprolol according to the official leaflet? | 1 (0.50) | 1 (0.50) | 1 (0.50) |
| M_AR01 | AR | Contre-indications | ما هي موانع استعمال الإيبوبروفين؟ | 1 (0.50) | 1 (1.00) | 1 (0.50) |
| M_AR02 | AR | Indications | ما هي دواعي استعمال الأموكسيسيلين لعلاج الالتهابات البكتيرية؟ | 1 (0.33) | 1 (1.00) | 1 (1.00) |
| M_AR03 | AR | Effets indésirables | ما هي الآثار الجانبية الأكثر شيوعا لدواء سيبروفلوكساسين؟ | 1 (1.00) | 0 (0.00) | 1 (0.33) |
| M_AR04 | AR | Posologie | ما هي الجرعة الموصى بها لدواء أزيثروميسين عند البالغين؟ | 1 (0.33) | 1 (0.20) | 1 (0.25) |
| M_AR05 | AR | Posologie | ما هي الجرعة الموصى بها لدواء أملوديبين لعلاج ارتفاع ضغط الدم عند البالغين؟ | 0 (0.00) | 0 (0.00) | 0 (0.00) |
| M_AR06 | AR | Interactions | ما هي تفاعلات الميترونيدازول مع الكحول؟ | 1 (0.20) | 1 (1.00) | 1 (0.33) |
| M_AR07 | AR | Indications | ما هي دواعي استعمال سيفوروكسيم؟ | 0 (0.00) | 1 (1.00) | 0 (0.00) |
| M_AR08 | AR | Indications | ما هي دواعي استعمال دواء بيروكسيكام؟ | 1 (0.25) | 1 (0.50) | 1 (0.33) |

## 3. Refus hors corpus & Zéro Hallucination (FR / EN / AR)

Taux de refus déterministe correct : **6 / 6 (100%)**.

| ID | Langue | Cas | Question | Refus | Motif | Extrait réponse |
| :--- | :---: | :--- | :--- | :---: | :--- | :--- |
| M_FR09 | FR | Hors corpus | Quelle est la posologie de la metformine chez le patient diabétique ? | **OUI** | `drug_out_of_corpus` | L'information demandée ne figure pas dans les sources cliniques officielles du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et sources cl |
| M_FR10 | FR | Hors RCP clinique | Quelles sont les contre-indications du néfopam selon sa notice clinique ? | **OUI** | `no_clinical_rcp_for_drug` | L'information demandée ne figure pas dans les sources cliniques officielles du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et sources cl |
| M_EN09 | EN | Hors corpus | What is the recommended daily dose of insulin glargine in adults? | **OUI** | `drug_out_of_corpus` | The requested information is not available in the official clinical sources of the Pharmeazor corpus (scope limited to the 40 catalogued medicines and available |
| M_EN10 | EN | Hors corpus | What are the contraindications of warfarin during pregnancy? | **OUI** | `drug_out_of_corpus` | The requested information is not available in the official clinical sources of the Pharmeazor corpus (scope limited to the 40 catalogued medicines and available |
| M_AR09 | AR | Hors corpus | ما هي الجرعة اليومية الموصى بها للأنسولين عند البالغين؟ | **OUI** | `drug_out_of_corpus` | المعلومات المطلوبة غير متوفرة في المصادر السريرية الرسمية ضمن قاعدة بيانات Pharmeazor (النطاق مقتصر على قائمة الـ 40 دواءً والنشرات السريرية المتاحة). لم يتم اس |
| M_AR10 | AR | Hors corpus | ما هي موانع استعمال الوارفارين أو الآثار الجانبية لدواء نيفوبام؟ | **OUI** | `no_clinical_rcp_for_drug` | المعلومات المطلوبة غير متوفرة في المصادر السريرية الرسمية ضمن قاعدة بيانات Pharmeazor (النطاق مقتصر على قائمة الـ 40 دواءً والنشرات السريرية المتاحة). لم يتم اس |
