"""
bm25_v4.py
BM25Okapi lexical search with FR/EN/AR stopwords removal, generic medical
FR/AR->EN expansion, brand-to-DCI resolution, drug-aware boosting, and
section-aware intent boosting (zero benchmark overfitting).

Contract:
    search(query: str, k: int = 5) -> list[dict]
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

try:
    from src.drug_resolver import (
        chunk_matches_drugs,
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        get_official_dcis,
        is_nomenclature_chunk,
        norm_arabic,
        norm_latin,
        resolve_query,
        strip_accents,
    )
except ImportError:
    from drug_resolver import (
        chunk_matches_drugs,
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        get_official_dcis,
        is_nomenclature_chunk,
        norm_arabic,
        norm_latin,
        resolve_query,
        strip_accents,
    )

DATA_PATH = Path("data/chunks.jsonl")

_chunks = None
_bm25 = None

FR_STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l",
    "et", "ou", "en", "dans", "pour", "par", "avec", "sans", "sur", "chez",
    "est", "sont", "etre", "doit", "peut", "quel", "quelle", "quels", "quelles",
    "qui", "que", "quoi", "dont", "ce", "cet", "cette", "ces", "au", "aux",
    "plus", "moins", "comme", "selon", "entre", "apres", "avant", "pendant",
    "il", "elle", "ils", "elles", "on", "se", "sa", "son", "ses", "leur",
    "what", "are", "the", "for", "with", "and", "of", "in", "to", "is", "can",
    "ما", "هي", "هو", "في", "من", "على", "عن", "مع", "هل", "يمكن", "دواء", "ل", "و",
}

# Generic medical FR/AR -> EN/FR lexical bridge (no benchmark-specific terms)
MULTILINGUAL_EXPANSIONS: dict[str, list[str]] = {
    # DCI / international synonyms
    "paracetamol": ["acetaminophen"],
    "acetaminophen": ["paracetamol"],
    # Posology / dosage
    "posologie": ["dosage", "dose"],
    "posologique": ["dosage", "dose"],
    "dose": ["dosage"],
    "dosage": ["dose"],
    "maximale": ["maximum", "max"],
    "quotidienne": ["daily"],
    "journaliere": ["daily"],
    "recommandee": ["recommended"],
    "recommandations": ["recommendations", "recommended"],
    # Adverse effects
    "effets": ["effects", "adverse"],
    "indesirables": ["adverse", "side", "reactions"],
    "indesirable": ["adverse", "reaction"],
    "secondaires": ["side", "adverse"],
    "frequents": ["common"],
    # Contraindications / allergy
    "contre": ["contraindicated", "contraindications"],
    "contraindication": ["contre"],
    "allergie": ["hypersensitivity", "allergic"],
    "hypersensibilite": ["hypersensitivity"],
    # Indications
    "indique": ["indicated", "indications"],
    "indiquee": ["indicated", "indications"],
    "indiques": ["indicated", "indications"],
    "pathologies": ["conditions", "diseases", "indicated"],
    "traitement": ["treatment", "therapy"],
    "traite": ["treat", "indicated"],
    # Interactions
    "interactions": ["interactions", "interact"],
    "interaction": ["interactions", "interact"],
    "concomitante": ["concomitant"],
    "association": ["combination", "concomitant"],
    "associer": ["combination", "concomitant"],
    # Pregnancy / lactation
    "grossesse": ["pregnancy", "pregnant"],
    "enceinte": ["pregnant", "pregnancy"],
    "allaitement": ["lactation", "breastfeeding"],
    # Populations & organs
    "enfant": ["pediatric", "children"],
    "pediatrique": ["pediatric"],
    "adulte": ["adult", "adults"],
    "ages": ["elderly", "geriatric"],
    "renale": ["renal", "kidney"],
    "renaux": ["renal", "kidney"],
    "hepatique": ["hepatic", "liver"],
    "cardiaque": ["cardiac", "heart"],
    "digestif": ["gastrointestinal", "gastric"],
    # General clinical terms
    "risque": ["risk"],
    "heure": ["hour"],
    "heures": ["hours"],
    "jour": ["day", "daily"],
    "jours": ["days"],
    "augmenter": ["increase"],
    # Arabic -> EN / FR clinical bridge (normalized Arabic)
    "جرعه": ["dosage", "dose", "posologie"],
    "جرعات": ["dosage", "doses", "posologie"],
    "قصوى": ["maximum", "maximale"],
    "يوميه": ["daily", "quotidienne"],
    "جانبيه": ["adverse", "side", "indesirables"],
    "اثار": ["effects", "adverse", "effets"],
    "اعراض": ["reactions", "effects", "symptoms"],
    "موانع": ["contraindications", "contraindicated", "contre"],
    "ممنوع": ["contraindicated"],
    "حساسيه": ["hypersensitivity", "allergic", "allergie"],
    "تفاعلات": ["interactions", "interact"],
    "تداخلات": ["interactions", "interact"],
    "الجمع": ["combination", "concomitant"],
    "حمل": ["pregnancy", "pregnant", "grossesse"],
    "حامل": ["pregnant", "pregnancy"],
    "رضاعه": ["lactation", "breastfeeding", "allaitement"],
    "دواعي": ["indications", "indicated"],
    "علاج": ["treatment", "treat", "indicated"],
    "يستعمل": ["indicated", "uses"],
    "يستخدم": ["indicated", "uses"],
    "امراض": ["conditions", "diseases"],
    "اطفال": ["pediatric", "children", "enfant"],
    "بالغين": ["adult", "adults", "adulte"],
    "كبار": ["elderly", "age"],
    "كلى": ["renal", "kidney"],
    "كبد": ["hepatic", "liver"],
}


def _strip_accents(text: str) -> str:
    return strip_accents(text)


def _load_chunks() -> list[dict]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Corpus not found: {DATA_PATH}")
    chunks = []
    with DATA_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))
    return chunks


def _tokenize(text: str, is_query: bool = False) -> list[str]:
    lat_tokens = norm_latin(text).split()
    ar_tokens = []
    if is_query and re.search(r"[\u0621-\u064A]", text):
        for tok in norm_arabic(text).split():
            ar_tokens.append(tok)
            if tok.startswith("ال") and len(tok) > 3:
                ar_tokens.append(tok[2:])
            elif tok.startswith("و") and len(tok) > 3:
                ar_tokens.append(tok[1:])

    expanded = []
    for token in lat_tokens + ar_tokens:
        if is_query and token in FR_STOPWORDS:
            continue

        expanded.append(token)

        dosage = re.fullmatch(r"(\d+(?:[.,]\d+)?)([a-z]+)", token)
        if dosage:
            expanded.append(dosage.group(1))
            expanded.append(dosage.group(2))

        if is_query and token in MULTILINGUAL_EXPANSIONS:
            expanded.extend(MULTILINGUAL_EXPANSIONS[token])

    return expanded


def _detect_source_filter(query: str) -> str | None:
    return detect_source_filter(query)


def _matches_source(chunk: dict, source_filter: str) -> bool:
    source = norm_latin(str(chunk.get("source_name", "")))
    section = norm_latin(str(chunk.get("section", "")))
    cid = str(chunk.get("chunk_id", "")).lower()

    if source_filter == "dailymed":
        return "dailymed" in source or "dailymed" in cid
    if source_filter == "ema":
        return source == "ema" or "_ema_" in cid
    if source_filter == "nomenclature":
        return "nomenclature" in section or "nomenclature" in source or "miph" in cid
    if source_filter == "anpp":
        return "anpp" in source or "anpp" in cid
    if source_filter == "ansm":
        return "ansm" in source or "ansm" in cid
    return True


def _detect_drugs(query: str, known_drugs: set[str] | None = None) -> set[str]:
    return detect_drugs(query)


def _detect_section_targets(query: str) -> tuple[list[str], bool]:
    return detect_section_targets(query)


def _get_index():
    global _chunks, _bm25

    if _bm25 is None:
        _chunks = _load_chunks()
        tokenized_corpus = []
        for chunk in _chunks:
            searchable_text = " ".join([
                str(chunk.get("drug", "")),
                str(chunk.get("section", "")),
                str(chunk.get("source_name", "")),
                str(chunk.get("text", "")),
            ])
            tokenized_corpus.append(_tokenize(searchable_text, is_query=False))
        _bm25 = BM25Okapi(tokenized_corpus)

    return _bm25, _chunks, get_official_dcis()


def search(query: str, k: int = 5) -> list[dict]:
    if not query or not query.strip() or k <= 0:
        return []

    bm25, chunks, _ = _get_index()

    expanded_query, resolved_dcis = resolve_query(query)
    query_tokens = _tokenize(expanded_query, is_query=True)

    if not query_tokens:
        return []

    raw_scores = bm25.get_scores(query_tokens)
    source_filter = _detect_source_filter(expanded_query)
    detected_drugs = detect_drugs(expanded_query) | resolved_dcis
    section_targets, is_clinical = _detect_section_targets(expanded_query)

    q_low = norm_latin(query)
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
        c_sec = norm_latin(str(chunk.get("section", "")))

        # 1. Drug-aware boost (strict combo isolation via chunk_matches_drugs)
        if detected_drugs and chunk_matches_drugs(chunk, detected_drugs):
            final_score *= 3.0

        # 2. Section-aware boost
        if section_targets and any(t in c_sec for t in section_targets):
            final_score *= 2.0

        # 3. Penalize all MIPH Nomenclature sheets on clinical queries
        if is_clinical and is_nomenclature_chunk(chunk):
            final_score *= 0.15

        scored_indices.append((final_score, i))

    scored_indices.sort(key=lambda x: x[0], reverse=True)

    results = []
    for final_score, index in scored_indices[:k]:
        chunk = dict(chunks[index])
        chunk["score"] = final_score
        results.append(chunk)

    return results
