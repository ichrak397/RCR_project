# Retrieval Validation

## Objective
Evaluate the relevance of the chunks retrieved by the Pharmeazor similarity search system.

## Test 1 — English query

- **Query:** What are the contraindications of celecoxib?
- **Expected drug:** celecoxib
- **Expected section:** Contre-indications

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | celecoxib | Contre-indications | 0.1913 | Yes |
| 2 | celecoxib | Pharmacologie | 0.2237 | Yes |
| 3 | celecoxib | Mises en garde | 0.2330 | Yes |
| 4 | celecoxib | Interactions | 0.2348 | Yes |
| 5 | celecoxib | Interactions | 0.2359 | Yes |

**Observation:** The five retrieved chunks concern celecoxib. The first result corresponds to the requested section. The other results are related to the same drug but different sections.

---

## Test 2 — French query

- **Query:** Quelles sont les contre-indications du celecoxib ?
- **Expected drug:** celecoxib
- **Expected section:** Contre-indications

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | célécoxib | 4.7. Effets sur l’aptitude à conduire | 0.1899 | No |
| 2 | célécoxib | 4.8 et 5.1 | 0.2284 | Partial |
| 3 | célécoxib | Étude comparative | 0.2320 | No |
| 4 | célécoxib | 4.3. Contre-indications | 0.2367 | Yes |
| 5 | célécoxib | 4.8 et 5.1 | 0.2400 | Partial |

**Observation:** The semantic search correctly identified celecoxib and retrieved the requested contraindications section within the top 5 results. However, the relevant chunk ranked fourth instead of first. The search therefore identified the relevant information but did not rank it optimally.
## Test 3 — Different drug

- **Query:** What are the warnings for ketoprofen?
- **Expected drug:** ketoprofen
- **Expected section:** Mises en garde

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | ketoprofene | Information patient | 0.2200 | Yes |
| 2 | ketoprofene | Information patient | 0.2210 | Yes |
| 3 | ketoprofene | Mises en garde | 0.2228 | Yes |
| 4 | ketoprofene | Information patient | 0.2261 | Yes |
| 5 | ketoprofene | Mises en garde | 0.2332 | Yes |

**Observation:** The semantic search correctly identified ketoprofen and retrieved chunks related to warnings and patient information. However, the requested section (Mises en garde) was not ranked first. Relevant information was retrieved within the top 5.

## Test 4 — Section-specific query

- **Query:** Find information about interactions of paracetamol.
- **Expected drug:** paracetamol
- **Expected section:** Interactions

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | paracétamol | Nomenclature | 0.2665 | No |
| 2 | paracétamol | Nomenclature | 0.2699 | No |
| 3 | index_ansm | Autre | 0.2700 | No |
| 4 | paracétamol | Nomenclature | 0.2716 | No |
| 5 | paracétamol | 1.2 Dénomination commune internationale | 0.2725 | No |

**Observation:** The search identified paracetamol-related records, but the retrieved chunks did not contain the requested interaction section. The top 5 results were mainly nomenclature records, so the retrieval failed to retrieve the target section for this query.
### T4-bis — Reformulated query

- **Query:** What are the interactions of paracetamol?
- **Expected drug:** paracetamol
- **Expected section:** Interactions

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | azithromycine | Interactions | 0.3010 | No |
| 2 | levofloxacine | Posologie | 0.3040 | No |
| 3 | perindopril | Interactions | 0.3118 | No |
| 4 | atenolol | Interactions | 0.3142 | No |
| 5 | clarithromycine | Contre-indications | 0.3148 | No |

**Observation:** Reformulating the query into a more direct question did not retrieve a clearly relevant paracetamol chunk within the Top 5. The retrieved results were associated with other drugs, indicating that query reformulation alone was insufficient in this test.

## Test 5 — General query

- **Query:** What information is available about aspirin?
- **Expected drug:** aspirin (acide_acetylsalicylique)

| Rank | Drug | Section | Distance | Relevant |
|---|---|---|---|---|
| 1 | naproxene | Mises en garde | 0.2925 | No |
| 2 | meloxicam | Mises en garde | 0.3016 | No |
| 3 | ibuprofene | Pharmacologie | 0.3033 | No |
| 4 | ibuprofene | Pharmacologie | 0.3124 | No |
| 5 | acide_acetylsalicylique | Composition | 0.3139 | Partial |

**Observation:** The general query about aspirin retrieved chunks mostly related to other drugs. The aspirin-related chunk appeared only at rank 5 and concerned the composition section. This suggests that broad queries and drug-name synonyms may require further retrieval evaluation and improvement.


## Test 6 — French query on English chunks

- **Query:** Quels sont les effets indésirables de l'amlodipine ?
- **Function:** `search_english()`
- **Filter:** `language = en`
- **Expected:** English chunks relevant to amlodipine adverse effects.
- **Observed:** The first two results were directly relevant to adverse effects. Other results included drug interactions and information about a combination medicine.
- **Conclusion:** Cross-language retrieval works in this test. Some retrieved chunks are less directly relevant.

## Test 7 — Cardiovascular risks of Celecoxib

- **Query:** Quels sont les risques cardiovasculaires du celecoxib ?
- **Function:** `search()`
- **Filter:** Aucun.
- **Expected:** Chunks concerning the cardiovascular risks of Celecoxib.
- **Observed:** Relevant chunks were retrieved, including cardiovascular risk information and the PRECISION study. However, an unrelated chunk about driving appeared in the third position.
- **Conclusion:** Retrieval works, but the ranking is not always perfectly aligned with query relevance.

## Test 8 — Adverse effects of Celecoxib

- **Query:** Quels sont les effets indésirables du celecoxib ?
- **Function:** `search()`
- **Filter:** Aucun.
- **Expected:** Chunks from section 4.8 — Effets indésirables.
- **Observed:** The relevant section 4.8 chunk appeared in the third position, while the first two results concerned driving and contraindications.
- **Conclusion:** The relevant passage was retrieved, but it was not ranked first.

## Test 9— Brand name vs DCI (CEBREX)

- **Query:** Quels sont les effets indésirables de CEBREX ?
- **Function:** `search()`
- **Filter:** Aucun.
- **Expected:** Chunks from section 4.8 — Effets indésirables du célécoxib.
- **Observed:** The main section 4.8 chunk did not appear in the Top 5. The results were mostly related to the drug but did not directly answer the question.
- **Conclusion:** Retrieval using the brand name CEBREX showed limited relevance in this test. The expected passage was not retrieved in the Top 5.

---

## Preliminary observations

- Semantic search retrieves relevant chunks for several queries.
- Cross-language retrieval (French query on English documents) works in the tested case.
- Relevant chunks are not always ranked first.
- The brand-name query (CEBREX) produced less relevant results than the query using the DCI (célécoxib).
- These tests are exploratory and do not constitute a formal evaluation using Recall@5 or MRR.



## Conclusion

The retrieval system was tested using different queries and languages. The relevance of the retrieved chunks will be evaluated based on the drug, section and query intent.