"""
similarity_search.py
Semantic search over the Pharmeazor ChromaDB vector database
with brand-to-DCI resolution and metadata-aware reranking (drug, section, clinical intent).

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

import json
import re
import unicodedata
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

try:
    from src.drug_resolver import resolve_query
except ImportError:
    from drug_resolver import resolve_query

# Configuration
MODEL_NAME = "intfloat/multilingual-e5-small"
DB_PATH = "data/chroma_db"
COLLECTION_NAME = "pharmeazor_chunks"
DATA_PATH = Path("data/chunks.jsonl")

# Lazy-loaded globals
_model = None
_collection = None
_known_drugs = None

SECTION_INTENTS = {
    "posologie": (
        {"posologie", "posologique", "dose", "doses", "dosage", "quantite", "maximale"},
        ("posologie", "4.2", "dosage"),
    ),
    "effets_indesirables": (
        {"indesirables", "effets", "secondaires", "adverse"},
        ("effets", "indesirables", "4.8", "adverse"),
    ),
    "contre_indications": (
        {"contre", "contre-indique", "contre-indications", "contre-indication"},
        ("contre", "4.3", "contraindication"),
    ),
    "interactions": (
        {"interaction", "interactions", "concomitante", "association", "inhibiteurs"},
        ("interaction", "4.5"),
    ),
    "grossesse": (
        {"grossesse", "enceinte", "pregnancy", "allaitement"},
        ("grossesse", "4.6", "pregnancy"),
    ),
}

ADMIN_KEYWORDS = {
    "nomenclature", "miph", "enregistrement", "dci", "commercial",
    "forme", "pharmaceutique", "statut", "retrait", "sachet", "poudre",
}


def _strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(c)
    )


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=DB_PATH)
        try:
            _collection = client.get_collection(name=COLLECTION_NAME)
        except Exception as e:
            raise RuntimeError(
                f"Collection '{COLLECTION_NAME}' not found "
                f"in '{DB_PATH}'. Check the database path and ingestion."
            ) from e
    return _collection


def _get_known_drugs() -> set[str]:
    global _known_drugs
    if _known_drugs is None:
        known = set()
        if DATA_PATH.exists():
            with DATA_PATH.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    c = json.loads(line)
                    drug_norm = _strip_accents(str(c.get("drug", "")).lower()).strip()
                    sec_norm = _strip_accents(str(c.get("section", "")).lower())
                    if (
                        drug_norm
                        and len(drug_norm) >= 4
                        and not sec_norm.startswith("nomenclature")
                        and "ansm" not in drug_norm
                    ):
                        known.add(drug_norm)
        _known_drugs = known
    return _known_drugs


def _infer_where_filter(query: str) -> dict | None:
    q_low = _strip_accents(query.lower())
    if "dailymed" in q_low:
        return {"source_name": "DailyMed"}
    if "nomenclature" in q_low:
        return {"section": "Nomenclature Aout 2026"}
    if "anpp" in q_low:
        return {"source_name": "ANPP"}
    return None


def _detect_drugs(query: str) -> set[str]:
    q_norm = _strip_accents(query.lower())
    if "thesaurus" in q_norm or "ansm" in q_norm:
        return set()

    q_tokens = set(re.findall(r"[^\W_]+", q_norm, flags=re.UNICODE))
    matched = set()
    for drug in _get_known_drugs():
        if " " in drug:
            if drug in q_norm:
                matched.add(drug)
        elif drug in q_tokens:
            matched.add(drug)
    return matched


def _detect_section_targets(query: str) -> tuple[list[str], bool]:
    q_norm = _strip_accents(query.lower())
    q_tokens = set(re.findall(r"[^\W_]+", q_norm, flags=re.UNICODE))

    is_admin = bool(q_tokens & ADMIN_KEYWORDS)
    targets = []
    for _, (triggers, sec_keys) in SECTION_INTENTS.items():
        if q_tokens & triggers:
            targets.extend(sec_keys)

    return targets, (bool(targets) and not is_admin)


def search(query: str, k: int = 5, where: dict | None = None) -> list[dict]:
    """Return the top-k chunks with metadata and reranked similarity score."""

    if not query or not query.strip() or k <= 0:
        return []

    collection = _get_collection()
    total = collection.count()
    if total == 0:
        return []

    if where is None:
        where = _infer_where_filter(query)

    fetch_k = min(max(k * 6, 40), total)

    # Resolve brand names / EN aliases to canonical DCI
    expanded_query, resolved_dcis = resolve_query(query)

    query_embedding = _get_model().encode(
        [f"query: {expanded_query.strip()}"],
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=fetch_k,
        include=["documents", "metadatas", "distances"],
        where=where,
    )

    if not results["ids"] or not results["ids"][0]:
        return []

    space = (collection.metadata or {}).get("hnsw:space", "l2")
    detected_drugs = _detect_drugs(expanded_query) | resolved_dcis
    section_targets, is_clinical = _detect_section_targets(expanded_query)

    found_chunks = []
    for chunk_id, text, meta, dist in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        if space in ("cosine", "ip"):
            base_score = 1.0 - dist
        else:
            base_score = 1.0 - dist / 2.0

        meta = meta or {}
        score = float(base_score)

        c_drug = _strip_accents(str(meta.get("drug", "")).lower()).strip()
        c_sec = _strip_accents(str(meta.get("section", "")).lower())
        c_src = _strip_accents(str(meta.get("source_name", "")).lower())

        # 1. Drug-aware boost
        if detected_drugs and (
            c_drug in detected_drugs or any(d in c_drug for d in detected_drugs)
        ):
            score += 0.12

        # 2. Section-aware boost
        if section_targets and any(t in c_sec for t in section_targets):
            score += 0.06

        # 3. Penalize Nomenclature on clinical queries
        if is_clinical and ("nomenclature" in c_sec or "nomenclature" in c_src):
            score -= 0.12

        chunk = {
            "chunk_id": chunk_id,
            "text": text,
        }
        chunk.update(meta)
        chunk["score"] = score
        found_chunks.append(chunk)

    found_chunks.sort(key=lambda c: c["score"], reverse=True)
    return found_chunks[:k]


if __name__ == "__main__":
    test_queries = [
        "Quelle est la posologie maximale du Doliprane ?",
        "Quels sont les effets indésirables du Voltarene ?",
        "Quels sont les effets indésirables les plus fréquents de la ciprofloxacine ?",
    ]

    for q in test_queries:
        print("\n" + "=" * 70)
        print("QUERY:", q)
        for i, r in enumerate(search(q, k=5), 1):
            print(f"\n--- Result {i} ---")
            print("ID      :", r["chunk_id"])
            print("Score   :", round(r["score"], 4))
            print("Drug    :", r.get("drug"))
            print("Section :", r.get("section"))
            print("Source  :", r.get("source_name"), "| tier:", r.get("tier"))