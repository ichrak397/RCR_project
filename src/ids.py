"""Module commun d'identifiants (voir docs/ontology.md, v1.1).

Formats :
    DRUG_13_amoxicilline      substance active (DCI), numero 01..40 = liste du projet
    BRAND_<nom>_<dosage>_<forme>   produit enregistre (nomenclature)
    CLS_<slug>  IND_<slug>  CI_<slug>  EFF_<slug>  POP_<slug>
"""
import hashlib
import re
import unicodedata


def slugify(text: str) -> str:
    """Minuscules, sans accents, [a-z0-9_] uniquement."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", "_", text.lower())
    return text.strip("_")


def make_id(prefix: str, label: str) -> str:
    """prefix in {CLS, IND, CI, EFF, POP} -> ex. make_id('IND', 'Hypertension') = 'IND_hypertension'."""
    return f"{prefix}_{slugify(label)}"


def drug_id(number: int, dci: str) -> str:
    """drug_id(13, 'Amoxicilline') -> 'DRUG_13_amoxicilline'."""
    if not 1 <= number <= 40:
        raise ValueError("le numero doit etre entre 1 et 40")
    return f"DRUG_{number:02d}_{slugify(dci)}"


def brand_id(nom, dosage, forme, enregistrement: str = ""):
    """Le n° d'enregistrement rend l'ID unique (meme marque/dosage/forme, conditionnements differents)."""
    return "BRAND_" + "_".join(slugify(x) for x in (nom, dosage, forme, enregistrement) if x)

SYMMETRIC = {"EQUIVALENT_DE", "INTERAGIT_AVEC"}


def triple_id(subject, predicate, obj, chunk_id, citation) -> str:
    """Identifiant interne d'une preuve (calcule, jamais saisi a la main)."""
    if predicate in SYMMETRIC and subject > obj:
        subject, obj = obj, subject
    key = "|".join([subject, predicate, obj, chunk_id, " ".join(citation.lower().split())])
    return "t:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]

import csv

try:
    from src.drug_resolver import norm_drug_key, detect_drugs
except ImportError:
    from drug_resolver import norm_drug_key, detect_drugs

_DCI2ID = None


def _drug_table(path="data/entities.csv"):
    """norm(dci_fr) -> drug_id, lu directement dans entities.csv."""
    global _DCI2ID
    if _DCI2ID is None:
        with open(path, encoding="utf-8-sig", newline="") as f:
            _DCI2ID = {norm_drug_key(r["dci_fr"]): r["drug_id"].strip()
                       for r in csv.DictReader(f) if r.get("drug_id")}
    return _DCI2ID


def resolve_drug_id(name: str):
    """Nom (DCI, marque, fr/en/ar, champ `drug` d'un chunk) -> 'DRUG_xx_...' ou None.
    None = inconnu OU ambigu : on le signale, on ne devine jamais."""
    table = _drug_table()
    key = norm_drug_key(name)
    if key in table:
        return table[key]
    ids = {table[d] for d in detect_drugs(name) if d in table}
    return ids.pop() if len(ids) == 1 else None


