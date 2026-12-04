"""
drug_resolver.py
Generic Brand Name & FR/EN/AR alias -> Canonical DCI resolver,
plus shared query-intent and drug-matching utilities for BM25 and Semantic search.
Built dynamically from data/entities.csv and MIPH Nomenclature chunks in data/chunks.jsonl.
"""

from __future__ import annotations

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
    "prof", "pain", "dose", "code", "test", "form", "type", "risk",
    "acid", "pour", "avec", "sans", "dans", "association", "seul",
}

# Arabic names & common Arabic commercial transliterations -> canonical Latin DCI key
AR_DCI_ALIASES: dict[str, str] = {
    "باراسيتامول": "paracetamol",
    "اسيتامينوفين": "paracetamol",
    "دوليبران": "paracetamol",
    "بانادول": "paracetamol",
    "ايبوبروفين": "ibuprofene",
    "بروفين": "ibuprofene",
    "ديكلوفيناك": "diclofenac",
    "فولتارين": "diclofenac",
    "كيتوبروفين": "ketoprofene",
    "بروفينيد": "ketoprofene",
    "نابروكسين": "naproxene",
    "اسبيرين": "acide acetylsalicylique",
    "اسبرين": "acide acetylsalicylique",
    "حمض اسيتيل ساليسيليك": "acide acetylsalicylique",
    "حمض الاسيتيل ساليسيليك": "acide acetylsalicylique",
    "ميلوكسيكام": "meloxicam",
    "بيروكسيكام": "piroxicam",
    "سيليكوكسيب": "celecoxib",
    "ترامادول": "tramadol",
    "باراسيتامول كوديين": "paracetamol codeine",
    "باراسيتامول مع الكوديين": "paracetamol codeine",
    "كوديين": "paracetamol codeine",
    "كودايين": "paracetamol codeine",
    "نيفوبام": "nefopam",
    "اموكسيسيلين": "amoxicilline",
    "اموكسيسيلين حمض الكلافولانيك": "amoxicilline acide clavulanique",
    "اموكسيسيلين حمض كلافولانيك": "amoxicilline acide clavulanique",
    "اوغمنتين": "amoxicilline acide clavulanique",
    "اوجمنتين": "amoxicilline acide clavulanique",
    "سيفيكسيم": "cefixime",
    "سيفوروكسيم": "cefuroxime",
    "سيفترياكسون": "ceftriaxone",
    "ازيثروميسين": "azithromycine",
    "كلاريثروميسين": "clarithromycine",
    "سيبروفلوكساسين": "ciprofloxacine",
    "ليفوفلوكساسين": "levofloxacine",
    "دوكسيسيكلين": "doxycycline",
    "كوتريموكسازول": "cotrimoxazole",
    "باكتريم": "cotrimoxazole",
    "سلفاميثوكسازول": "cotrimoxazole",
    "تريميثوبريم": "cotrimoxazole",
    "ميترونيدازول": "metronidazole",
    "فلاجيل": "metronidazole",
    "جنتاميسين": "gentamicine",
    "جينتاميسين": "gentamicine",
    "كلينداميسين": "clindamycine",
    "املوديبين": "amlodipine",
    "نيفيديبين": "nifedipine",
    "بيريندوبريل": "perindopril",
    "راميبريل": "ramipril",
    "انالابريل": "enalapril",
    "لوسارتان": "losartan",
    "لوزارتان": "losartan",
    "فالسارتان": "valsartan",
    "فالسرتان": "valsartan",
    "بيسوبرولول": "bisoprolol",
    "اتينولول": "atenolol",
    "نيبيفولول": "nebivolol",
    "هيدروكلوروثيازيد": "hydrochlorothiazide",
    "انداباميد": "indapamide",
    "سبيرونولاكتون": "spironolactone",
    "ميثيل دوبا": "methyldopa",
    "ميثيلدوبا": "methyldopa",
    "الدوميت": "methyldopa",
}

# Multilingual (FR / EN / AR) section intent triggers -> chunk section substrings
SECTION_INTENTS: dict[str, tuple[set[str], tuple[str, ...]]] = {
    "indications": (
        {
            "indication", "indications", "indique", "indiquee", "indiques",
            "pathologie", "pathologies", "traite", "traiter", "traitement",
            "indicated", "uses", "treat", "treatment", "conditions",
            "دواعي", "يستعمل", "يستخدم", "يعالج", "علاج", "امراض",
        },
        ("indications", "4.1"),
    ),
    "posologie": (
        {
            "posologie", "posologique", "dose", "doses", "dosage", "quantite",
            "maximale", "maximum", "quotidienne", "journaliere", "administration",
            "recommended", "daily", "directions", "regimen",
            "جرعه", "الجرعه", "جرعات", "الجرعات", "مقدار", "القصوى",
        },
        ("posologie", "4.2", "dosage", "administration"),
    ),
    "effets_indesirables": (
        {
            "indesirables", "indesirable", "effets", "secondaires", "secondaire",
            "adverse", "reactions", "reaction", "side", "toxicity",
            "جانبيه", "الجانبيه", "اعراض", "الاعراض", "اثار", "الاثار", "مضاعفات",
        },
        ("effets", "indesirables", "4.8", "adverse"),
    ),
    "contre_indications": (
        {
            "contre", "contre-indique", "contre-indications", "contre-indication",
            "contraindication", "contraindications", "contraindicated",
            "موانع", "الموانع", "ممنوع", "يمنع",
        },
        ("contre", "4.3", "contraindication"),
    ),
    "interactions": (
        {
            "interaction", "interactions", "associer", "association", "concomitante",
            "concomitant", "interact", "combining", "combination",
            "تفاعلات", "التفاعلات", "تداخلات", "التداخلات", "تعارض", "الجمع", "مع",
        },
        ("interaction", "4.5"),
    ),
    "grossesse": (
        {
            "grossesse", "enceinte", "pregnancy", "pregnant", "allaitement",
            "lactation", "breastfeeding",
            "حمل", "الحمل", "حامل", "الحامل", "رضاعه", "الرضاعه",
        },
        ("grossesse", "4.6", "pregnancy", "interactions"),
    ),
}

ADMIN_KEYWORDS = {
    "nomenclature", "miph", "enregistrement", "dci", "commercial",
    "pharmaceutique", "statut", "retrait", "retraits", "renouveles",
    "equivalents", "equivalent", "generiques", "generique",
    "registration", "registered", "brand", "withdrawal",
    "تسجيل", "الاسم التجاري", "بدائل", "مثائل", "سحب", "قائمه",
}

_alias_to_dci: dict[str, str] | None = None
_alias_to_dcis: dict[str, set[str]] | None = None
_ar_alias_to_dci: dict[str, str] | None = None
_canonical_dcis: set[str] | None = None
_dci_to_drug_id: dict[str, str] | None = None
_dci_to_meta: dict[str, dict[str, str]] | None = None
_atc_to_dci: dict[str, str] | None = None
_alias_match_type: dict[str, str] | None = None


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(text))
        if not unicodedata.combining(c)
    )


def norm_latin(text: str) -> str:
    s = strip_accents(str(text).lower())
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_drug_key(text: str) -> str:
    """Normalize a drug identifier/DCI into canonical accent-free space-separated form."""
    s = re.sub(r"\(.*?\)", " ", str(text))
    return norm_latin(s)


def norm_arabic(text: str) -> str:
    s = str(text)
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    s = s.replace("ة", "ه").replace("ى", "ي")
    # Use Arabic letter range (0621-064A) so Arabic punctuation (؟ ، ؛) is stripped
    s = re.sub(r"[^\u0621-\u064Aa-zA-Z0-9\s]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _clean_brand_entry(raw: str) -> list[str]:
    """Extract clean brand aliases from entities.csv cells such as 'ESIDREX (non disp. seul)'."""
    s = re.sub(r"\(.*?\)", " ", raw)
    s = re.sub(r"(?i)en\s+association\s*:", " ", s)
    out = []
    for part in re.split(r"[,;/|]", s):
        cleaned = norm_latin(part)
        if len(cleaned) >= 4 and cleaned not in STOP_BRANDS:
            out.append(cleaned)
    return out


def _load_mappings() -> tuple[dict[str, str], set[str], dict[str, str]]:
    global _alias_to_dci, _alias_to_dcis, _canonical_dcis, _ar_alias_to_dci
    global _dci_to_drug_id, _dci_to_meta, _atc_to_dci, _alias_match_type
    if _alias_to_dci is not None and _canonical_dcis is not None and _ar_alias_to_dci is not None:
        return _alias_to_dci, _canonical_dcis, _ar_alias_to_dci

    alias_map: dict[str, str] = {}
    alias_dcis: dict[str, set[str]] = {}
    alias_types: dict[str, str] = {}
    dcis: set[str] = set()
    dci_to_id: dict[str, str] = {}
    dci_meta: dict[str, dict[str, str]] = {}
    atc_map: dict[str, str] = {}

    def _reg(alias: str, dci: str, mtype: str, allow_override: bool = False) -> None:
        if not alias:
            return
        alias_dcis.setdefault(alias, set()).add(dci)
        if allow_override or alias not in alias_map:
            alias_map[alias] = dci
            alias_types.setdefault(alias, mtype)

    # 1. Load data/entities.csv (40 official DCIs)
    if ENTITIES_PATH.exists():
        with ENTITIES_PATH.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                raw_dci_fr = row.get("dci_fr", "")
                canonical = norm_drug_key(raw_dci_fr)
                if not canonical:
                    continue
                dcis.add(canonical)
                did = (row.get("drug_id") or "").strip()
                if did:
                    dci_to_id[canonical] = did
                dci_meta[canonical] = {
                    "drug_id": did,
                    "dci_fr": raw_dci_fr.strip(),
                    "dci_en": (row.get("dci_en") or "").strip(),
                    "atc_code": (row.get("atc_code") or "").strip().upper(),
                }
                atc = dci_meta[canonical]["atc_code"]
                if atc:
                    atc_map[atc] = canonical
                _reg(canonical, canonical, "dci_fr", allow_override=True)

                # Parenthetical synonyms in dci_fr (e.g. sulfamethoxazole + trimethoprime)
                for paren in re.findall(r"\((.*?)\)", raw_dci_fr):
                    p_norm = norm_latin(paren)
                    if len(p_norm) >= 5:
                        _reg(p_norm, canonical, "dci_fr")
                    for comp in re.split(r"[+/|,;]", paren):
                        c_norm = norm_latin(comp)
                        if len(c_norm) >= 6 and c_norm not in dcis:
                            _reg(c_norm, canonical, "dci_fr")

                # Specific secondary component that uniquely identifies a combo
                if canonical == "amoxicilline acide clavulanique":
                    for syn in ("acide clavulanique", "clavulanate", "clavulanic acid"):
                        _reg(syn, canonical, "dci_en")

                # English DCI aliases (e.g. "acetaminophen / paracetamol")
                for en in re.split(r"[/|,;]", row.get("dci_en", "")):
                    en_n = norm_latin(en)
                    if len(en_n) >= 4 and en_n not in STOP_BRANDS:
                        _reg(en_n, canonical, "dci_en")

                # Brand names (e.g. "DOLIPRANE|PANADOL|PARALGAN")
                for brand in re.split(r"[|]", row.get("brand_names", "")):
                    for b_n in _clean_brand_entry(brand):
                        _reg(b_n, canonical, "brand")

    # 2. Enrich from MIPH Nomenclature chunks in data/chunks.jsonl
    if CHUNKS_PATH.exists():
        sorted_dcis = sorted(dcis, key=len, reverse=True)
        with CHUNKS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                if str(c.get("section", "")).strip().lower() != "nomenclature aout 2026":
                    continue
                text = c.get("text", "")
                m_brand = re.search(r"NOM DE MARQUE\s*:\s*(.+)", text, flags=re.I)
                if not m_brand:
                    continue
                brand_raw = norm_latin(m_brand.group(1))
                if len(brand_raw) < 4 or brand_raw in STOP_BRANDS:
                    continue

                raw_dci = norm_latin(c.get("drug", ""))
                has_slash = "/" in str(c.get("drug", ""))
                canonical = None
                matched_all: set[str] = set()
                masked_dci = f" {raw_dci} "
                for d in sorted_dcis:
                    if raw_dci == d or raw_dci.startswith(d + " "):
                        if canonical is None:
                            canonical = d
                        matched_all.add(d)
                        masked_dci = masked_dci.replace(f" {d} ", " ")
                    elif not has_slash and f" {d} " in masked_dci:
                        if canonical is None:
                            canonical = d
                        matched_all.add(d)
                        masked_dci = masked_dci.replace(f" {d} ", " ")
                    elif has_slash and f" {d} " in masked_dci:
                        matched_all.add(d)
                        masked_dci = masked_dci.replace(f" {d} ", " ")
                        if canonical is None and " " in d:
                            canonical = d

                if "amoxicilline acide clavulanique" in matched_all:
                    matched_all.discard("amoxicilline")
                if "paracetamol codeine" in matched_all:
                    matched_all.discard("paracetamol")

                if canonical:
                    alias_map.setdefault(brand_raw, canonical)
                    alias_types.setdefault(brand_raw, "brand")
                    if brand_raw not in dcis and alias_types.get(brand_raw) not in ("dci_fr", "dci_en"):
                        alias_dcis.setdefault(brand_raw, set()).update(matched_all)
                    first_tok = brand_raw.split()[0]
                    if len(first_tok) >= 5 and first_tok not in STOP_BRANDS and not first_tok.isdigit():
                        alias_map.setdefault(first_tok, canonical)
                        alias_types.setdefault(first_tok, "brand")
                        if first_tok not in dcis and alias_types.get(first_tok) not in ("dci_fr", "dci_en"):
                            alias_dcis.setdefault(first_tok, set()).update(matched_all)

    # 3. Arabic alias map (normalized Arabic -> canonical Latin DCI)
    ar_map: dict[str, str] = {}
    for ar_term, dci in AR_DCI_ALIASES.items():
        ar_n = norm_arabic(ar_term)
        if ar_n:
            ar_map[ar_n] = dci
            if not ar_n.startswith("ال"):
                ar_map["ال" + ar_n] = dci
                ar_map["لل" + ar_n] = dci
                for pref in ("ب", "ل", "و", "ك", "ف"):
                    ar_map[pref + ar_n] = dci
                    ar_map[pref + "ال" + ar_n] = dci

    _alias_to_dci = alias_map
    _alias_to_dcis = alias_dcis
    _alias_match_type = alias_types
    _canonical_dcis = dcis
    _dci_to_drug_id = dci_to_id
    _dci_to_meta = dci_meta
    _atc_to_dci = atc_map
    _ar_alias_to_dci = ar_map
    return _alias_to_dci, _canonical_dcis, _ar_alias_to_dci


def get_official_dcis() -> set[str]:
    _, dcis, _ = _load_mappings()
    return set(dcis)


def resolve_query(query: str) -> tuple[str, set[str]]:
    """
    Detect any brand name or FR/EN/AR DCI in the query.
    Longest aliases are matched first with span masking so compound drugs
    (e.g. amoxicilline + acide clavulanique) do not trigger mono-component aliases.
    """
    q_norm = norm_latin(query)
    if "thesaurus" in q_norm or "ansm" in q_norm:
        return query, set()

    alias_map, _, ar_map = _load_mappings()
    detected: set[str] = set()

    # Latin span-masked longest-first matching
    masked = f" {q_norm} "
    for alias in sorted(alias_map.keys(), key=len, reverse=True):
        needle = f" {alias} "
        if needle in masked:
            detected.add(alias_map[alias])
            masked = masked.replace(needle, " " + ("_" * len(alias)) + " ")

    # Arabic span-masked longest-first matching
    q_ar = norm_arabic(query)
    if re.search(r"[\u0600-\u06FF]", q_ar):
        masked_ar = f" {q_ar} "
        for ar_alias in sorted(ar_map.keys(), key=len, reverse=True):
            needle = f" {ar_alias} "
            if needle in masked_ar:
                detected.add(ar_map[ar_alias])
                masked_ar = masked_ar.replace(needle, " " + ("_" * len(ar_alias)) + " ")

    to_add = [dci for dci in sorted(detected) if dci not in q_norm]
    if to_add:
        expanded = f"{query} ({' '.join(to_add)})"
    else:
        expanded = query

    return expanded, detected


def detect_drugs(query: str) -> set[str]:
    """Detect canonical DCIs (from the 40 official DCIs) in a query."""
    _, detected = resolve_query(query)
    return detected


def detect_section_targets(query: str) -> tuple[list[str], bool]:
    """Return (target section substrings, is_clinical) supporting FR, EN, and AR."""
    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    lat_tokens = set(q_lat.split())
    ar_tokens = set(q_ar.split())
    all_tokens = lat_tokens | ar_tokens

    # Also match Arabic tokens stripped of leading "ال" or "و"
    for tok in list(ar_tokens):
        if tok.startswith("ال") and len(tok) > 3:
            all_tokens.add(tok[2:])
        if tok.startswith("و") and len(tok) > 3:
            all_tokens.add(tok[1:])
        if tok.startswith("لل") and len(tok) > 3:
            all_tokens.add(tok[2:])

    is_admin = bool(all_tokens & ADMIN_KEYWORDS) or any(
        kw in q_ar for kw in ("الاسم التجاري", "قائمه الادويه", "نومونكلاتور")
    )

    targets: list[str] = []
    for _, (triggers, sec_keys) in SECTION_INTENTS.items():
        if all_tokens & triggers:
            targets.extend(sec_keys)

    # Preserve order while deduplicating
    seen: set[str] = set()
    unique_targets = [t for t in targets if not (t in seen or seen.add(t))]
    return unique_targets, (bool(unique_targets) and not is_admin)


def detect_source_filter(query: str) -> str | None:
    q = norm_latin(query)
    if "dailymed" in q:
        return "dailymed"
    if "ema" in q:
        return "ema"
    if "nomenclature" in q or "miph" in q:
        return "nomenclature"
    if "anpp" in q:
        return "anpp"
    if "ansm" in q or "thesaurus" in q:
        return "ansm"
    return None


def is_nomenclature_chunk(chunk_or_meta: dict) -> bool:
    sec = norm_latin(str(chunk_or_meta.get("section", "")))
    src = norm_latin(str(chunk_or_meta.get("source_name", "")))
    return (
        "nomenclature" in src
        or "nomenclature" in sec
        or sec in {"retraits", "non renouveles"}
    )


def chunk_matches_drugs(chunk_or_meta: dict, detected_drugs: set[str]) -> bool:
    """
    Check whether a chunk belongs to any of the detected canonical DCIs,
    preventing single-drug queries (e.g. paracetamol) from matching combos (paracetamol_codeine).
    """
    if not detected_drugs:
        return False

    c_drug_norm = norm_drug_key(chunk_or_meta.get("drug", ""))
    if not c_drug_norm:
        return False

    if c_drug_norm in detected_drugs:
        return True

    # For MIPH records, drug field contains salts/forms ("amoxicilline trihydrate exprime en amoxicilline")
    if is_nomenclature_chunk(chunk_or_meta):
        padded = f" {c_drug_norm} "
        for d in detected_drugs:
            if d == "amoxicilline" and "clavulanique" in c_drug_norm:
                continue
            if d == "paracetamol" and "codeine" in c_drug_norm:
                continue
            if f" {d} " in padded:
                return True

    return False


def _levenshtein(a: str, b: str) -> int:
    """Compute Levenshtein edit distance between two normalized strings."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def resolve_name(query: str) -> dict:
    """
    Resolve a standalone medicine query (DCI FR/EN, brand, ATC code, Arabic, or typo)
    into canonical entities.csv fields (`canonical_id`, `dci_fr`, `dci_en`),
    with confidence score and explicit ambiguity flagging.
    """
    _load_mappings()
    raw = str(query or "").strip()
    q_upper = raw.upper()
    q_lat = norm_latin(raw)
    q_ar = norm_arabic(raw)

    def _meta(dci: str) -> dict[str, str]:
        return (_dci_to_meta or {}).get(dci, {})

    def _cand(dci: str, alias: str, dist: int, mtype: str, conf: float) -> dict:
        m = _meta(dci)
        return {
            "dci": dci,
            "canonical_id": m.get("drug_id") or (_dci_to_drug_id or {}).get(dci),
            "drug_id": m.get("drug_id") or (_dci_to_drug_id or {}).get(dci),
            "dci_fr": m.get("dci_fr", dci),
            "dci_en": m.get("dci_en", ""),
            "alias": alias,
            "distance": dist,
            "confidence": round(float(conf), 3),
            "match_type": mtype,
        }

    def _exact_resp(dci: str, alias: str, mtype: str, norm_q: str) -> dict:
        m = _meta(dci)
        cid = m.get("drug_id") or (_dci_to_drug_id or {}).get(dci)
        return {
            "input": raw,
            "normalized": norm_q,
            "status": "exact",
            "canonical_id": cid,
            "drug_id": cid,
            "canonical_dci": dci,
            "dci_fr": m.get("dci_fr", dci),
            "dci_en": m.get("dci_en", ""),
            "matched_alias": alias,
            "match_type": mtype,
            "confidence": 1.0,
            "candidates": [_cand(dci, alias, 0, mtype, 1.0)],
            "warning": None,
        }

    # 1. Exact ATC code (e.g. N02BE01, C08CA01)
    if q_upper in (_atc_to_dci or {}):
        return _exact_resp(_atc_to_dci[q_upper], q_upper, "atc", q_upper)

    # 2. Exact Arabic DCI / brand
    if q_ar and q_ar in (_ar_alias_to_dci or {}):
        return _exact_resp(_ar_alias_to_dci[q_ar], q_ar, "arabic", q_ar)

    # 3. Exact Latin DCI / brand (check multi-DCI collision for ambiguity)
    if q_lat and q_lat in (_alias_to_dcis or {}):
        dcis_set = sorted(_alias_to_dcis[q_lat])
        mtype = (_alias_match_type or {}).get(q_lat, "brand")
        if len(dcis_set) > 1:
            conf = round(1.0 / len(dcis_set), 3)
            cands = [_cand(d, q_lat, 0, mtype, conf) for d in dcis_set]
            return {
                "input": raw,
                "normalized": q_lat,
                "status": "ambiguous",
                "canonical_id": None,
                "drug_id": None,
                "canonical_dci": None,
                "dci_fr": None,
                "dci_en": None,
                "matched_alias": q_lat,
                "match_type": "ambiguous",
                "confidence": conf,
                "candidates": cands,
                "warning": (
                    f"Nom ambigu '{raw}' : correspond à plusieurs DCI ({', '.join(dcis_set)})."
                ),
            }
        return _exact_resp(dcis_set[0], q_lat, mtype, q_lat)

    # 4. Short prefix/stem ambiguity check (e.g. 'cef', 'amox', 'sartan')
    if 3 <= len(q_lat) <= 6 and " " not in q_lat:
        pref_dcis = sorted({
            d for d in (_canonical_dcis or set())
            if d.startswith(q_lat) or q_lat in d.split()
        })
        if len(pref_dcis) > 1:
            conf = round(1.0 / len(pref_dcis), 3)
            return {
                "input": raw,
                "normalized": q_lat,
                "status": "ambiguous",
                "canonical_id": None,
                "drug_id": None,
                "canonical_dci": None,
                "dci_fr": None,
                "dci_en": None,
                "matched_alias": None,
                "match_type": "ambiguous",
                "confidence": conf,
                "candidates": [_cand(d, d, 0, "prefix", conf) for d in pref_dcis],
                "warning": (
                    f"Terme trop court/ambigu '{raw}' : plusieurs DCI possibles ({', '.join(pref_dcis)})."
                ),
            }

    # 5. Fuzzy typo matching (Levenshtein) against DCIs and brands
    if len(q_lat) >= 4:
        max_d = 1 if len(q_lat) <= 6 else 2
        best_by_dci: dict[str, tuple[int, str, str]] = {}
        for alias, dcis_set in (_alias_to_dcis or {}).items():
            if len(alias) < 4 or abs(len(alias) - len(q_lat)) > max_d:
                continue
            if q_lat[0] != alias[0] and len(q_lat) <= 6:
                continue
            d = _levenshtein(q_lat, alias)
            if d <= max_d:
                mtype = (_alias_match_type or {}).get(alias, "brand")
                for dci in dcis_set:
                    prev = best_by_dci.get(dci)
                    if prev is None or d < prev[0]:
                        best_by_dci[dci] = (d, alias, mtype)

        if best_by_dci:
            min_d = min(v[0] for v in best_by_dci.values())
            near_cutoff = min_d + (1 if (min_d == 1 and len(q_lat) <= 8) else 0)
            close_dcis = sorted(
                [(dci, v[0], v[1], v[2]) for dci, v in best_by_dci.items() if v[0] <= near_cutoff],
                key=lambda x: (x[1], x[0]),
            )
            if len(close_dcis) > 1:
                cands = [
                    _cand(
                        dci,
                        al,
                        dist,
                        "fuzzy",
                        max(0.0, 1.0 - dist / max(len(q_lat), len(al), 1)),
                    )
                    for dci, dist, al, _ in close_dcis
                ]
                return {
                    "input": raw,
                    "normalized": q_lat,
                    "status": "ambiguous",
                    "canonical_id": None,
                    "drug_id": None,
                    "canonical_dci": None,
                    "dci_fr": None,
                    "dci_en": None,
                    "matched_alias": None,
                    "match_type": "ambiguous",
                    "confidence": cands[0]["confidence"],
                    "candidates": cands,
                    "warning": (
                        f"Saisie ambiguë '{raw}' (faute de frappe proche de : "
                        f"{', '.join(x[0] for x in close_dcis)})."
                    ),
                }
            dci, dist, al, _ = close_dcis[0]
            conf = round(max(0.0, 1.0 - dist / max(len(q_lat), len(al), 1)), 3)
            m = _meta(dci)
            cid = m.get("drug_id") or (_dci_to_drug_id or {}).get(dci)
            return {
                "input": raw,
                "normalized": q_lat,
                "status": "fuzzy",
                "canonical_id": cid,
                "drug_id": cid,
                "canonical_dci": dci,
                "dci_fr": m.get("dci_fr", dci),
                "dci_en": m.get("dci_en", ""),
                "matched_alias": al,
                "match_type": "fuzzy",
                "confidence": conf,
                "candidates": [_cand(dci, al, dist, "fuzzy", conf)],
                "warning": None,
            }

    return {
        "input": raw,
        "normalized": q_lat or q_ar,
        "status": "not_found",
        "canonical_id": None,
        "drug_id": None,
        "canonical_dci": None,
        "dci_fr": None,
        "dci_en": None,
        "matched_alias": None,
        "match_type": None,
        "confidence": 0.0,
        "candidates": [],
        "warning": f"Médicament non reconnu dans le catalogue Pharmeazor : '{raw}'.",
    }


def resolve_entity_name(raw_input: str) -> dict:
    """Backward-compatible alias for resolve_name()."""
    return resolve_name(raw_input)


if __name__ == "__main__":
    aliases, dcis, ar_aliases = _load_mappings()
    print(f"Loaded {len(dcis)} canonical DCIs, {len(aliases)} Latin aliases, {len(ar_aliases)} AR aliases.\n")
    tests = [
        "Quelle est la dose maximale de Doliprane par jour ?",
        "Posologie du cotrimoxazole chez l'adulte ?",
        "Effets indésirables de amoxicilline + acide clavulanique ?",
        "Quel est le dosage de Esidrex ?",
        "ما هي الآثار الجانبية لدواء إيبوبروفين؟",
        "ما هي موانع استعمال الأموكسيسيلين؟",
    ]
    for q in tests:
        exp, found = resolve_query(q)
        print(f"Q: {q}\n  -> DCIs: {found} | Targets: {detect_section_targets(q)}\n  -> Expanded: {exp}\n")
