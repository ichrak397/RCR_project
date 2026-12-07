# Résultats d'évaluation — Pharmeazor

## 1. Benchmark initial (`tests/benchmark_questions.csv` — 13 questions)

| Moteur | Recall@5 | MRR | Hits / 13 | Misses |
| :--- | :--- | :--- | :--- | :--- |
| BM25 (avant — v3) | 0.5385 | 0.3808 | 7 | 6 |
| Semantic (avant) | 0.3846 | 0.2462 | 5 | 8 |
| BM25 (`bm25_v4`) | 0.9231 | 0.5603 | 12 | 1 |
| Semantic (`similarity_search`) | 0.6154 | 0.3449 | 8 | 5 |
| **Hybrid RRF (`hybrid_search_v2`)** | **1.0000** | **0.6346** | **13** | **0** |

## 2. Benchmark étendu (`tests/benchmark_questions_v2.csv` — 25 questions)
Inclut 12 nouvelles questions cliniques naturelles (sans mention de source, dont cross-lingual FR -> EN).

| Moteur | Recall@5 | MRR | Hits / 25 | Misses |
| :--- | :--- | :--- | :--- | :--- |
| BM25 (baseline sans drug/section boost) | 0.5600 | 0.3313 | 14 | 11 |
| Hybrid RRF (baseline) | 0.5600 | 0.3967 | 14 | 11 |
| Semantic (`similarity_search` + reranking) | 0.6800 | 0.4900 | 17 | 8 |
| BM25 (`bm25_v4` + drug/section boost) | 0.8800 | 0.6667 | 22 | 3 |
| **Hybrid RRF (`hybrid_search_v2`)** | **0.9200** | **0.6647** | **23** | **2** |

## Optimisations clés
- **Enrichissement des embeddings** (`drug`, `section`, `source_name`) et **over-fetch + metadata reranking** dans `similarity_search.py`.
- **Anti-Drug Drift :** détection automatique du médicament (DCI) dans la requête et boost ciblé pour éviter la confusion entre molécules.
- **Section-Aware Intent Boosting & pénalité Nomenclature :** priorisation des sections cliniques (`Posologie`, `Contre-indications`, `Effets indésirables`, `Interactions`, `Grossesse`) face au bruit administratif de la Nomenclature.
- **Fusion Hybride RRF :** combine la précision lexicale de BM25 et le rappel sémantique cross-lingual pour atteindre **100 % Recall@5** sur le benchmark initial et **92 % Recall@5 (23/25)** sur le benchmark étendu.
