"""
split_sections.py : shared section splitter (Pharmeazor, Week 2, Person 1)

Input : one cleaned document (.txt / .xlsx) + its metadata
Output: section records (one JSON object per line, JSONL) that follow docs/chunk_format.md.
        Long sections are NOT cut here: Person 5 cuts them into 200-300 word chunks.

Handled formats (kind):
  ema        numbered sections 4.1, 4.2, 4.3, 4.5 ...
  dailymed   numbered headings "1 INDICATIONS AND USAGE" + OTC "Drug Facts" (Uses, Warnings, Directions)
  nomenclature  .xlsx, one record per medicine row
  ansm       table, fallback = one record per page block
  generic    portals / unknown: FR+EN keyword headings (Indications, Posologie ...)

Usage:
  python src/split_sections.py data/clean/ema/aqumeldi.txt --drug Aqumeldi \
      --source-name EMA --tier 3 --url https://... --collected 2026-11-16 \
      --version-date 2025-03-01 --population pediatric --out data/sections/aqumeldi_ema.jsonl
  (kind and language are auto-detected; override with --kind / --language)

In Python:
  from split_sections import split_document
  records = split_document(text, meta, kind="ema")
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

MIN_BODY_CHARS = 20          # shorter bodies = table-of-contents lines, dropped
REQUIRED = ["drug", "source_name", "tier", "url", "file", "language", "collected"]

# --------------------------------------------------------------------------
# Heading patterns. Reuse / extend with the ones from check_sections.py (Person 3).
# --------------------------------------------------------------------------
EMA_HEADING = re.compile(
    r"^\s*(\d{1,2}\.\d{1,2}|\d{1,2}\.)\s+([A-Z][^\n]{2,150})$"
)
DAILYMED_HEADING = re.compile(
    r"^\s*(\d{1,2})\s+([A-Z][A-Z0-9 ,&/()\-]{3,})$"
)
# --- Patterns reused from check_sections.py (found the sections in 40 of 46 files) ---
# A heading = short line (<= MAX_TITLE_LEN) that STARTS with the section name,
# with optional numbering ("4.3", "1", "2.1."). NUM already anchors the line start,
# so the "^" of the original patterns is dropped (otherwise "4.1 Indications" never matched).
NUM = r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?"
MAX_TITLE_LEN = 90
CHECK_PATTERNS = [
    r"indications?\s*(?:and|&)\s*usage",
    r"therapeutic\s+indications",
    r"indications?\b",
    r"contra-?indications?",
    r"dosage\s*(?:and|&)\s*administration",
    r"posology(?:\s+and\s+method\s+of\s+administration)?",
    r"drug\s+interactions?",
    r"interaction\s+with\s+other\s+medicinal\s+products",
    r"interactions?\b",
    r"adverse\s+reactions?",
    r"undesirable\s+effects?",
]


def known_heading(line):
    """Heading recognised by the check_sections.py patterns, else None."""
    line = line.strip()

    if not line or len(line) > MAX_TITLE_LEN or line.endswith((".", ",", ";")):
        return None

    low = line.lower()

    for pat in CHECK_PATTERNS:
        if re.search(NUM + pat, low):
            return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", line)

    return None

OTC_HEADINGS = [
    "drug facts", "active ingredient", "active ingredients", "purpose", "purposes",
    "uses", "use", "warnings", "do not use", "ask a doctor before use",
    "ask a doctor or pharmacist before use", "stop use and ask a doctor if",
    "when using this product", "keep out of reach of children", "directions",
    "other information", "inactive ingredients", "inactive ingredient", "questions",
]
OTC_HEADING = re.compile(r"^\s*(" + "|".join(re.escape(h) for h in OTC_HEADINGS) + r")\s*:?\s*$", re.I)
GENERIC_HEADING = re.compile(
   r"^\s*(?:\d{1,2}(?:\.\d{1,2})?\s*[.)-]?\s+)?"
    r"(indications?(?: th[ée]rapeutiques?)?|contre-?\s?indications?|posologie(?: et mode d.administration)?|"
    r"interactions?(?: m[ée]dicamenteuses)?|effets? ind[ée]sirables?|mises? en garde(?: et pr[ée]cautions d.emploi)?|"
    r"pr[ée]cautions? d.emploi|grossesse(?: et allaitement)?|surdosage|composition|"
    r"indications and usage|contraindications?|dosage and administration|drug interactions?|"
    r"adverse reactions|warnings(?: and precautions)?|use in specific populations|"
    r"clinical studies|clinical pharmacology|nonclinical toxicology|overdosage|"
    r"patient information)"
    r"\s*:?\s*$", re.I)

# --------------------------------------------------------------------------
# Canonical section names (so BM25 / semantic / Week 5 conflicts compare like with like)
# ORDER MATTERS: "contra-indications" must be tested before "indications".
# --------------------------------------------------------------------------
CANON = [
    # Contraindications must come before indications
    (r"contr(?:a|e)-?\s?indication|do not use", "Contre-indications"),
    (r"overdos|surdosage", "Surdosage"),
    (r"interaction", "Interactions"),

    (r"adverse|undesirable|side effects?|effets? ind[ée]sirables?",
     "Effets indésirables"),

    (r"warning|precaution|mises? en garde|pr[ée]caution",
     "Mises en garde"),

    (r"dosage forms|forms and strengths|formes et dosages",
    "Formes et dosages"),

    (r"posolog|dosage|dosing|dose|directions|how to take|how to use|administration",
    "Posologie"),
    (r"indication|therapeutic use|used for|^uses?$|usage",
     "Indications"),

    (r"pregnan|lactation|grossesse|allaitement|specific populations?",
     "Populations particulières"),

    

    (r"clinical studies|études cliniques",
     "Études cliniques"),

    (r"pharmacodynamic|pharmacokinetic|pharmacolog|mechanism of action|microbiology",
     "Pharmacologie"),

    (r"carcinogenesis|preclinical|nonclinical toxicology|toxicolog",
     "Sécurité préclinique"),

    (r"patient counseling|medication guide|patient information|information for patients",
    "Patient Information"),

    (r"ability to drive|conduite",
     "Effets sur la conduite"),

    (r"excipients|shelf life|nature and contents|storage|disposal|container|how supplied|how to store|contents of the pack|conservation",
     "Conservation et présentation"),

    (r"name of the medicinal|composition|description|active ingredient|inactive ingredient",
     "Composition"),
]


def canonical(title: str) -> str:
    t = title.strip().lower()
    for pat, name in CANON:
        if re.search(pat, t):
            return name
    return title.strip().title() if title.isupper() else title.strip()
def canonical_anpp(title: str) -> str:
    
    """Normalize ANPP section titles without mixing different sections."""
    import unicodedata
    t = unicodedata.normalize("NFKD", title.strip().lower())
    t = "".join(
        c for c in t
        if not unicodedata.combining(c)
    )
    t = re.sub(r"[’'`]", " ", t)
    t = re.sub(r"\s+", " ", t)

    patterns = [
        (r"denomination commerciale", "Dénomination commerciale"),
        (r"^denomination$", "Dénomination du médicament"),
        (r"denomination du medicament", "Dénomination du médicament"),
        (r"denomination commune internationale", "DCI"),
        (r"composition qualitative et quantitative|^description generale", "Composition"),
        (r"formule centesimale", "Formule centésimale"),
        (r"^forme pharmaceutique", "Forme pharmaceutique"),
        (r"indications therapeutiques", "Indications"),
        (r"posologie", "Posologie"),
        (r"contre.?indications", "Contre-indications"),
        (r"mises en garde", "Mises en garde"),
        (r"interactions?", "Interactions"),
        (r"fertilite|grossesse|allaitement", "Populations particulières"),
        (r"effets sur l aptitude", "Effets sur l’aptitude à conduire des véhicules et à utiliser des machines"),
        (r"effets indesirables", "Effets indésirables"),
        (r"surdosage", "Surdosage"),
        (r"proprietes pharmacologiques", "Propriétés pharmacologiques"),
        (r"pharmacodynamiques", "Pharmacodynamie"),
        (r"pharmacocinetiques", "Pharmacocinétique"),
        (r"securite preclinique", "Sécurité préclinique"),
        (r"donnees pharmaceutiques", "Données pharmaceutiques"),
        (r"liste des excipients", "Excipients"),
        (r"incompatibilites?", "Incompatibilités"),
        (r"duree de conservation", "Durée de conservation"),
        (r"precautions particulieres de conservation", "Précautions de conservation"),
        (r"nature et (?:contenu|contenance) de l emballage", "Présentation"),
        (r"precautions particulieres.*(?:elimination|manipulation)", "Élimination et manipulation"),
        (r"conditions? de delivrance", "Conditions de délivrance"),
        (r"informations administratives", "Informations administratives"),
        (r"nom et adresse du detenteur", "Détenteur de l’enregistrement"),
        (r"nom et adresse de l exploitant", "Exploitant de l’enregistrement"),
        (r"nom et adresse.*fabrication", "Sites de fabrication"),
        (r"numero.*(?:autorisation|decision|enregistrement|identification administrative)", "Numéro d’autorisation"),
        (r"date.*mise a jour", "Date de mise à jour"),
        (r"dosimetrie", "Dosimétrie"),
        (r"conditions ou restrictions", "Conditions d’utilisation sûre et efficace"),
        (
          r"(?:instructions pour la preparation|instructions supplementaires detaillees)",
          "Instructions de préparation"
        ),
    ]

    for pattern, section_name in patterns:
        if re.search(pattern, t):
            return section_name

    return title.strip()

def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def guess_language(text: str) -> str:
    sample = " " + re.sub(r"\s+", " ", text[:5000].lower()) + " "
    fr = sum(sample.count(w) for w in (" le ", " la ", " les ", " des ", " et ", " du ", " une ", " pour "))
    en = sum(sample.count(w) for w in (" the ", " and ", " of ", " with ", " for ", " is ", " to ", " in "))
    return "fr" if fr > en else "en"



def guess_kind(file: str, source_name: str) -> str:
    f, s = file.lower(), source_name.lower()

    if f.startswith("index_"):
        return "skip"

    if "thesaurus" in f:
        return "ansm"

    if f.endswith((".xlsx", ".xls")):
        return "nomenclature"
    if "anpp" in s or "anpp" in f:
       return "anpp"

    for k in ("ansm", "dailymed", "ema"):
        if k in s or k in f:
            return k

    if "dzair_pharma" in s or "pharmnet" in s:
        return "registration"

    return "generic"


# --------------------------------------------------------------------------
# Core: cut a text into (heading, body) blocks using a heading detector
# --------------------------------------------------------------------------


def cut_by_headings(text: str, detect):
    """detect(line) -> heading title or None. Returns [(title, body_text), ...]."""
    blocks, title, buf = [], "Preamble", []
    lines = text.splitlines()

    i = 0
    in_labelling = False

    while i < len(lines):
        line = lines[i]
        h = detect(line)
        skip_next = False

        # EMA: number and heading may be on separate lines
        if (
            detect is detect_ema
            and re.fullmatch(r"\s*\d{1,2}\.\s*", line)
            and i + 1 < len(lines)
        ):
            next_line = lines[i + 1].strip()

            if in_labelling:
                # Keep numbered patient leaflet headings only
                if EMA_LEAFLET.match(next_line):
                    h = f"{line.strip()} {next_line}"
                    skip_next = True
                else:
                    h = None
            else:
                combined_heading = detect(f"{line.strip()} {next_line}")

                if (
                    not combined_heading
                    and EMA_ADMIN_HEADING.match(next_line)
                ):
                    combined_heading = next_line

                if combined_heading:
                    h = combined_heading
                    skip_next = True

        # Ignore ordinary EMA headings inside Annex III
        if detect is detect_ema and in_labelling:
            if h and not (
                EMA_LEAFLET.match(h)
                or re.match(r"^ANNEX\s+[IVX]+\b", h, re.I)
            ):
                h = None

        # ANNEX III starts the labelling part
        if (
            detect is detect_ema
            and h
            and re.match(r"^ANNEX\s+III\b", h, re.I)
        ):
            in_labelling = True

        # Save the previous section when a new heading is found
        if h:
            blocks.append((title, "\n".join(buf).strip()))
            title, buf = h, []

            if skip_next:
                i += 1
        else:
            buf.append(line)

        i += 1

    blocks.append((title, "\n".join(buf).strip()))
    return blocks

EMA_TITLES = [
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
LEAFLET_TITLES = (
    r"(What .{2,60} is and what it is used for|"
    r"What you need to know before .{3,70}|"
    r"How to (?:take|use|store) .{2,60}|"
    r"Possible side effects|"
    r"Contents of the pack and other information)"
)

EMA_LEAFLET = re.compile(
    rf"^(?:([1-6])\.?\s*)?{LEAFLET_TITLES}\s*$",
    re.I
)

EMA_ADMIN_HEADING = re.compile(
    r"^(?:"
    r"MARKETING AUTHORISATION HOLDER|"
    r"NAME AND ADDRESS OF THE MARKETING AUTHORISATION HOLDER|"
    r"MARKETING AUTHORISATION NUMBER\(S\)|"
    r"DATE OF FIRST AUTHORISATION/RENEWAL OF THE AUTHORISATION|"
    r"DATE OF REVISION OF THE TEXT"
    r")$",
    re.I
)

EMA_ANNEX = re.compile(
    r"^(ANNEX\s+[IV]+\b.{0,80}|"
    r"[A-C]\.\s+(?:LABELLING|PACKAGE LEAFLET|MANUFACTURER|CONDITIONS)\b.{0,80}|"
    r"PACKAGE LEAFLET\b.{0,80})$",
    re.I
)
def detect_ema(line):
    line = line.strip()

    if not line:
        return None

    # Detect numbered EMA headings
    m = EMA_HEADING.match(line)
    if m:
        num, title = m.groups()
        if len(title.split()) <= 18 and not title.rstrip().endswith((".", ",", ";")):
            return f"{num} {title.strip()}"
    # Detect EMA patient leaflet headings
    m = EMA_LEAFLET.match(line)
    if m:
        number, title = m.groups()
        return f"{number or ''} {title.strip()}".strip()
        # Detect EMA annex and package leaflet headings
    m = EMA_ANNEX.match(line)
    if m:
        return m.group(0).strip()
    # Detect unnumbered EMA RCP headings
    low = line.lower().rstrip(". ")
    for pattern, number in EMA_TITLES:
        if re.fullmatch(pattern, low):
            return f"{number} {line.rstrip('. ').strip()}"

    return None
DAILYMED_NUMBERED_SECTIONS = {
    1: "Indications",
    2: "Posologie",
    4: "Contre-indications",
    5: "Mises en garde",
    6: "Effets indésirables",
    7: "Interactions",
    8: "Use In Specific Populations",
    12: "Clinical Pharmacology",
    13: "Nonclinical Toxicology",
    14: "Clinical Studies",
}
def detect_dailymed(line):
    line = line.strip()

    if not line:
        return None

    # Detect numbered subsections such as 1.1, 2.1, 5.1
    m = re.match(r"^(\d{1,2})\.\d+\s+(.+)$", line)

    if m:
        number = int(m.group(1))
        heading_text = m.group(2).strip()

        # Avoid interpreting dosage values such as 7.5 mg/kg as headings
        if re.match(r"^(mg|mcg|g|kg|ml|mmol)\b", heading_text, re.I):
            return None

        section = DAILYMED_NUMBERED_SECTIONS.get(number)

        if section:
            return section

    # Existing main heading detection
    m = DAILYMED_HEADING.match(line)
    if m:
        return m.group(2).strip()

    k = known_heading(line)
    if k:
        return k

    m = OTC_HEADING.match(line)
    if m:
        return m.group(1).strip()

    return None

def detect_generic(line):
    m = GENERIC_HEADING.match(line)
    if m:
        return m.group(1).strip()
    return known_heading(line)


def detect_anpp(line):
    """Detect numbered headings in ANPP medicine documents."""
    import unicodedata

    line = line.strip()
    if not line:
        return None

    # Accept numbering such as 4.1, 4.1. or 4-1
    m = re.match(
        r"^(\d{1,2}(?:[.-]\d{1,2})?)[.)-]?\s*(.+?)\s*$",
        line
    )

    if not m:
        return None

    number = m.group(1).replace("-", ".")
    title = m.group(2).strip()

    # Normalize accents and case for matching only
    normalized = unicodedata.normalize("NFKD", title)
    normalized = "".join(
       c for c in normalized
       if not unicodedata.combining(c)
    ).lower()

    # Normalize French apostrophes
    normalized = re.sub(r"[’'`]", " ", normalized)

    # Expected heading keywords for each section number
    expected = {
        "1": r"denomination",
        "1.1": r"denomination commerciale",
        "1.2": r"denomination commune internationale|\bdci\b",
        "2": r"composition qualitative et quantitative",
        "2.1": r"description generale",
        "2.2": r"formule centesimale",
        "3": r"forme pharmaceutique",
        "4": r"donnees cliniques",
        "4.1": r"indications therapeutiques",
        "4.2": r"posologie",
        "4.3": r"contre.?indications",
        "4.4": r"mises en garde",
        "4.5": r"interactions?",
        "4.6": r"fertilite|grossesse",
        "4.7": r"effets sur l aptitude",
        "4.8": r"effets indesirables",
        "4.9": r"surdosage",
        "5": r"proprietes pharmacologiques",
        "5.1": r"(?:proprietes )?pharmacodynamiques",
        "5.2": r"pharmacocinetiques",
        "5.3": r"(?:donnees de )?securite preclinique",
        "6": r"donnees pharmaceutiques",
        "6.1": r"liste des excipients",
        "6.2": r"incompatibilites?",
        "6.3": r"duree de conservation",
        "6.4": r"precautions particulieres de conservation",
        "6.5": r"nature et (?:contenu|contenance) de l emballage",
        "6.6": r"precautions particulieres.*(?:elimination|manipulation)",
        "6.7": r"precautions particulieres.*(?:elimination|manipulation)",
        "7": r"conditions? de delivrance",
        "8": r"informations administratives",
        "8.1": r"nom et adresse du detenteur",
        "8.2": r"nom et adresse de l exploitant",
        "8.3": r"nom et adresse",
        "8.4": r"numero.*(?:autorisation|decision|enregistrement|identification administrative)",
        "8.5": r"date.*mise a jour",
        "9": r"(?:pour les medicaments radio pharmaceutiques,\s*)?(?:details complets sur la )?dosimetrie",
        "10": r"conditions ou restrictions",
        "11": r"(?:pour les medicaments radio pharmaceutiques,\s*)?(?:instructions supplementaires detaillees|instructions pour la preparation)",
    }
    # Some ANPP files incorrectly number the update date as 8.1
    if number == "8.1" and re.match(
      r"date\s+de\s+mise\s+a\s+jour",
      normalized
    ):
       return title.rstrip(" :.")

    pattern = expected.get(number)


    if pattern and re.match(pattern, normalized):
        return title.rstrip(" :.")

    return None


def prepare_anpp_text(text: str) -> str:
    """Normalize inline content and known multiline ANPP headings."""
    lines = text.splitlines()
    prepared_lines = []
    i = 0

    while i < len(lines):
        line = lines[i]
                # Join multiline headings of ANPP sections 9 and 11
        section_match = re.match(
            r"^\s*(9|10|11)[.)]?\s*(.+)$",
            line
        )

        if section_match:
            section_number = section_match.group(1)

            continuation = []
            j = i + 1
            combined = line.strip()

            while j < len(lines):
                next_line = lines[j].strip()

                if not next_line:
                    break

                combined += " " + next_line

                normalized = unicodedata.normalize("NFKD", combined)
                normalized = "".join(
                    c for c in normalized
                    if not unicodedata.combining(c)
                ).lower()

                if section_number == "9":
                    complete = bool(re.search(r"\brayonnements?\b", normalized))
                elif section_number == "10":
                    complete = "du medicament" in normalized
                else:
                  complete = (
                   "specifications prevues" in normalized
                    or "instructions pour la preparation des radiopharmaceutiques" in normalized
                  )
                if complete:
                    break

                continuation.append(next_line)
                j += 1

            if complete:
                prepared_lines.append(combined)
                i = j + 1
                continue
            
        # Join known multiline continuations of ANPP section 8.3
        if re.match(r"^\s*8\.3[.)]?\s+", line):
            is_production = bool(
                re.search(r"Production\s*:\s*$", line, re.IGNORECASE)
            )

            continuation = []
            j = i + 1

            while j < len(lines) and len(continuation) < 3:
                next_line = lines[j].strip()

                # Do not consume the next numbered section
                if re.match(
                  r"^\s*\d{1,2}(?:[.-]\d{1,2}){0,2}[.)]?\s*(?=[A-Za-zÀ-ÿ])",
                  next_line
                ):
                  break
 
                continuation.append(next_line)
                j += 1

                joined = " ".join(continuation)

                if is_production:
                    complete = re.search(
                        r"lib.ration du produit-fini\)\s*:",
                        joined,
                        re.IGNORECASE
                    )
                else:
                    complete = re.search(
                        r"lib.ration des lots,\s*le cas .ch.ant\s*[;:]?",
                        joined,
                        re.IGNORECASE
                    )

                if complete:
                    break

            joined_continuation = " ".join(continuation)

            if is_production:
                heading_end = re.search(
                    r"lib.ration du produit-fini\)\s*:",
                    joined_continuation,
                    re.IGNORECASE
                )
            else:
                heading_end = re.search(
                    r"lib.ration des lots,\s*le cas .ch.ant\s*[;:]?",
                    joined_continuation,
                    re.IGNORECASE
                )

            if heading_end:
                combined = line.rstrip() + " " + joined_continuation

                # Keep the complete heading separate from its body
                heading_end = re.search(
                    r"lib.ration du produit-fini\)\s*:|"
                    r"lib.ration des lots,\s*le cas .ch.ant\s*[;:]?",
                    combined,
                    re.IGNORECASE
                )

                prepared_lines.append(
                    combined[:heading_end.end()].strip()
                )

                remainder = combined[heading_end.end():].strip()
                if remainder:
                    prepared_lines.append(remainder)

                i = j
                continue

        # Join the known continuation of section 6.6 / 6.7 headings
        if re.match(r"^\s*6\.[67][.)]?\s+", line):
            if i + 1 < len(lines) and re.match(
                r"^\s*ou des déchets dérivés\b",
                lines[i + 1],
                re.IGNORECASE
            ):
                line = line.rstrip() + " " + lines[i + 1].strip()
                i += 1

        if ":" in line:
            prefix, remainder = line.split(":", 1)

            if remainder.strip() and detect_anpp(prefix + ":"):
                prepared_lines.append(prefix.strip() + ":")
                prepared_lines.append(remainder.strip())
                i += 1
                
                continue

        prepared_lines.append(line)
        i += 1

    return "\n".join(prepared_lines)
# --------------------------------------------------------------------------
# Special formats
# --------------------------------------------------------------------------
def split_ansm(text: str):
    """ANSM thesaurus is a table: one record per page block."""
    pages = [p.strip() for p in text.split("\f") if p.strip()]
    if len(pages) <= 1:  # no form feeds: try "Page N" markers, then paragraph groups
        pages = [p.strip() for p in re.split(r"(?im)^\s*Page\s+\d+\s*(?:/\s*\d+)?\s*$", text) if p.strip()]
    if len(pages) <= 1:
        pages, cur, n = [], [], 0
        for para in re.split(r"\n\s*\n", text):
            w = len(para.split())
            if cur and n + w > 250:
                pages.append("\n\n".join(cur)); cur, n = [], 0
            cur.append(para); n += w
        if cur:
            pages.append("\n\n".join(cur))
    return [(f"Interactions (bloc {i})", p) for i, p in enumerate(pages, 1)]


def split_nomenclature_xlsx(path: Path):
    """Return (sheet_name, drug_name, text) for each medicine row."""
    from openpyxl import load_workbook

    out = []
    wb = load_workbook(path, read_only=True, data_only=True)

    try:
        for ws in wb.worksheets:
            header_row = None
            headers = None

            # Find the real header row in this worksheet
            for row_number, row in enumerate(
                ws.iter_rows(values_only=True), start=1
            ):
                values = [
                    str(v).strip() if v is not None else ""
                    for v in row
                ]

                if any(
                    "DENOMINATION COMMUNE INTERNATIONALE" in v.upper()
                    for v in values
                ):
                    header_row = row_number
                    headers = values
                    break

            if header_row is None:
                continue

            # Find the DCI column
            name_idx = next(
                i for i, h in enumerate(headers)
                if "DENOMINATION COMMUNE INTERNATIONALE" in h.upper()
            )

            # Read data after the header
            for row in ws.iter_rows(
                min_row=header_row + 1,
                values_only=True
            ):
                if name_idx >= len(row) or row[name_idx] is None:
                    continue

                name = str(row[name_idx]).strip()

                if not name:
                    continue

                cells = []

                for i, value in enumerate(row):
                    if value is None or str(value).strip() == "":
                        continue

                    header = headers[i] if i < len(headers) else f"col{i}"
                    cells.append(f"{header}: {str(value).strip()}")

                if cells:
                    text = " | ".join(cells)
                    out.append((ws.title, name, text))

    finally:
        wb.close()

    return out

def split_registration(text: str, source_name: str):
    """Split Algerian portal registration records."""

    source = source_name.lower()

    if "dzair_pharma" in source:
        pattern = re.compile(r"^\[([^\]]+)\]\s*$", re.MULTILINE)
        matches = list(pattern.finditer(text))

        blocks = []
        for i, match in enumerate(matches):
            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            title = match.group(1).strip()
            body = text[start:end].strip()

            if body:
                blocks.append((title, body))

        return blocks

    if "pharmnet" in source:
        body = text.strip()
        return [("Registration information", body)] if body else []

    return []

def join_split_headings(text: str):
    """Join generic headings split across two lines."""
    lines = text.splitlines()
    result = []
    i = 0

    while i < len(lines):
        current = lines[i].strip()
                # Join standalone EMA section numbers with the next heading
                # Join standalone EMA section numbers with the next heading
        if (
            re.match(r"^\d{1,2}\.\d{1,2}\.?$", current)
            and i + 1 < len(lines)
            and re.match(
                r"^\s*(Therapeutic indications|Posology and method of administration|"
                r"Contraindications|Special warnings and precautions for use|"
                r"Interaction with other medicinal products and other forms of interaction|"
                r"Fertility, pregnancy and lactation|"
                r"Effects on ability to drive and use machines|"
                r"Undesirable effects|Overdose)\s*$",
                lines[i + 1].strip(),
                re.I
            )
        ):
            result.append(current + " " + lines[i + 1].strip())
            i += 2

        # Keep existing Generic / ANPP heading handling
        elif (
            re.match(r"^\s*\d{1,2}\.\d{1,2}\s*[-.)]?\s*indications?\s*$", current, re.I)
            and i + 1 < len(lines)
            and re.match(r"^\s*th[ée]rapeutiques?\s*$", lines[i + 1].strip(), re.I)
        ):
            result.append(current + " " + lines[i + 1].strip())
            i += 2

        else:
            result.append(lines[i])
            i += 1

    return "\n".join(result)

# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def split_document(text: str, meta: dict, kind: str = None):
    """Return a list of section records (chunk-format dicts) for one document."""
    kind = kind or guess_kind(meta.get("file", ""), meta.get("source_name", ""))
    meta = dict(meta)
    meta.setdefault("language", guess_language(text))
    meta.setdefault("version_date", None)
    if kind == "skip":
     return []

    if kind == "anpp":
      text = prepare_anpp_text(text)
    elif kind in ("generic", "ema"):
       text = join_split_headings(text)
     
    if kind == "ema":
        blocks = cut_by_headings(text, detect_ema)
    elif kind == "anpp":
        blocks = cut_by_headings(text, detect_anpp)
    elif kind == "dailymed":
        blocks = cut_by_headings(text, detect_dailymed)
    elif kind == "ansm":
        blocks = split_ansm(text)
    elif kind == "registration":
        blocks = split_registration(text, meta["source_name"])
    else:
        blocks = cut_by_headings(text, detect_generic)
        
    if kind == "anpp":
        separated_blocks = []

        for title, body in blocks:
            if canonical_anpp(title) == "Date de mise à jour":
                warning_match = re.search(
                    r"(?im)^\s*ATTENTION\b",
                    body
                )

                if warning_match:
                    date_body = body[:warning_match.start()]
                    warning_body = body[warning_match.start():]

                    # Remove technical page headers/footers from the date section
                    date_body = re.sub(
                        r"(?im)^\s*(?:Code\s*:.*|Version\s*:.*|Page\s+\d+\s+sur\s+\d+)\s*$",
                        "",
                        date_body
                    ).strip()

                    separated_blocks.append((title, date_body))
                    separated_blocks.append((
                        "Informations complémentaires",
                        warning_body.strip()
                    ))
                    continue

            separated_blocks.append((title, body))

        blocks = separated_blocks
                # Remove repeated technical page metadata from ANPP sections
        cleaned_blocks = []

        for title, body in blocks:
            if title != "Preamble":
                body = re.sub(
                    r"(?im)^\s*(?:Code\s*:.*|Version\s*:.*|Page\s+\d+\s+sur\s+\d+.*)\s*$",
                    "",
                    body
                )

                body = re.sub(r"\n{3,}", "\n\n", body).strip()

            cleaned_blocks.append((title, body))

        blocks = cleaned_blocks

    if not any(t != "Preamble" and b for t, b in blocks):
        blocks = [("Document", text.strip())]

    records, seen, id_counters = [], set(), {}

    for title, body in blocks:
        body = body.strip()

         # Keep short but meaningful EMA patient leaflet sections
        min_chars = 1 if kind == "anpp" else (1 if kind == "ema" and (
            EMA_LEAFLET.match(title)
            or title.upper().startswith("ANNEX")
             or title.upper() == "PACKAGE LEAFLET"
        ) else MIN_BODY_CHARS)

        if len(body) < min_chars:
            continue

        clean_title = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", title)
        if kind == "ansm":
           section = title
        elif kind == "anpp":
           section = canonical_anpp(clean_title)
        elif kind == "ema" and (
            EMA_LEAFLET.match(title) or EMA_ANNEX.match(title)
        ):
             section = clean_title
        else:
           section = canonical(clean_title)
        key = (
           section,
           hashlib.md5(
              re.sub(r"\s+", " ", body.lower()).encode()
            ).hexdigest()
       )

        if key in seen:
          continue

        seen.add(key)

        

        base_id = f"{slug(meta['drug'])}_{slug(meta['source_name'])}_{slug(section)}"
        id_counters[base_id] = id_counters.get(base_id, 0) + 1
        chunk_number = id_counters[base_id]

        rec = {
            "chunk_id": f"{base_id}_{chunk_number:03d}",
            "drug": meta["drug"],
            "text": body,
            "source_name": meta["source_name"],
            "tier": int(meta["tier"]),
            "url": meta.get("url", ""),
            "file": meta["file"],
            "section": section,
            "language": meta["language"],
            "version_date": meta["version_date"],
            "collected": meta["collected"],
        }
        if meta.get("population"):
            rec["population"] = meta["population"]

        records.append(rec)

    return records


def status_of(records, text=""):
    """Return the document status."""

    secs = {r["section"] for r in records}

    # Algerian portal registration documents
    if records and any(
        section in {
            "Identification",
            "Conditionnement",
            "Fabricant",
            "Dates & Enregistrement",
            "Registration information"
        }
        for section in secs
    ):
        return "REGISTRATION"

    # OTC documents
    if "drug facts" in text.lower() or any(
        s.lower() == "drug facts" for s in secs
    ):
        return "OTC"

    # Clinical documents
    core = {"Indications", "Contre-indications", "Posologie", "Interactions"}

    if len(core & secs) >= 3:
        return "OK"

    return "A_VERIFIER"


def split_nomenclature(path: Path, meta: dict):
    meta = dict(meta)
    meta.setdefault("language", "fr")
    meta.setdefault("version_date", None)

    records, counters = [], {}

    for sheet_name, name, text in split_nomenclature_xlsx(path):
        drug = name or meta["drug"]

        counter_key = (slug(sheet_name), slug(drug))
        n = counters.get(counter_key, 0) + 1
        counters[counter_key] = n

        records.append({
            "chunk_id": (
                f"{slug(drug)}_{slug(meta['source_name'])}_"
                f"{slug(sheet_name)}_nomenclature_{n:03d}"
            ),
            "drug": drug,
            "text": text,
            "source_name": meta["source_name"],
            "tier": int(meta["tier"]),
            "url": meta.get("url", ""),
            "file": meta["file"],
            "section": "Nomenclature",
            "sheet": sheet_name,
            "language": meta["language"],
            "version_date": meta["version_date"],
            "collected": meta["collected"],
        })

    return records

def extract_url(text: str) -> str:
    """Extract the source URL from a cleaned text file."""
    match = re.search(
        r"^\s*URL\s*:\s*(https?://\S+)",
        text,
        re.MULTILINE | re.IGNORECASE
    )
    return match.group(1).strip() if match else ""


def main():
    ap = argparse.ArgumentParser(description="Split one document into section records (JSONL).")
    ap.add_argument("input")
    ap.add_argument("--drug", default="")
    ap.add_argument("--source-name", required=True)
    ap.add_argument("--tier", type=int, required=True, choices=[1, 2, 3, 4])
    ap.add_argument("--url", default="")
    ap.add_argument("--collected", required=True, help="YYYY-MM-DD")
    ap.add_argument("--version-date", default=None)
    ap.add_argument("--language", choices=["fr", "en"], default=None)
    ap.add_argument("--population", default=None)
    ap.add_argument(
        "--kind",
        choices=["ema", "dailymed", "nomenclature", "ansm",
                 "generic", "registration", "skip"],
        default=None
    )
    ap.add_argument("--out", required=True)

    a = ap.parse_args()
    p = Path(a.input)

    kind = a.kind or guess_kind(p.name, a.source_name)

# Excel nomenclature is read by openpyxl, not as plain text
    if kind == "nomenclature":
          text = ""
    else:
     text = p.read_text(encoding="utf-8", errors="ignore")

# Use manual URL first, otherwise extract it from the text file
    url = a.url or extract_url(text)

    meta = {
        "drug": a.drug,
        "source_name": a.source_name,
        "tier": a.tier,
        "url": url,
        "file": p.name,
        "collected": a.collected,
        "version_date": a.version_date
    }

    if a.language:
        meta["language"] = a.language

    if a.population:
        meta["population"] = a.population

    

    if kind == "nomenclature":
        recs = split_nomenclature(p, meta)
    else:
        if not a.drug and kind != "skip":
            sys.exit("--drug is required for this kind of file")
        recs = split_document(text, meta, kind)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)

    with open(a.out, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    secs = {}
    for r in recs:
        secs[r["section"]] = secs.get(r["section"], 0) + 1

    st = "NA" if kind in ("nomenclature", "ansm", "skip") else status_of(recs, text)

    print(f"{p.name} [{kind}] status={st} -> {len(recs)} records: {secs}")

    if st == "A_VERIFIER":
        print("  !! few known sections: check the headings of this file by hand")


if __name__ == "__main__":
    main()
