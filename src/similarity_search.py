"""
similarity_search.py
Semantic search over Pharmeazor chunks using exact cosine similarity on normalized
data/embeddings.npy (zero HNSW recall loss) with ChromaDB fallback,
metadata pre-filtering by DCI/source, and clinical-intent reranking.

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

try:
    from src.drug_resolver import (
        chunk_matches_drugs,
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        get_official_dcis,
        is_nomenclature_chunk,
        norm_latin,
        resolve_query,
    )
except ImportError:
    from drug_resolver import (
        chunk_matches_drugs,
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        get_official_dcis,
        is_nomenclature_chunk,
        norm_latin,
        resolve_query,
    )

MODEL_NAME = "intfloat/multilingual-e5-small"
DB_PATH = "data/chroma_db"
COLLECTION_NAME = "pharmeazor_chunks"
DATA_PATH = Path("data/chunks.jsonl")
EMBEDDINGS_PATH = Path("data/embeddings.npy")
EMBEDDINGS_IDS_PATH = Path("data/embeddings_ids.json")

_model = None
_collection = None
_exact_index = None  # tuple(embeddings_matrix, chunks_list, id_to_idx)


def _strip_accents(text: str) -> str:
    return norm_latin(text)


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        try:
            _model = SentenceTransformer(MODEL_NAME, local_files_only=True)
        except Exception:
            _model = SentenceTransformer(MODEL_NAME)
    return _model


def _get_collection():
    global _collection
    if _collection is None:
        import chromadb

        client = chromadb.PersistentClient(path=DB_PATH)
        try:
            _collection = client.get_collection(name=COLLECTION_NAME)
        except Exception as e:
            raise RuntimeError(
                f"Collection '{COLLECTION_NAME}' not found in '{DB_PATH}'."
            ) from e
    return _collection


def _get_exact_index():
    """Load normalized embeddings.npy + chunks.jsonl for exact cosine matrix product."""
    global _exact_index
    if _exact_index is False:
        return None
    if _exact_index is not None:
        return _exact_index

    if not (EMBEDDINGS_PATH.exists() and EMBEDDINGS_IDS_PATH.exists() and DATA_PATH.exists()):
        _exact_index = False
        return None

    embs = np.load(EMBEDDINGS_PATH)
    with EMBEDDINGS_IDS_PATH.open("r", encoding="utf-8") as f:
        emb_ids = json.load(f)
    with DATA_PATH.open("r", encoding="utf-8") as f:
        chunks_by_id = {}
        for line in f:
            if line.strip():
                ch = json.loads(line)
                cid = ch.get("chunk_id")
                if cid:
                    chunks_by_id[cid] = ch

    if len(emb_ids) != embs.shape[0]:
        _exact_index = False
        return None

    aligned_indices = [i for i, cid in enumerate(emb_ids) if cid in chunks_by_id]
    if not aligned_indices:
        _exact_index = False
        return None
    if len(aligned_indices) != len(emb_ids):
        embs = embs[aligned_indices]
        emb_ids = [emb_ids[i] for i in aligned_indices]
    chunks = [chunks_by_id[cid] for cid in emb_ids]

    # Ensure float32 and unit L2 normalization
    embs = np.asarray(embs, dtype=np.float32)
    norms = np.linalg.norm(embs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    embs = embs / norms

    _exact_index = (embs, chunks)
    return _exact_index


def _get_known_drugs() -> set[str]:
    return get_official_dcis()


def _infer_where_filter(query: str) -> dict | None:
    src = detect_source_filter(query)
    if src == "dailymed":
        return {"source_name": "DailyMed"}
    if src == "ema":
        return {"source_name": "EMA"}
    if src == "nomenclature":
        return {"source_name": "MIPH nomenclature"}
    if src == "anpp":
        return {"source_name": "ANPP"}
    if src == "ansm":
        return {"source_name": "ANSM"}
    return None


def _matches_source_filter(chunk: dict, src_filter: str | None) -> bool:
    if not src_filter:
        return True
    src = norm_latin(str(chunk.get("source_name", "")))
    sec = norm_latin(str(chunk.get("section", "")))
    cid = str(chunk.get("chunk_id", "")).lower()

    if src_filter == "dailymed":
        return "dailymed" in src or "dailymed" in cid
    if src_filter == "ema":
        return src == "ema" or "_ema_" in cid
    if src_filter == "nomenclature":
        return "nomenclature" in src or "nomenclature" in sec or "miph" in cid
    if src_filter == "anpp":
        return "anpp" in src or "anpp" in cid
    if src_filter == "ansm":
        return "ansm" in src or "ansm" in cid
    return True


def _detect_drugs(query: str) -> set[str]:
    return detect_drugs(query)


def _detect_section_targets(query: str) -> tuple[list[str], bool]:
    return detect_section_targets(query)


def _score_and_rerank(
    candidates: list[tuple[dict, float]],
    detected_drugs: set[str],
    section_targets: list[str],
    is_clinical: bool,
    pre_filtered_by_drug: bool,
) -> list[dict]:
    found_chunks = []
    has_clinical_candidate = any(not is_nomenclature_chunk(c) for c, _ in candidates)

    for c_meta, base_score in candidates:
        score = float(base_score)
        c_sec = norm_latin(str(c_meta.get("section", "")))
        is_nom = is_nomenclature_chunk(c_meta)

        # 1. Drug-aware boost (kept moderate if already pre-filtered to avoid drowning section intent)
        if detected_drugs and chunk_matches_drugs(c_meta, detected_drugs):
            score += 0.04 if pre_filtered_by_drug else 0.12

        # 2. Section-aware boost
        if section_targets and any(t in c_sec for t in section_targets):
            score += 0.08

        # 3. Penalize MIPH Nomenclature strongly on clinical queries (prevents +0.12 / -0.12 tie)
        if is_clinical and is_nom:
            score -= 0.25 if has_clinical_candidate else 0.15

        chunk = dict(c_meta)
        chunk["score"] = score
        chunk["semantic_raw_score"] = float(base_score)
        found_chunks.append(chunk)

    found_chunks.sort(key=lambda c: c["score"], reverse=True)
    return found_chunks


def _search_exact(
    query_embedding: np.ndarray,
    k: int,
    src_filter: str | None,
    detected_drugs: set[str],
    section_targets: list[str],
    is_clinical: bool,
) -> list[dict]:
    embs, chunks = _get_exact_index()
    sims = embs @ query_embedding  # exact cosine similarity in [-1, 1]

    # Build candidate index pool with deterministic pre-filtering when unambiguous
    all_indices = [
        i for i, c in enumerate(chunks)
        if _matches_source_filter(c, src_filter)
    ]
    if not all_indices:
        return []

    candidate_indices = all_indices
    pre_filtered_by_drug = False

    if detected_drugs and src_filter != "nomenclature":
        drug_indices = [i for i in all_indices if chunk_matches_drugs(chunks[i], detected_drugs)]
        if is_clinical:
            clinical_drug_indices = [i for i in drug_indices if not is_nomenclature_chunk(chunks[i])]
            if len(clinical_drug_indices) >= k:
                candidate_indices = clinical_drug_indices
                pre_filtered_by_drug = True
            elif len(drug_indices) >= k:
                candidate_indices = drug_indices
                pre_filtered_by_drug = True
        elif len(drug_indices) >= k:
            candidate_indices = drug_indices
            pre_filtered_by_drug = True

    if is_clinical and not pre_filtered_by_drug and src_filter != "nomenclature":
        non_nom = [i for i in candidate_indices if not is_nomenclature_chunk(chunks[i])]
        if len(non_nom) >= k:
            candidate_indices = non_nom

    pool_scores = sims[candidate_indices]
    fetch_k = min(max(k * 8, 60), len(candidate_indices))
    top_local = np.argpartition(-pool_scores, fetch_k - 1)[:fetch_k]
    candidates = [(chunks[candidate_indices[j]], float(pool_scores[j])) for j in top_local]

    reranked = _score_and_rerank(
        candidates, detected_drugs, section_targets, is_clinical, pre_filtered_by_drug
    )
    return reranked[:k]


def _search_chroma_fallback(
    query: str,
    query_embedding: np.ndarray,
    k: int,
    where: dict | None,
    detected_drugs: set[str],
    section_targets: list[str],
    is_clinical: bool,
) -> list[dict]:
    collection = _get_collection()
    total = collection.count()
    if total == 0:
        return []

    if where is None:
        where = _infer_where_filter(query)

    fetch_k = min(max(k * 12, 120), total)
    results = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=fetch_k,
        include=["documents", "metadatas", "distances"],
        where=where,
    )
    if not results["ids"] or not results["ids"][0]:
        return []

    space = (collection.metadata or {}).get("hnsw:space", "l2")
    candidates = []
    for chunk_id, text, meta, dist in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        base_score = (1.0 - dist) if space in ("cosine", "ip") else (1.0 - dist / 2.0)
        chunk = {"chunk_id": chunk_id, "text": text}
        chunk.update(meta or {})
        candidates.append((chunk, float(base_score)))

    reranked = _score_and_rerank(
        candidates, detected_drugs, section_targets, is_clinical, pre_filtered_by_drug=False
    )
    return reranked[:k]


def search(query: str, k: int = 5, where: dict | None = None) -> list[dict]:
    """Return the top-k chunks with metadata and reranked cosine similarity score."""
    if not query or not query.strip() or k <= 0:
        return []

    expanded_query, resolved_dcis = resolve_query(query)
    detected_drugs = detect_drugs(expanded_query) | resolved_dcis
    section_targets, is_clinical = detect_section_targets(expanded_query)
    src_filter = detect_source_filter(expanded_query)

    # Clear drug boost for ANSM/Thesaurus meta-queries
    q_lat = norm_latin(query)
    if "thesaurus" in q_lat or "ansm" in q_lat:
        detected_drugs = set()

    q_emb = _get_model().encode(
        [f"query: {expanded_query.strip()}"],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )[0].astype(np.float32)

    if where is None and _get_exact_index() is not None:
        return _search_exact(
            q_emb, k, src_filter, detected_drugs, section_targets, is_clinical
        )

    return _search_chroma_fallback(
        query, q_emb, k, where, detected_drugs, section_targets, is_clinical
    )


if __name__ == "__main__":
    test_queries = [
        "Quelle est la posologie maximale du Doliprane ?",
        "Quels sont les effets indésirables du Voltarene ?",
        "Quels sont les effets indésirables rénaux de la gentamicine ?",
    ]
    for q in test_queries:
        print("\n" + "=" * 70)
        print("QUERY:", q)
        for i, r in enumerate(search(q, k=5), 1):
            print(f"{i}. {r['chunk_id']} | score={r['score']:.4f} | {r.get('drug')} | {r.get('section')} | {r.get('source_name')}")
