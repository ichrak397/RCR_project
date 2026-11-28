"""
bm25_v4.py
BM25Okapi lexical search with FR stopwords removal, FR->EN expansion,
brand-to-DCI resolution, drug-aware boosting, and section-aware intent boosting.

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

import json
import re
import unicodedata
from pathlib import Path

from rank_bm25 import BM25Okapi

try:
    from src.drug_resolver import resolve_query
except ImportError:
    from drug_resolver import resolve_query

DATA_PATH = Path("data/chunks.jsonl")

_chunks = None
_bm25 = None
_known_drugs = None

FR_STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l",
    "et", "ou", "en", "dans", "pour", "par", "avec", "sans", "sur", "chez",
    "est", "sont", "etre", "doit", "peut", "quel", "quelle", "quels", "quelles",
    "qui", "que", "quoi", "dont", "ce", "cet", "cette", "ces", "au", "aux",
    "plus", "moins", "comme", "selon", "entre", "apres", "avant", "pendant",
    "il", "elle", "ils", "elles", "on", "se", "sa", "son", "ses", "leur",
}

FR_EN_EXPANSIONS = {
    "paracetamol": ["acetaminophen"],
    "grossesse": ["pregnancy", "pregnant"],
    "heures": ["hours"],
    "heure": ["hour"],
    "maximale": ["maximum", "max"],
    "risque": ["risk"],
    "concomitante": ["concomitant"],
    "augmenter": ["increase"],
    "effets": ["effects", "adverse"],
    "indesirables": ["adverse", "side"],
    "posologie": ["dosage", "dose"],
    "posologique": ["dosage", "dose"],
    "allaitement": ["lactation", "breastfeeding"],
    "contre": ["contraindicated", "contraindications"],
    "indications": ["contraindications"],
    "allergie": ["hypersensitivity", "allergic"],
    "enfant": ["pediatric", "children"],
    "pediatrique": ["pediatric"],
    "adulte": ["adult", "adults"],
    "interactions": ["interactions", "interact"],
    "association": ["combination", "concomitant"],
    "delai": ["hours", "within"],
    "inhibiteurs": ["inhibitors"],
    "neprilysine": ["neprilysin"],
    "alcool": ["alcohol"],
    "antidiabetiques": ["antidiabetic"],
    "osseuses": ["bone"],
    "articulaires": ["joint"],
    "peau": ["skin"],
    "initiale": ["starting", "initial"],
    "plage": ["range"],
    "frequents": ["common"],
    "courants": ["common"],
}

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
        ("grossesse", "4.6", "pregnancy", "interactions"),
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


def _load_chunks():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Corpus not found: {DATA_PATH}")

    chunks = []
    with DATA_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks


def _tokenize(text: str, is_query: bool = False) -> list[str]:
    clean = _strip_accents(text.lower())
    tokens = re.findall(r"[^\W_]+", clean, flags=re.UNICODE)

    expanded = []
    for token in tokens:
        if is_query and token in FR_STOPWORDS:
            continue

        expanded.append(token)

        dosage = re.fullmatch(r"(\d+(?:[.,]\d+)?)([a-z]+)", token)
        if dosage:
            expanded.append(dosage.group(1))
            expanded.append(dosage.group(2))

        if is_query and token in FR_EN_EXPANSIONS:
            expanded.extend(FR_EN_EXPANSIONS[token])

    return expanded


def _detect_source_filter(query: str) -> str | None:
    q = _strip_accents(query.lower())
    if "dailymed" in q:
        return "dailymed"
    if "nomenclature" in q:
        return "nomenclature"
    if "anpp" in q:
        return "anpp"
    return None


def _matches_source(chunk: dict, source_filter: str) -> bool:
    source = _strip_accents(str(chunk.get("source_name", "")).lower())
    section = _strip_accents(str(chunk.get("section", "")).lower())
    cid = str(chunk.get("chunk_id", "")).lower()

    if source_filter == "dailymed":
        return "dailymed" in source or "dailymed" in cid
    if source_filter == "nomenclature":
        return "nomenclature" in section or "nomenclature" in source or "nomenclature" in cid
    if source_filter == "anpp":
        return "anpp" in source or "anpp" in cid
    return True


def _detect_drugs(query: str, known_drugs: set[str]) -> set[str]:
    q_norm = _strip_accents(query.lower())
    q_tokens = set(re.findall(r"[^\W_]+", q_norm, flags=re.UNICODE))
    matched = set()
    for drug in known_drugs:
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


def _get_index():
    global _chunks, _bm25, _known_drugs

    if _bm25 is None:
        _chunks = _load_chunks()
        tokenized_corpus = []
        known = set()

        for chunk in _chunks:
            drug_norm = _strip_accents(str(chunk.get("drug", "")).lower()).strip()
            sec_norm = _strip_accents(str(chunk.get("section", "")).lower())
            if (
                drug_norm
                and len(drug_norm) >= 4
                and not sec_norm.startswith("nomenclature")
                and "ansm" not in drug_norm
            ):
                known.add(drug_norm)

            searchable_text = " ".join([
                str(chunk.get("drug", "")),
                str(chunk.get("section", "")),
                str(chunk.get("source_name", "")),
                str(chunk.get("text", "")),
            ])
            tokenized_corpus.append(_tokenize(searchable_text, is_query=False))

        _known_drugs = known
        _bm25 = BM25Okapi(tokenized_corpus)

    return _bm25, _chunks, _known_drugs


def search(query: str, k: int = 5) -> list[dict]:
    if not query or not query.strip() or k <= 0:
        return []

    bm25, chunks, known_drugs = _get_index()

    # Resolve brand names / EN aliases to canonical DCI
    expanded_query, resolved_dcis = resolve_query(query)
    query_tokens = _tokenize(expanded_query, is_query=True)

    if not query_tokens:
        return []

    raw_scores = bm25.get_scores(query_tokens)
    source_filter = _detect_source_filter(expanded_query)
    detected_drugs = _detect_drugs(expanded_query, known_drugs) | resolved_dcis
    section_targets, is_clinical = _detect_section_targets(expanded_query)

    q_low = _strip_accents(query.lower())
    if "thesaurus" in q_low or "ansm" in q_low:
        detected_drugs = set()

    scored_indices = []
    for i, score in enumerate(raw_scores):
        if score <= 0:
            continue
        chunk = chunks[i]
        if source_filter and not _matches_source(chunk, source_filter):
            continue

        final_score = float(score)
        c_sec = _strip_accents(str(chunk.get("section", "")).lower())
        c_src = _strip_accents(str(chunk.get("source_name", "")).lower())

        # 1. Drug-aware boost
        if detected_drugs:
            c_drug = _strip_accents(str(chunk.get("drug", "")).lower()).strip()
            if c_drug in detected_drugs or any(d in c_drug for d in detected_drugs):
                final_score *= 3.0

        # 2. Section-aware boost
        if section_targets and any(t in c_sec for t in section_targets):
            final_score *= 2.0

        # 3. Penalize Nomenclature on clinical queries
        if is_clinical and ("nomenclature" in c_sec or "nomenclature" in c_src):
            final_score *= 0.2

        scored_indices.append((final_score, i))

    scored_indices.sort(key=lambda x: x[0], reverse=True)

    results = []
    for final_score, index in scored_indices[:k]:
        chunk = dict(chunks[index])
        chunk["score"] = final_score
        results.append(chunk)

    return results