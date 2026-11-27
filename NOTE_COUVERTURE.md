## 1. Documentation des sources du corpus

Le tableau ci-dessous récapitule l'ensemble des sources collectées dans `docs/Provenance.csv` et indexées dans `data/chunks.jsonl`, avec le nombre de documents et de chunks, les dates de version et de collecte, les méthodes d'acquisition et la vérification des conditions d'utilisation :

| Source | Tier | Nombre de documents | Nombre de chunks | Date de version | Date de collecte | Méthode de collecte | Conditions d'utilisation vérifiées |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **ANPP (RCP officiels algériens)** | 1 | 14 notices PDF | **631** | 2022–2026 | 2026-11-13 à 2026-11-19 | Téléchargement manuel des PDF officiels depuis `rcp.anpp.dz` et extraction par section | Accès public officiel autorisé (portail national ANPP) |
| **MIPH – Nomenclature nationale** | 2 | 1 fichier Excel (40 DCI) | **2 346** | Août 2026 | 2026-11-13 | Téléchargement direct depuis `miph.gov.dz` et extraction structurée par ligne | Donnée publique ministérielle officielle (usage académique) |
| **ANSM Thésaurus & Index** | 3 | 3 fichiers PDF | **674** | 09/2023 – 06/2024 | 2026-11-13 | Téléchargement officiel depuis `ansm.sante.fr` / `data.ansm.sante.fr` et extraction PDF | Source ouverte ANSM ; réutilisation autorisée selon les règles françaises d'open-data |
| **FDA DailyMed** | 3 | 39 notices | **2 270** | 2026 | 2026-11-13 à 2026-11-19 | Récupération ciblée des fiches publiques NLM DailyMed | Domaine public (NLM / NIH) ; vérification des mentions par notice |
| **EMA (Notices EPAR & rapport)** | 3 | 5 fichiers (4 PDF + 1 Excel) | **429** | 2026 | 2026-11-14 à 2026-11-19 | Téléchargement depuis `ema.europa.eu` et extraction PDF/Excel | Copyright EMA ; reproduction autorisée avec mention de la source |
| **Pharm'Net** | 4 | 40 fiches | **40** | 2026-11-16 | 2026-11-16 | Consultation ciblée des pages publiques d'identification (`Registration information`) | `robots.txt` vérifié (`Allow: /`, espaces privés exclus) ; **section interactions (données de démo) exclue** |
| **dzair-pharma** | 4 | 39 fiches disponibles (1 absente) | **160** | 2026-11-16 | 2026-11-16 | Collecte manuelle limitée aux fiches publiques d'enregistrement | `robots.txt` vérifié (`/api/`, `/diff` et bots automatisés bloqués et respectés) ; usage académique |
| **TOTAL CORPUS** | **1–4** | **141 sources** | **6 550** | — | **2026-11-13 / 19** | Pipeline unifié (`data/chunks.jsonl` validé et indexé dans ChromaDB) | **100 % des sources vérifiées et conformes** |

---

## 2. État du portail officiel ANPP et synthèse de couverture des 40 médicaments

### Statut du portail ANPP (`rcp.anpp.dz` — Tier 1)
Lors de la collecte effectuée en **novembre 2026**, le portail officiel de l'Agence Nationale des Produits Pharmaceutiques (`rcp.anpp.dz`) était accessible publiquement, mais tous les médicaments enregistrés dans la nomenclature nationale ne disposent pas encore d'un Résumé des Caractéristiques du Produit (RCP) publié en ligne.

### Bilan chiffré sur les 40 médicaments du catalogue
- **Présents dans la Nomenclature nationale MIPH (Tier 2) :** `40 / 40` médicaments (`100 %`).
- **Avec notice officielle algérienne ANPP RCP (Tier 1) :** `14 / 40` médicaments (`35 %`).
- **Sans notice ANPP sur le portail (`« source absente »` en Tier 1) :** `26 / 40` médicaments (`65 %`).
- **Avec notice étrangère de référence (FDA DailyMed et/ou EMA — Tier 3) :** `39 / 40` médicaments (`97,5 %` via DailyMed ; `5` médicaments couverts via EMA : *énalapril, hydrochlorothiazide, spironolactone, valsartan, amlodipine*).
- **Couverture globale par au moins une notice clinique officielle (ANPP, DailyMed ou EMA) :** `39 / 40` médicaments (`97,5 %`).
- **Médicament sans aucune notice clinique officielle (`« source absente »` globale) :** `1 / 40` (**néfopam**, non commercialisé aux États-Unis/FDA et sans RCP publié sur ANPP ou EMA ; couvert uniquement par les sources réglementaires MIPH, Pharm'Net et dzair-pharma).
- **Portails complémentaires (Tier 4) :** `40 / 40` sur Pharm'Net ; `39 / 40` disponibles sur dzair-pharma (`1` fiche marquée **`« source absente »`** : *nifédipine*, mentionnée *« Médicament non disponible ou fiche incomplète »*).

---

## 3. Tableau détaillé de couverture par médicament (40 DCI)

| # | Médicament (DCI) | Nomenclature MIPH (Tier 2) | Notice officielle ANPP (Tier 1) | FDA DailyMed (Tier 3) | EMA (Tier 3) | Pharm'Net (Tier 4) | dzair-pharma (Tier 4) | Statut final de couverture |
| :---: | :--- | :---: | :--- | :---: | :--- | :---: | :---: | :--- |
| 1 | paracétamol | Oui | Oui (DOLIPRANE 2,4 %) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 2 | ibuprofène | Oui | Oui (GELFEN 5 %) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 3 | diclofénac | Oui | Oui (BIOFENAC) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 4 | kétoprofène | Oui | Oui (KOPROFEN) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 5 | naproxène | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 6 | acide acétylsalicylique | Oui | Oui (ASPIRINE CARDIO) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 7 | méloxicam | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 8 | piroxicam | Oui | Oui (FENOXAM) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 9 | célécoxib | Oui | Oui (CEBREX 100) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 10 | tramadol | Oui | Oui (XAMADOL) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 11 | paracétamol + codéine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 12 | néfopam | Oui | **source absente** | Non | Non | Oui | Oui | **source absente** (aucune notice officielle) |
| 13 | amoxicilline | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 14 | amoxicilline + acide clavulanique | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 15 | céfixime | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 16 | céfuroxime | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 17 | ceftriaxone | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 18 | azithromycine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 19 | clarithromycine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 20 | ciprofloxacine | Oui | Oui (CIPROFLOXACINE BEKER) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 21 | lévofloxacine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 22 | doxycycline | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 23 | cotrimoxazole (sulfaméthoxazole + triméthoprime) | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 24 | métronidazole | Oui | Oui (FLAGYL) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 25 | gentamicine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 26 | clindamycine | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 27 | amlodipine | Oui | Oui (MIBRAL) | Oui | Oui (Exforge) | Oui | Oui | Couvert (ANPP + Étranger) |
| 28 | nifédipine | Oui | **source absente** | Oui | Non | Oui | **source absente** | Couvert (DailyMed ; ANPP & dzair : source absente) |
| 29 | périndopril | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 30 | ramipril | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 31 | énalapril | Oui | **source absente** | Oui | Oui (Aqumeldi) | Oui | Oui | Couvert (DailyMed + EMA ; ANPP : source absente) |
| 32 | losartan | Oui | Oui (LAZARTAN) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 33 | valsartan | Oui | **source absente** | Oui | Oui (Exforge) | Oui | Oui | Couvert (DailyMed + EMA ; ANPP : source absente) |
| 34 | bisoprolol | Oui | Oui (DETENSIEL) | Oui | Non | Oui | Oui | Couvert (ANPP + Étranger) |
| 35 | aténolol | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 36 | nébivolol | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 37 | hydrochlorothiazide | Oui | Oui (CO-IRBEZART) | Oui | Oui (Dafiro HCT) | Oui | Oui | Couvert (ANPP + Étranger) |
| 38 | indapamide | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |
| 39 | spironolactone | Oui | **source absente** | Oui | Oui (Qaialdo) | Oui | Oui | Couvert (DailyMed + EMA ; ANPP : source absente) |
| 40 | méthyldopa | Oui | **source absente** | Oui | Non | Oui | Oui | Couvert (DailyMed ; ANPP : source absente) |

---

## 4. Confirmation de conformité et de traçabilité (`Pharm'Net` & `dzair-pharma`)

Conformément aux règles d'éthique et de conformité du projet (et tel que consigné dans `docs/Provenance.csv`), nous confirmons officiellement les trois engagements suivants :

1. **Exclusion des données de démonstration d'interactions (`Pharm'Net`) :**  
   Après vérification du fichier `robots.txt` (`Allow: /`, espaces privés exclus), seules les informations publiques d'identification réglementaire (`Registration information` : DCI, forme pharmaceutique, dosage, conditionnement et prix PPA) ont été collectées pour les 40 médicaments. La rubrique *interactions médicamenteuses* de Pharm'Net a été **strictement exclue** car il s'agit de données de démonstration non validées cliniquement.
2. **Respect des restrictions d'accès automatisé (`dzair-pharma`) :**  
   Les directives du fichier `robots.txt` de *dzair-pharma* (interdisant l'accès à `/api/`, `/diff` ainsi que le moissonnage automatisé par bots IA/SEO) ont été vérifiées et respectées. La collecte a été effectuée de manière ciblée et non automatisée sur les seules fiches publiques d'enregistrement et prix PPA (39 fiches disponibles, 1 fiche marquée *« Médicament non disponible ou fiche incomplète »* pour la *nifédipine*), dans un cadre strictement académique.
3. **Traçabilité complète des enregistrements :**  
   Chaque chunk stocké dans `data/chunks.jsonl` et indexé dans la base vectorielle conserve obligatoirement les métadonnées `source_name`, `url`, `tier`, `version_date` et `collected` (`2026-11-13` à `2026-11-19`), garantissant l'auditabilité de chaque réponse produite par le système.

### Exemple d'enregistrement vérifié dans `data/chunks.jsonl`

```json
{
  "chunk_id": "paracetamol_pharmnet_registration_information_001",
  "drug": "paracétamol",
  "source_name": "pharmnet",
  "tier": 4,
  "section": "Registration information",
  "language": "fr",
  "url": "[https://pharmnet-dz.com](https://pharmnet-dz.com)",
  "version_date": "2026-11-16",
  "collected": "2026-11-16",
  "text": "DCI : PARACETAMOL | Nom commercial : PARACETAMOL PHYSIOPHARM | Forme : Comprimé | Dosage : 500 mg | Conditionnement : B/20"
}
```