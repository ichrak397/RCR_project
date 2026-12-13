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
from difflib import SequenceMatcher
from pathlib import Path

ENTITIES_PATH = Path("data/entities.csv")
CHUNKS_PATH = Path("data/chunks.jsonl")

# Words to ignore as standalone brand aliases (prevent false positives)
STOP_BRANDS = {
    "plus", "forte", "fort", "junior", "enfant", "adulte", "sirop",
    "comprime", "gelule", "creme", "pommade", "solution", "poudre",
    "oral", "orale", "injectable", "retard", "chrono", "rapid", "extra",
    "mylan", "biogaran", "sandoz", "saidal", "sanofi", "pfizer",
    "prof", "pain", "dose", "code", "test", "form", "forme", "type", "risk",
    "acid", "acide", "every", "pour", "avec", "sans", "dans", "association", "seul",
    # Clinical term fragments (e.g. "angio-œdème") that must never resolve to a brand
    # by short-prefix matching (would otherwise hit the ambiguous brand "angiosar").
    "angio", "œdeme", "oedeme",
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

    # 4. Short prefix/stem ambiguity check (e.g. 'cef', 'amox', 'sartan', 'doli')
    if 3 <= len(q_lat) <= 6 and " " not in q_lat and q_lat not in STOP_BRANDS:
        pref_dcis = sorted({
            d for d in (_canonical_dcis or set())
            if d.startswith(q_lat) or q_lat in d.split()
        })
        if len(pref_dcis) <= 1 and len(q_lat) >= 4:
            pref_dcis = sorted({
                d
                for al, ds in (_alias_to_dcis or {}).items()
                if al.startswith(q_lat)
                for d in ds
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


# ---------------------------------------------------------------------------
# Therapeutic class resolution (fuzzy FR / EN / AR) + Greeting & Symptom intent
# ---------------------------------------------------------------------------
THERAPEUTIC_CLASS_CATALOG: list[dict[str, object]] = [
    {
        "class_key": "ains",
        "label": "Anti-inflammatoires non stéroïdiens (AINS)",
        "cls_ids": ["CLS_anti_inflammatoires_non_steroidiens"],
        "entity_classes": ["Antalgiques et anti-inflammatoires"],
        "in_catalogue": True,
        "short_exact": ("ains", "nsaid", "nsaids"),
        "aliases": (
            "anti inflammatoire", "anti inflammatoires", "anti inflammatoire non steroidien",
            "anti inflammatoires non steroidiens", "antinflamatoire", "anti falamatoire",
            "antifalamatoire", "antiinflammatoire", "non steroidien",
            "مضاد التهاب", "مضادات الالتهاب", "مضاد للالتهاب",
        ),
    },
    {
        "class_key": "antalgique",
        "label": "Antalgiques / Analgésiques",
        "cls_ids": [
            "CLS_analgesiques_morphiniques_de_palier_ii",
            "CLS_analgesiques_morphiniques_agonistes",
            "CLS_morphiniques",
        ],
        "entity_classes": ["Antalgiques et anti-inflammatoires"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": (
            "antalgique", "antalgiques", "analgesique", "analgesiques",
            "antidouleur", "antidouleurs", "anti douleur", "anti douleurs",
            "morphinique", "morphiniques", "opioide", "opioides", "palier ii", "palier 2",
            "مسكن", "مسكنات", "مسكن الالم",
        ),
    },
    {
        "class_key": "antibiotique",
        "label": "Antibiotiques",
        "cls_ids": [
            "CLS_penicillines",
            "CLS_penicillines_a",
            "CLS_fluoroquinolones",
            "CLS_macrolides_sauf_spiramycine",
            "CLS_aminosides",
            "CLS_cyclines",
            "CLS_lincosanides",
        ],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": ("atb",),
        "aliases": (
            "antibiotique", "antibiotiques", "antibiotic", "antibiotics",
            "antibacterien", "antibacteriens", "مضاد حيوي", "مضادات حيوية",
        ),
    },
    {
        "class_key": "penicilline",
        "label": "Pénicillines (Bêta-lactamines)",
        "cls_ids": ["CLS_penicillines", "CLS_penicillines_a"],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("penicilline", "penicillines", "penicillin", "aminopenicilline", "بنسلين"),
    },
    {
        "class_key": "fluoroquinolone",
        "label": "Fluoroquinolones",
        "cls_ids": ["CLS_fluoroquinolones"],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("fluoroquinolone", "fluoroquinolones", "quinolone", "quinolones"),
    },
    {
        "class_key": "macrolide",
        "label": "Macrolides",
        "cls_ids": ["CLS_macrolides_sauf_spiramycine"],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("macrolide", "macrolides", "ماكروليد"),
    },
    {
        "class_key": "aminoside",
        "label": "Aminosides",
        "cls_ids": ["CLS_aminosides"],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("aminoside", "aminosides", "aminoglycoside", "aminoglycosides"),
    },
    {
        "class_key": "cycline",
        "label": "Cyclines (Tétracyclines)",
        "cls_ids": ["CLS_cyclines"],
        "entity_classes": ["Antibiotiques"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("cycline", "cyclines", "tetracycline", "tetracyclines"),
    },
    {
        "class_key": "antihypertenseur",
        "label": "Antihypertenseurs",
        "cls_ids": [
            "CLS_antihypertenseurs_sauf_alpha_bloquants",
            "CLS_antihypertenseurs_centraux",
            "CLS_medicaments_abaissant_la_pression_arterielle",
        ],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": ("hta",),
        "aliases": (
            "antihypertenseur", "antihypertenseurs", "anti hypertenseur",
            "antihypertensive", "خافضات الضغط", "ادوية الضغط",
        ),
    },
    {
        "class_key": "iec",
        "label": "Inhibiteurs de l'enzyme de conversion (IEC)",
        "cls_ids": ["CLS_inhibiteurs_de_l_enzyme_de_conversion"],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": ("iec",),
        "aliases": (
            "inhibiteur de l enzyme de conversion", "inhibiteur enzyme conversion",
            "inhibiteurs de l enzyme de conversion", "ace inhibitor", "ace inhibitors",
        ),
    },
    {
        "class_key": "ara2",
        "label": "Antagonistes des récepteurs de l'angiotensine II (ARA II / Sartans)",
        "cls_ids": ["CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii"],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": ("ara2", "ara 2", "ara ii", "arb", "arbs"),
        "aliases": ("sartan", "sartans", "antagoniste angiotensine", "angiotensine ii"),
    },
    {
        "class_key": "betabloquant",
        "label": "Bêtabloquants",
        "cls_ids": [
            "CLS_beta_bloquants_sauf_esmolol_et_sotalol_y_compris_collyres",
            "CLS_beta_bloquants_dans_l_insuffisance_cardiaque",
        ],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("betabloquant", "betabloquants", "beta bloquant", "beta bloquants", "beta blocker", "beta blockers"),
    },
    {
        "class_key": "inhibiteur_calcique",
        "label": "Inhibiteurs calciques",
        "cls_ids": ["CLS_antagonistes_des_canaux_calciques", "CLS_dihydropyridines"],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": (
            "inhibiteur calcique", "inhibiteurs calciques", "antagoniste calcique",
            "antagonistes calciques", "dihydropyridine", "dihydropyridines", "calcium channel blocker",
        ),
    },
    {
        "class_key": "diuretique",
        "label": "Diurétiques",
        "cls_ids": [
            "CLS_diuretiques",
            "CLS_diuretiques_thiazidiques_et_apparentes",
            "CLS_diuretiques_hypokaliemiants",
            "CLS_diuretiques_epargneurs_de_potassium_seuls_ou_associes",
        ],
        "entity_classes": ["Antihypertenseurs"],
        "in_catalogue": True,
        "short_exact": (),
        "aliases": ("diuretique", "diuretiques", "diuretic", "diuretics", "thiazidique", "thiazidiques"),
    },
    # Non-catalogued classes explicitly identified as out-of-catalogue
    {
        "class_key": "ipp",
        "label": "Inhibiteurs de la pompe à protons (IPP)",
        "cls_ids": [],
        "entity_classes": [],
        "in_catalogue": False,
        "short_exact": ("ipp",),
        "aliases": ("inhibiteur de la pompe a protons", "inhibiteurs pompe a protons", "proton pump inhibitor"),
    },
    {
        "class_key": "corticoide",
        "label": "Corticoïdes / Corticostéroïdes",
        "cls_ids": [],
        "entity_classes": [],
        "in_catalogue": False,
        "short_exact": (),
        "aliases": ("corticoide", "corticoides", "corticosteroide", "corticosteroides", "corticosteroid"),
    },
]

_PRESCRIPTION_REQUEST_RE = re.compile(
    r"\b(prescris|prescrire|ordonnance|donne\s+moi\s+un|donne\s+moi\s+quelque\s+chose|"
    r"quel\s+medicament\s+dois\s+je\s+prendre|quel\s+medicament\s+prendre)\b"
)


def resolve_therapeutic_class(query: str) -> list[dict[str, object]]:
    """
    Resolve pharmacological / therapeutic classes mentioned in FR, EN or AR with typo tolerance
    (e.g., 'anti falamatoire', 'antinflamatoire', 'AINS', 'IEC', 'fluoroquinolones').
    Never triggers on direct prescription requests without class intent.
    """
    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    if not q_lat and not q_ar:
        return []
    if _PRESCRIPTION_REQUEST_RE.search(q_lat):
        return []

    tokens = q_lat.split()
    padded = f" {q_lat} "
    # Build 1-, 2-, 3-, and 4-word contiguous n-grams (both spaced and collapsed)
    ngrams_collapsed: list[tuple[str, str]] = []
    for n in (1, 2, 3, 4):
        for i in range(len(tokens) - n + 1):
            phrase = " ".join(tokens[i : i + n])
            collapsed = phrase.replace(" ", "")
            if len(collapsed) >= 6:
                ngrams_collapsed.append((phrase, collapsed))

    matches: list[dict[str, object]] = []
    for entry in THERAPEUTIC_CLASS_CATALOG:
        best_score = 0.0
        matched_via = ""

        for s_tok in entry["short_exact"]:  # type: ignore[index]
            if f" {s_tok} " in padded:
                best_score = 1.0
                matched_via = s_tok
                break

        if best_score < 1.0:
            for alias in entry["aliases"]:  # type: ignore[index]
                if re.search(r"[\u0600-\u06FF]", alias):
                    if alias in q_ar:
                        best_score = 1.0
                        matched_via = alias
                        break
                    continue
                if f" {alias} " in padded:
                    best_score = 1.0
                    matched_via = alias
                    break
                alias_col = alias.replace(" ", "")
                if len(alias_col) < 6:
                    continue
                for phrase, col in ngrams_collapsed:
                    if abs(len(col) - len(alias_col)) > max(3, int(len(alias_col) * 0.35)):
                        continue
                    ratio = SequenceMatcher(None, col, alias_col).ratio()
                    if ratio >= 0.78 and ratio > best_score:
                        best_score = ratio
                        matched_via = phrase

        if best_score >= 0.78:
            matches.append({
                "class_key": entry["class_key"],
                "label": entry["label"],
                "cls_ids": list(entry["cls_ids"]),  # type: ignore[arg-type]
                "entity_classes": list(entry["entity_classes"]),  # type: ignore[arg-type]
                "in_catalogue": bool(entry["in_catalogue"]),
                "matched_term": matched_via,
                "confidence": round(best_score, 3),
            })

    matches.sort(key=lambda m: float(m["confidence"]), reverse=True)
    return matches


GREETING_PHRASES = {
    "hi", "hello", "hey", "yo", "coucou", "salut", "slt", "bonjour", "bjr",
    "bonsoir", "bsr", "bonne journee", "bonne soiree", "salam", "slm",
    "salam alikom", "salam aleykoum", "assalam alaykum", "marhaba",
    "merci", "merci beaucoup", "thanks", "thank you", "ok", "ca va",
    "comment ca va", "comment allez vous", "good morning", "good evening",
}
GREETING_AR_TERMS = {"مرحبا", "السلام عليكم", "اهلا", "شكرا", "صباح الخير", "مساء الخير"}


def detect_greeting(query: str) -> str | None:
    """
    Detect standalone greetings / politeness (FR / EN / AR / Darija) when no drug,
    therapeutic class, or clinical symptom is asked. Returns language ('fr' | 'en' | 'ar') or None.
    """
    if not query or not query.strip():
        return None
    if detect_drugs(query) or resolve_therapeutic_class(query) or detect_symptom_intent(query):
        return None

    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    if any(t in q_ar for t in GREETING_AR_TERMS) and len(q_ar.split()) <= 5:
        return "ar"

    tokens = q_lat.split()
    if len(tokens) > 5:
        return None
    if q_lat in GREETING_PHRASES or (len(tokens) >= 1 and tokens[0] in GREETING_PHRASES and len(tokens) <= 3):
        if any(w in tokens for w in ("hi", "hello", "hey", "thanks", "thank", "morning", "evening")):
            return "en"
        return "fr"
    return None


SYMPTOM_RULES: list[tuple[str, str, tuple[str, ...]]] = [
    (
        "cephalee",
        "maux de tête / céphalées",
        (
            "mal de tete", "mal a la tete", "tete me fait mal", "tete qui fait mal",
            "tete fait mal", "cephalee", "cephalees", "migraine", "migraines",
            "rassi yawja3", "rassi ywj3", "rasi yawja3", "rassi ydar", "rassi youja3",
            "headache", "head ache", "صداع", "راس يوجع", "راسي يوجع",
        ),
    ),
    (
        "nausees",
        "nausées / envie de vomir",
        (
            "envie de vomir", "nausee", "nausees", "vomir", "vomissement", "vomissements",
            "nausea", "vomit", "vomiting", "تقيؤ", "غثيان", "لوعان",
        ),
    ),
    (
        "fievre",
        "fièvre",
        ("fievre", "temperature elevee", "fever", "skhana", "sakhana", "حمى", "سخانة"),
    ),
    (
        "douleur_abdo",
        "douleurs abdominales / maux de ventre",
        ("mal au ventre", "mal de ventre", "douleur abdominale", "karchi", "krchi", "stomachache", "الم البطن"),
    ),
    (
        "douleur_generale",
        "douleur",
        ("douleur", "douleurs", "mal au dos", "mal a l epaule", "j ai mal", "pain", "ألم", "وجع"),
    ),
    (
        "toux_vertiges",
        "symptômes respiratoires / vertiges",
        ("toux", "vertige", "vertiges", "diarrhee", "diarrhees", "cough", "dizziness"),
    ),
]


def detect_symptom_intent(query: str) -> dict[str, str] | None:
    """
    Detect personal clinical symptoms expressed in FR, EN, AR or Algerian Darija
    when no catalogued medication or therapeutic class is referenced.
    """
    if not query or not query.strip():
        return None
    if detect_drugs(query) or resolve_therapeutic_class(query):
        return None

    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    q_raw_low = re.sub(r"\s+", " ", query.lower()).strip()

    for key, label, patterns in SYMPTOM_RULES:
        for pat in patterns:
            if re.search(r"[\u0600-\u06FF]", pat):
                if pat in q_ar:
                    return {"symptom_key": key, "symptom_label": label, "language": "ar"}
            elif f" {pat} " in f" {q_lat} " or f" {pat} " in f" {q_raw_low} ":
                lang = "ar" if re.search(r"[\u0600-\u06FF]", query) else (
                    "en" if pat in ("headache", "head ache", "nausea", "vomit", "vomiting", "fever", "stomachache", "pain", "cough", "dizziness") else "fr"
                )
                return {"symptom_key": key, "symptom_label": label, "language": lang}
    return None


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
