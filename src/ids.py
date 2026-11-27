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


def brand_id(nom: str, dosage: str, forme: str) -> str:
    return "BRAND_" + "_".join(slugify(x) for x in (nom, dosage, forme) if x)


SYMMETRIC = {"EQUIVALENT_DE", "INTERAGIT_AVEC"}


def triple_id(subject, predicate, obj, chunk_id, citation) -> str:
    """Identifiant interne d'une preuve (calcule, jamais saisi a la main)."""
    if predicate in SYMMETRIC and subject > obj:
        subject, obj = obj, subject
    key = "|".join([subject, predicate, obj, chunk_id, " ".join(citation.lower().split())])
    return "t:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]