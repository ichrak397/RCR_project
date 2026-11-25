"""Records ANSM fins: UN RECORD PAR INTERACTION ("a + b" + niveau + description) pour les
médicaments de la liste (bloc propre) et pour les CLASSES qui les contiennent.
Le texte des lignes est conservé tel quel (conditions ANSM); on ajoute seulement la ligne
du titre (substance ou classe "a") devant l'interaction.
Entrée : data/clean/thesaurus_ansm_2026.txt
Sorties: data/records/ansm_entries.jsonl  et  data/records/foreign_records_final.jsonl
         (= foreign_records.jsonl + ansm_entries.jsonl, SANS les records "par page")
Usage  : python src/make_ansm_entries.py"""
import re, json, pathlib, unicodedata
from collections import Counter

SRC = pathlib.Path("data/clean/thesaurus_ansm_2026.txt")
OUT = pathlib.Path("data/records/ansm_entries.jsonl")
BASE = pathlib.Path("data/records/foreign_records.jsonl")
FINAL = pathlib.Path("data/records/foreign_records_final.jsonl")
URL = "https://ansm.sante.fr/documents/reference/thesaurus-des-interactions-medicamenteuses-1"
VERSION, COLLECTED, FILE = "2024-06-07", "2026-11-13", "thesaurus_ansm_2026.txt"

# nom (DCI française, majuscules sans accent) -> slug du médicament
NAMES = {
    "PARACETAMOL": "paracetamol", "IBUPROFENE": "ibuprofene", "DICLOFENAC": "diclofenac",
    "KETOPROFENE": "ketoprofene", "NAPROXENE": "naproxene",
    "ACIDE ACETYLSALICYLIQUE": "acide_acetylsalicylique", "MELOXICAM": "meloxicam",
    "PIROXICAM": "piroxicam", "CELECOXIB": "celecoxib", "TRAMADOL": "tramadol",
    "CODEINE": "paracetamol_codeine", "NEFOPAM": "nefopam", "AMOXICILLINE": "amoxicilline",
    "ACIDE CLAVULANIQUE": "amoxicilline_acide_clavulanique", "CEFIXIME": "cefixime",
    "CEFUROXIME": "cefuroxime", "CEFTRIAXONE": "ceftriaxone",
    "AZITHROMYCINE": "azithromycine", "CLARITHROMYCINE": "clarithromycine",
    "CIPROFLOXACINE": "ciprofloxacine", "LEVOFLOXACINE": "levofloxacine",
    "DOXYCYCLINE": "doxycycline", "SULFAMETHOXAZOLE": "cotrimoxazole",
    "TRIMETHOPRIME": "cotrimoxazole", "METRONIDAZOLE": "metronidazole",
    "GENTAMICINE": "gentamicine", "CLINDAMYCINE": "clindamycine", "AMLODIPINE": "amlodipine",
    "NIFEDIPINE": "nifedipine", "PERINDOPRIL": "perindopril", "RAMIPRIL": "ramipril",
    "ENALAPRIL": "enalapril", "LOSARTAN": "losartan", "VALSARTAN": "valsartan",
    "BISOPROLOL": "bisoprolol", "ATENOLOL": "atenolol", "NEBIVOLOL": "nebivolol",
    "HYDROCHLOROTHIAZIDE": "hydrochlorothiazide", "INDAPAMIDE": "indapamide",
    "SPIRONOLACTONE": "spironolactone", "METHYLDOPA": "methyldopa",
}
LEVELS = {"CONTRE-INDICATION": "Contre-indication",
          "ASSOCIATION DECONSEILLEE": "Association déconseillée",
          "PRECAUTION D'EMPLOI": "Précaution d'emploi",
          "A PRENDRE EN COMPTE": "À prendre en compte"}
REQUIRED = ["chunk_id", "drug", "text", "source_name", "tier", "url", "file",
            "section", "language", "version_date", "collected"]


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip().upper()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", norm(s).lower()).strip("_")[:50]


# Variantes réelles du texte : "Association déconseillée avec :", "Précaution d'emploi :",
# "Contre-indication avec ...", "Précaution d'emploi (en cas de ...):". On retient le niveau
# canonique si la ligne COMMENCE par un niveau suivi de rien, ":", "(" ou "avec".
LEVEL_RE = re.compile(r"^(CONTRE-INDICATION|ASSOCIATION DECONSEILLEE|PRECAUTION D'EMPLOI|"
                      r"A PRENDRE EN COMPTE)\s*(?:$|[:(]|AVEC\b)")


# Niveaux composites en abréviations (le niveau dépend de la dose ou du contexte, ex. "CI - PE").
ABBR = {"CI": "Contre-indication", "ASDEC": "Association déconseillée",
        "PE": "Précaution d'emploi", "APEC": "À prendre en compte"}
ABBR_RE = re.compile(r"^(?:CI|ASDEC|PE|APEC)(?:\s*-\s*(?:CI|ASDEC|PE|APEC))*$")


def level_of(line):
    n = norm(line)
    m = LEVEL_RE.match(n)
    if m:
        return LEVELS[m.group(1)]
    if ABBR_RE.match(n):
        return " / ".join(ABBR[p.strip()] for p in n.split("-"))
    return None


def is_upper(line):
    s = line.strip()
    letters = [c for c in s if c.isalpha()]
    return len(letters) >= 3 and all(c.isupper() for c in letters) and len(s) <= 100 \
    and not s.startswith("+") and not s.endswith(".")


def parse(lines):
    n = len(lines)

    def prev_nonempty(i):
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        return lines[j].strip() if j >= 0 else ""

    def is_heading(i):
        if not is_upper(lines[i]) or level_of(lines[i]):
            return False
        if prev_nonempty(i).startswith("+"):      # suite d'un "+ partenaire" qui passe à la ligne
            return False
        seen = 0
        for j in range(i + 1, min(n, i + 60)):
            t = lines[j].strip()
            if not t:
                continue
            if t.startswith("+"):
                return True
            if level_of(t):
                return False
            seen += 1
            if seen > 40:
                return False
        return False

    blocks, cur, i = [], None, 0
    while i < n:
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if is_heading(i):
            head, j = s, i + 1
            while head.count("(") > head.count(")") and j < n:   # titre sur 2 lignes
                head += " " + lines[j].strip()
                j += 1
            cur = {"heading": head, "header": [], "entries": []}
            blocks.append(cur)
            i = j
            continue
        if cur is None:
            i += 1
            continue
        if s.startswith("+"):
            partner, j = [s], i + 1
            while j < n and lines[j].strip() and is_upper(lines[j]) and not level_of(lines[j]):
                partner.append(lines[j].strip())
                j += 1
            while j < n and not lines[j].strip():
                j += 1
            level = ""
            if j < n and level_of(lines[j]):
                level, j = lines[j].strip(), j + 1
            desc = []
            while j < n:
                t = lines[j].strip()
                if t.startswith("+") or (t and is_heading(j)):
                    break
                if t:
                    desc.append(t)
                j += 1
            cur["entries"].append({"partner": partner, "level": level, "desc": desc})
            i = j
            continue
        if not cur["entries"]:
            cur["header"].append(s)
        i += 1
    return blocks


def own_slug(heading):
    h = norm(heading)
    for name, sl in NAMES.items():
        if re.match(rf"{re.escape(name)}(?![A-Z])", h):
            return sl
    return None


def class_members(block):
    members = norm(" ".join(l for l in block["header"] if not l.lower().startswith("voir aussi")))
    return sorted({sl for name, sl in NAMES.items()
                   if re.search(rf"(?<![A-Z]){re.escape(name)}(?![A-Z])", members)})


def build(blocks):
    recs, count = [], Counter()

    def add(drug, section, text, heading, level=""):
        count[drug] += 1
        r = {"chunk_id": f"ansm_{drug}_{count[drug]:04d}", "drug": drug, "text": text,
             "source_name": "ANSM", "tier": 3, "url": URL, "file": FILE,
             "section": section, "language": "fr", "version_date": VERSION,
             "collected": COLLECTED, "heading": heading[:150]}
        if level:
            r["niveau"] = level_of(level) or level
        recs.append(r)

    info = {"own": {}, "classes": {}}
    for b in blocks:
        sl = own_slug(b["heading"])
        mem = [] if sl else class_members(b)
        if not sl and not mem:
            continue
        if sl:
            drug = sl
            info["own"][sl] = info["own"].get(sl, 0) + len(b["entries"])
        else:
            drug = "classe_" + slug(b["heading"])
            info["classes"][b["heading"][:60]] = mem
            add(drug, "Classes", "\n".join([b["heading"]] + b["header"]), b["heading"])
        for e in b["entries"]:
            text = "\n".join([b["heading"]] + e["partner"] + ([e["level"]] if e["level"] else [])
                             + e["desc"])
            add(drug, "Interactions", text, f"{b['heading']} {' '.join(e['partner'])}", e["level"])
    return recs, info


if __name__ == "__main__":
    lines = SRC.read_text(encoding="utf-8", errors="ignore").splitlines()
    blocks = parse(lines)
    recs, info = build(blocks)
    print(f"{len(lines)} lignes | {len(blocks)} blocs (substances/classes) | {len(recs)} records")
    print("Médicaments avec bloc propre:", len(info["own"]), "->", ", ".join(sorted(info["own"])))
    sans = sorted(set(NAMES.values()) - set(info["own"]))
    print("Sans bloc propre (interactions via une classe):", ", ".join(sans))
    print("Classes retenues:")
    for k, v in sorted(info["classes"].items()):
        print("  ", k, "->", ", ".join(v))
    print("Niveaux:", dict(Counter(r.get("niveau", "-") for r in recs if r["section"] == "Interactions")))
    w = sorted(len(r["text"].split()) for r in recs) or [0]
    print(f"Mots par record: min {w[0]}, médiane {w[len(w)//2]}, max {w[-1]}")
    ids = [r["chunk_id"] for r in recs]
    pb = [f"{r['chunk_id']}: {k}" for r in recs for k in REQUIRED if k not in r]
    if len(ids) != len(set(ids)):
        pb.append("chunk_id en double")
    print("Validation:", "OK" if not pb else pb[:5])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if BASE.exists():
        with open(FINAL, "w", encoding="utf-8", newline="\n") as fh:
            for p in (BASE, OUT):
                for line in open(p, encoding="utf-8"):
                    fh.write(line.rstrip("\n") + "\n")
        print("Fusion:", FINAL)
    print("Ecrit:", OUT)