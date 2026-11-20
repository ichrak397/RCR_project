# Official-source coverage

Generated from the cleaned ANPP RCPs and the August 2026 MIPH nomenclature export.
ANPP RCPs are tier 1; the nomenclature is tier 2. A missing ANPP file means that
the project has no collected tier-1 RCP for that medicine, not that the medicine is
unregistered.

| Medicine | In MIPH nomenclature | ANPP RCP | File |
|---|---:|---|---|
| paracétamol | yes (307 records) | oui | paracetamol_anpp_2026.txt |
| ibuprofène | yes (114 records) | oui | ibuprofene_anpp_2026.txt |
| diclofénac | yes (205 records) | oui | diclofenac_anpp_2026.txt |
| kétoprofène | yes (43 records) | oui | ketoprofene_anpp_2026.txt |
| naproxène | yes (24 records) | non | not collected |
| acide acétylsalicylique | yes (43 records) | oui | acide_acetylsalicylique_anpp_2026.txt |
| méloxicam | yes (9 records) | non | not collected |
| piroxicam | yes (72 records) | oui | piroxicam_anpp_2026.txt |
| célécoxib | yes (35 records) | oui | celecoxib_anpp_2026.txt |
| tramadol | yes (41 records) | oui | tramadol_anpp_2026.txt |
| paracétamol + codéine | yes (19 records) | non | not collected |
| néfopam | yes (2 records) | non | not collected |
| amoxicilline | yes (220 records) | non | not collected |
| amoxicilline + acide clavulanique | yes (80 records) | non | not collected |
| céfixime | yes (27 records) | non | not collected |
| céfuroxime | yes (24 records) | non | not collected |
| ceftriaxone | yes (20 records) | non | not collected |
| azithromycine | yes (34 records) | non | not collected |
| clarithromycine | yes (31 records) | non | not collected |
| ciprofloxacine | yes (47 records) | oui | ciprofloxacine_anpp_2026.txt |
| lévofloxacine | yes (18 records) | non | not collected |
| doxycycline | yes (18 records) | non | not collected |
| cotrimoxazole (sulfaméthoxazole + triméthoprime) | yes (21 records) | non | not collected |
| métronidazole | yes (93 records) | oui | metronidazole_anpp_2026.txt |
| gentamicine | yes (60 records) | non | not collected |
| clindamycine | yes (12 records) | non | not collected |
| amlodipine | yes (134 records) | oui | amlodipine_anpp_2026.txt |
| nifédipine | yes (29 records) | non | not collected |
| périndopril | yes (30 records) | non | not collected |
| ramipril | yes (52 records) | non | not collected |
| énalapril | yes (28 records) | non | not collected |
| losartan | yes (30 records) | oui | losartan_anpp_2026.txt |
| valsartan | yes (128 records) | non | not collected |
| bisoprolol | yes (34 records) | oui | bisoprolol_anpp_2026.txt |
| aténolol | yes (36 records) | non | not collected |
| nébivolol | yes (4 records) | non | not collected |
| hydrochlorothiazide | yes (180 records) | oui | hydrochlorothiazide_anpp_2026.txt |
| indapamide | yes (20 records) | non | not collected |
| spironolactone | yes (10 records) | non | not collected |
| méthyldopa | yes (12 records) | non | not collected |

## Cleaning notes

- PDF running headers and footers were removed by `src/clean_text.py`.
- The adverse-effects tables in the ANPP PDFs may have lost their original
  visual column layout during PDF extraction; treat those passages as flagged
  for manual verification rather than silently reconstructing them.
- The nomenclature is preserved as one complete record per matching medicine row.
