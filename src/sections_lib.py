"""Bibliothèque: doc_type() et split_sections() (découpage en rubriques).
Utilisée par make_sample.py. Le rapport de présence des rubriques est fait par check_sections.py."""
import re, hashlib, pathlib

CLEAN = pathlib.Path("data/clean")

# ---------- EMA (RCP numérotés: 4.1, 4.2 ...) ----------
EMA_SUB = re.compile(r"^(\d{1,2}\.\d{1,2})\s+([A-Z][A-Za-z ,/\-\(\)'’]{3,})\s*$")
EMA_TOP = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Z ,/\-\(\)'’]{3,})\s*$")
EMA_TITLES = [  # titres du RCP, avec ou sans numéro devant
    (r"therapeutic indications", "4.1"),
    (r"posology and method of administration", "4.2"),
    (r"contraindications", "4.3"),
    (r"special warnings and precautions for use", "4.4"),
    (r"interaction with other medicinal products and other forms of interaction", "4.5"),
    (r"fertility, pregnancy and lactation", "4.6"),
    (r"effects on ability to drive and use machines", "4.7"),
    (r"undesirable effects", "4.8"),
    (r"overdose", "4.9"),
]
LEAFLET_TITLES = (r"(What .{2,60} is and what it is used for|What you need to know before .{3,70}|"
                  r"How to (?:take|use|store) .{2,60}|Possible side effects|"
                  r"Contents of the pack and other information)")
EMA_LEAFLET = re.compile(rf"^(?:([1-6])\.?\s*)?{LEAFLET_TITLES}\s*$", re.I)
LEAF_START = re.compile(r"^(What|How|Possible|Contents)\b", re.I)
EMA_ANNEX = re.compile(r"^(ANNEX\s+[IV]+\b.{0,80}|[A-C]\.\s+(?:LABELLING|PACKAGE LEAFLET|MANUFACTURER|CONDITIONS)\b.{0,80}|PACKAGE LEAFLET\b.{0,80})$")
NUM_ONLY = re.compile(r"^\d{1,2}(?:\.\d{1,2})?\.?$")
EMA_KEYS = {"indications": "4.1", "posologie": "4.2",
            "contre-indications": "4.3", "interactions": "4.5"}

# ---------- DailyMed (Rx: rubriques numérotées ou non) ----------

DM_NAMES = (
    r"INDICATIONS\s*&\s*USAGE|"
    r"INDICATIONS(?: AND| &) USAGE|"
    r"INDICATIONS|"
    r"DOSAGE(?: AND| &) ADMINISTRATION|"
    r"DOSAGE FORMS(?: AND| &) STRENGTHS|"
    r"CONTRAINDICATIONS|"
    r"WARNINGS(?: AND| &) PRECAUTIONS|"
    r"WARNINGS|PRECAUTIONS|"
    r"DRUG INTERACTIONS|"
    r"INTERACTIONS WITH OTHER [A-Z ]{2,50}|"
    r"INTERACTION WITH [A-Z][A-Z -]{2,70}|"
    r"ADVERSE REACTIONS|"
    r"USE IN SPECIFIC POPULATIONS|"
    r"OVERDOSAGE|DESCRIPTION|CLINICAL PHARMACOLOGY|"
    r"BOXED WARNING|CLINICAL STUDIES|"
    r"NONCLINICAL TOXICOLOGY|REFERENCES|"
    r"DRUG ABUSE(?: AND| &) DEPENDENCE|"
    r"HOW SUPPLIED[^\n]{0,45}|"
    r"PATIENT COUNSELING INFORMATION|MEDICATION GUIDE|"
    r"INFORMATION FOR PATIENTS|"
    r"PACKAGE LABEL[^\n]{0,60}"
)

DM_TOP = re.compile(rf"^(?:(\d{{1,2}})\s+)?({DM_NAMES})\s*:?\s*$", re.I)
DM_SUB = re.compile(r"^(\d{1,2}\.\d{1,2})\s+([A-Z][A-Za-z ,/\-\(\)'’]{3,})\s*$")
DM_KEYS = {"indications": r"indications", "posologie": r"dosage",
           "contre-indications": r"contraindications",
           "interactions": r"interaction"}

# ---------- DailyMed OTC (Drug Facts) ----------
OTC = re.compile(r"^(Active ingredients?(?: \(.*\))?|Purposes?|Uses?|Warnings|"
                 r"Do not use|Ask a doctor.*|When using this product|"
                 r"Stop use and ask a doctor.*|Directions|Other information|"
                 r"Inactive ingredients?|Questions\??.*)\s*$", re.I)
OTC_KEYS = {"indications": r"^uses?$", "posologie": r"^directions$",
            "avertissements": r"^warnings$"}


def doc_type(name, text):
    n = name.lower()
    if "_ansm_" in n or n.startswith(("thesaurus", "index_")):
        return "ansm"
    if "_ema_" in n:
        return "ema"
    if "_dailymed_" in n:
        # Rx = au moins 2 rubriques de label différentes en titre (avec ou sans ":" / numéro)
        titres = set()
        for line in text.splitlines():
            m = DM_TOP.match(line.strip())
            if m and len(line) <= 90:
                titres.add(m.group(2).upper())
        return "dailymed_rx" if len(titres) >= 2 else "dailymed_otc"
    return "inconnu"


def heading(line, dtype):
    s = line.strip()
    if not s or len(s) > 90:
        return None
    if dtype == "ema":
        m = EMA_SUB.match(s) or EMA_TOP.match(s)
        if m:
            return f"{m.group(1)} {m.group(2).strip()}"
        m = EMA_LEAFLET.match(s)
        if m:
            num = f"{m.group(1)}. " if m.group(1) else ""
            return f"{num}{m.group(2).strip()}"
        if EMA_ANNEX.match(s):
            return s.strip()
        low = s.lower().rstrip(". ")
        for pat, num in EMA_TITLES:
            if re.fullmatch(pat, low):
                return f"{num} {s.strip().rstrip('.')}"
        return None
    if dtype == "dailymed_rx":
        m = DM_TOP.match(s)
        if m:
            return (f"{m.group(1)} " if m.group(1) else "") + m.group(2).upper().rstrip(" :")
        m = DM_SUB.match(s)
        return f"{m.group(1)} {m.group(2).strip()}" if m else None
    if dtype == "dailymed_otc":
        m = OTC.match(s)
        return m.group(1).strip().title() if m else None
    return None


def merge_numbers(lines):
    """EMA: si le numéro (4.1) est seul sur sa ligne, le recoller au titre suivant."""
    out, i = [], 0
    while i < len(lines):
        cur = lines[i].strip()
        if NUM_ONLY.match(cur):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            has_sub = "." in cur.rstrip(".")
            if (j < len(lines) and 0 < len(lines[j].strip()) <= 90
                    and (has_sub or LEAF_START.match(lines[j].strip()))):
                out.append(f"{cur.rstrip('.')} {lines[j].strip()}")
                i = j + 1
                continue
        out.append(lines[i])
        i += 1
    return out



def split_sections(text, dtype, min_words=3):
    """Liste de (rubrique, texte). Textes identiques dédoublonnés (CoAprovel)."""
    secs, cur, buf = [], "preamble", []
    lines = text.splitlines()

    if dtype == "ema":
        lines = merge_numbers(lines)

    for line in lines:
        h = heading(line, dtype)
        if h:
            secs.append((cur, "\n".join(buf).strip()))
            cur, buf = h, []
        else:
            buf.append(line)

    secs.append((cur, "\n".join(buf).strip()))

    out, seen = [], set()

    essential = (
        "indications",
        "dosage",
        "contraindications",
        "interaction",
        "4.1 ",
        "4.2 ",
        "4.3 ",
        "4.5 ",
    )

    for name, body in secs:
        norm = re.sub(r"\s+", " ", body).strip().lower()

        if not norm:
            continue

        is_essential = any(
            name.lower().startswith(prefix)
            for prefix in essential
        )

        if len(norm.split()) < min_words and not is_essential:
            continue

        key = hashlib.md5(norm.encode()).hexdigest()

        if key in seen:
            continue

        seen.add(key)
        out.append((name, body))

    return out



def key_status(names, dtype):
    low = [n.lower() for n in names]
    if dtype == "ema":
        found = {k: any(n.startswith(v + " ") for n in low) for k, v in EMA_KEYS.items()}
    elif dtype == "dailymed_rx":
        found = {k: any(re.search(v, n) for n in low) for k, v in DM_KEYS.items()}
    elif dtype == "dailymed_otc":
        found = {k: any(re.search(v, n) for n in low) for k, v in OTC_KEYS.items()}
    else:
        return {}, "TABLEAU"
    need = 2 if dtype == "dailymed_otc" else 3
    ok = sum(found.values()) >= need
    return found, "OK" if ok else "A_VERIFIER"