"""
drug_resolver.py
Generic Brand Name & EN/FR alias -> Canonical DCI resolver.
Built automatically from data/entities.csv and MIPH Nomenclature chunks in data/chunks.jsonl.
"""

import csv
import json
import re
import unicodedata
from pathlib import Path

ENTITIES_PATH = Path("data/entities.csv")
CHUNKS_PATH = Path("data/chunks.jsonl")

# Words to ignore as standalone brand aliases (prevent false positives)
STOP_BRANDS = {
    "plus", "forte", "fort", "junior", "enfant", "adulte", "sirop",
    "comprime", "gelule", "creme", "pommade", "solution", "poudre",
    "oral", "injectable", "retard", "chrono", "rapid", "extra",
    "mylan", "biogaran", "sandoz", "saidal", "sanofi", "pfizer",
}

_alias_to_dci: dict[str, str] | None = None
_canonical_dcis: set[str] | None = None


def _norm(text: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFKD", str(text).lower())
        if not unicodedata.combining(c)
    )
    s = re.sub(r"[^a-z0-9\s\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _load_mappings() -> tuple[dict[str, str], set[str]]:
    global _alias_to_dci, _canonical_dcis
    if _alias_to_dci is not None and _canonical_dcis is not None:
        return _alias_to_dci, _canonical_dcis

    alias_map: dict[str, str] = {}
    dcis: set[str] = set()

    # 1. Load data/entities.csv (highest priority: clean DCI FR, DCI EN, brand_names)
    if ENTITIES_PATH.exists():
        with ENTITIES_PATH.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                dci_fr = _norm(row.get("dci_fr", ""))
                if not dci_fr:
                    continue
                dcis.add(dci_fr)
                alias_map[dci_fr] = dci_fr

                # English DCI aliases (e.g. "acetaminophen / paracetamol")
                for en in re.split(r"[/|,;]", row.get("dci_en", "")):
                    en_n = _norm(en)
                    if len(en_n) >= 4:
                        alias_map[en_n] = dci_fr

                # Brand names (e.g. "DOLIPRANE|PANADOL|PARALGAN")
                for brand in re.split(r"[|,;]", row.get("brand_names", "")):
                    b_n = _norm(brand)
                    if len(b_n) >= 4 and b_n not in STOP_BRANDS:
                        alias_map[b_n] = dci_fr

    # 2. Enrich from MIPH Nomenclature chunks in data/chunks.jsonl
    # Maps Algerian brand names (e.g. ARTIZ -> cetirizine) to canonical DCI
    if CHUNKS_PATH.exists():
        # Sort DCIs longest-first for accurate prefix/substring matching
        sorted_dcis = sorted(dcis, key=len, reverse=True)
        with CHUNKS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                if "nomenclature" not in str(c.get("section", "")).lower():
                    continue
                text = c.get("text", "")
                m_brand = re.search(r"NOM DE MARQUE\s*:\s*(.+)", text, flags=re.I)
                if not m_brand:
                    continue
                brand_raw = _norm(m_brand.group(1))
                if len(brand_raw) < 4 or brand_raw in STOP_BRANDS:
                    continue

                raw_dci = _norm(c.get("drug", ""))
                canonical = None
                for d in sorted_dcis:
                    if raw_dci == d or raw_dci.startswith(d + " ") or d in raw_dci:
                        canonical = d
                        break

                if canonical:
                    alias_map.setdefault(brand_raw, canonical)
                    # Also index first word of brand if distinctive (e.g. "artiz 10mg" -> "artiz")
                    first_tok = brand_raw.split()[0]
                    if len(first_tok) >= 5 and first_tok not in STOP_BRANDS and not first_tok.isdigit():
                        alias_map.setdefault(first_tok, canonical)

    _alias_to_dci = alias_map
    _canonical_dcis = dcis
    return _alias_to_dci, _canonical_dcis


def resolve_query(query: str) -> tuple[str, set[str]]:
    """
    Detect any brand name or FR/EN DCI in the query.
    Returns:
        expanded_query: original query + resolved canonical DCI(s) appended if missing
        detected_dcis: set of canonical DCIs (normalized, accent-free)
    """
    q_norm = _norm(query)
    if "thesaurus" in q_norm or "ansm" in q_norm:
        return query, set()

    alias_map, _ = _load_mappings()
    detected: set[str] = set()

    # Check multi-word and single-word aliases using word boundaries
    q_padded = f" {q_norm} "
    for alias, dci in alias_map.items():
        if f" {alias} " in q_padded:
            detected.add(dci)

    # Append resolved DCI(s) to query if not already present (helps both BM25 and Semantic)
    to_add = [dci for dci in sorted(detected) if dci not in q_norm]
    if to_add:
        expanded = f"{query} ({' '.join(to_add)})"
    else:
        expanded = query

    return expanded, detected


if __name__ == "__main__":
    aliases, dcis = _load_mappings()
    print(f"Loaded {len(dcis)} canonical DCIs and {len(aliases)} total aliases/brands.\n")

    tests = [
        "Quelle est la dose maximale de Doliprane par jour ?",
        "Quels sont les effets indésirables du Paralgan ?",
        "Contre-indications du Voltarene pendant la grossesse ?",
        "Peut-on prendre Profenid avec un anticoagulant ?",
        "Posologie de Artiz chez l'adulte ?",
    ]
    for q in tests:
        exp, found = resolve_query(q)
        print(f"Q: {q}\n  -> DCIs: {found}\n  -> Expanded: {exp}\n")