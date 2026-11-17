"""Bibliothèque: doc_type() et split_sections() (découpage en rubriques).
Utilisée par make_sample.py. Le rapport de présence des rubriques est fait par check_sections.py."""
import re, hashlib, pathlib

CLEAN = pathlib.Path("data/clean")

# ---------- EMA (RCP numérotés: 4.1, 4.2 ...) ----------
EMA_SUB = re.compile(r"^(\d{1,2}\.\d{1,2})\s+([A-Z][A-Za-z ,/\-\(\)'’]{3,})\s*$")
EMA_TOP = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Z ,/\-\(\)'’]{3,})\s*$")
EMA_KEYS = {"indications": "4.1", "posologie": "4.2",
            "contre-indications": "4.3", "interactions": "4.5"}

# ---------- DailyMed (Rx: rubriques numérotées ou non) ----------
DM_NAMES = (r"INDICATIONS(?: AND| &) USAGE|DOSAGE(?: AND| &) ADMINISTRATION|"
            r"CONTRAINDICATIONS|WARNINGS(?: AND| &) PRECAUTIONS|WARNINGS|PRECAUTIONS|"
            r"DRUG INTERACTIONS|ADVERSE REACTIONS|USE IN SPECIFIC POPULATIONS|"
            r"OVERDOSAGE|DESCRIPTION|CLINICAL PHARMACOLOGY|BOXED WARNING")
DM_TOP = re.compile(rf"^(?:(\d{{1,2}})\s+)?({DM_NAMES})\s*$", re.I)
DM_SUB = re.compile(r"^(\d{1,2}\.\d{1,2})\s+([A-Z][A-Za-z ,/\-\(\)'’]{3,})\s*$")
DM_KEYS = {"indications": r"indications", "posologie": r"dosage",
           "contre-indications": r"contraindications",
           "interactions": r"drug interactions"}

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
        has_rx = re.search(r"^\s*(?:\d{1,2}\s+)?INDICATIONS(?: AND| &) USAGE\s*$",
                           text, re.I | re.M)
        return "dailymed_rx" if has_rx else "dailymed_otc"
    return "inconnu"


def heading(line, dtype):
    s = line.strip()
    if not s or len(s) > 90:
        return None
    if dtype == "ema":
        m = EMA_SUB.match(s) or EMA_TOP.match(s)
        return f"{m.group(1)} {m.group(2).strip()}" if m else None
    if dtype == "dailymed_rx":
        m = DM_TOP.match(s)
        if m:
            return (f"{m.group(1)} " if m.group(1) else "") + m.group(2).upper()
        m = DM_SUB.match(s)
        return f"{m.group(1)} {m.group(2).strip()}" if m else None
    if dtype == "dailymed_otc":
        m = OTC.match(s)
        return m.group(1).strip().title() if m else None
    return None


def split_sections(text, dtype, min_words=3):
    """Liste de (rubrique, texte). Textes identiques dédoublonnés (CoAprovel)."""
    secs, cur, buf = [], "preamble", []
    for line in text.splitlines():
        h = heading(line, dtype)
        if h:
            secs.append((cur, "\n".join(buf).strip()))
            cur, buf = h, []
        else:
            buf.append(line)
    secs.append((cur, "\n".join(buf).strip()))
    out, seen = [], set()
    for name, body in secs:
        norm = re.sub(r"\s+", " ", body).strip().lower()
        if len(norm.split()) < min_words:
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