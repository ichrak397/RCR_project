# Official-source coverage

Generated from the cleaned ANPP RCPs and the August 2026 MIPH Excel workbook.

ANPP RCPs are tier 1. MIPH nomenclature is tier 2.

MIPH records are retained from all three workbook sheets:
- Nomenclature Aout 2026
- Non Renouvelés
- Retraits

The MIPH counts below include exact normalized DCI matches
to the project catalogue only.
Unmatched MIPH rows are still retained in the official records.
These counts describe source records, not current medicine availability.

| Medicine | Main nomenclature | Non-renewed | Withdrawals | Total exact matches | ANPP RCP | File |
|---|---:|---:|---:|---:|---|---|
| paracétamol | 89 | 44 | 57 | 190 | oui | paracetamol_anpp_2026.txt |
| ibuprofène | 55 | 16 | 32 | 103 | oui | ibuprofene_anpp_2026.txt |
| diclofénac | 0 | 0 | 91 | 91 | oui | diclofenac_anpp_2026.txt |
| kétoprofène | 25 | 8 | 10 | 43 | oui | ketoprofene_anpp_2026.txt |
| naproxène | 0 | 2 | 4 | 6 | non | not collected |
| acide acétylsalicylique | 8 | 10 | 9 | 27 | oui | acide_acetylsalicylique_anpp_2026.txt |
| méloxicam | 2 | 5 | 2 | 9 | non | not collected |
| piroxicam | 21 | 9 | 40 | 70 | oui | piroxicam_anpp_2026.txt |
| célécoxib | 32 | 0 | 3 | 35 | oui | celecoxib_anpp_2026.txt |
| tramadol | 0 | 0 | 0 | 0 | oui | tramadol_anpp_2026.txt |
| paracétamol + codéine | 0 | 0 | 1 | 1 | non | not collected |
| néfopam | 0 | 0 | 0 | 0 | non | not collected |
| amoxicilline | 0 | 0 | 72 | 72 | non | not collected |
| amoxicilline + acide clavulanique | 1 | 11 | 6 | 18 | non | not collected |
| céfixime | 2 | 2 | 0 | 4 | non | not collected |
| céfuroxime | 0 | 1 | 0 | 1 | non | not collected |
| ceftriaxone | 0 | 5 | 6 | 11 | non | not collected |
| azithromycine | 0 | 0 | 5 | 5 | non | not collected |
| clarithromycine | 21 | 9 | 1 | 31 | non | not collected |
| ciprofloxacine | 0 | 2 | 5 | 7 | oui | ciprofloxacine_anpp_2026.txt |
| lévofloxacine | 0 | 0 | 0 | 0 | non | not collected |
| doxycycline | 2 | 2 | 10 | 14 | non | not collected |
| cotrimoxazole (sulfaméthoxazole + triméthoprime) | 0 | 0 | 0 | 0 | non | not collected |
| métronidazole | 30 | 6 | 30 | 66 | oui | metronidazole_anpp_2026.txt |
| gentamicine | 3 | 10 | 24 | 37 | non | not collected |
| clindamycine | 0 | 3 | 2 | 5 | non | not collected |
| amlodipine | 0 | 0 | 4 | 4 | oui | amlodipine_anpp_2026.txt |
| nifédipine | 0 | 5 | 22 | 27 | non | not collected |
| périndopril | 0 | 0 | 0 | 0 | non | not collected |
| ramipril | 20 | 7 | 13 | 40 | non | not collected |
| énalapril | 0 | 0 | 0 | 0 | non | not collected |
| losartan | 0 | 0 | 0 | 0 | oui | losartan_anpp_2026.txt |
| valsartan | 34 | 1 | 5 | 40 | non | not collected |
| bisoprolol | 0 | 0 | 0 | 0 | oui | bisoprolol_anpp_2026.txt |
| aténolol | 5 | 3 | 26 | 34 | non | not collected |
| nébivolol | 1 | 0 | 0 | 1 | non | not collected |
| hydrochlorothiazide | 0 | 1 | 0 | 1 | oui | hydrochlorothiazide_anpp_2026.txt |
| indapamide | 4 | 1 | 1 | 6 | non | not collected |
| spironolactone | 0 | 0 | 2 | 2 | non | not collected |
| méthyldopa | 0 | 0 | 9 | 9 | non | not collected |

## Interpretation notes

- A zero count means no exact normalized DCI match was found
  in that sheet. It does not prove that the medicine is absent
  under another salt, combination, spelling, or brand name.
- Registration, non-renewal, and withdrawal records are
  preserved separately.
- Historical records must not be interpreted as proof of
  current market availability.
- Missing values in the source workbook remain missing;
  they are not inferred.

## Cleaning notes

- PDF running headers and footers were removed during ANPP cleaning.
- Adverse-effects tables in ANPP PDFs may have lost their original
  visual column layout during extraction. Treat those passages as
  requiring manual verification.
- Each MIPH Excel data row is retained as one record.
- Populated Excel columns are preserved in searchable text
  and structured fields.
- MIPH catalogue coverage uses exact normalized DCI matching only.
  Salt, derivative, combination, and brand relationships require
  separate auditing.
