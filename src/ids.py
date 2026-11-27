"""Module commun d'identifiants (voir docs/ontology.md, section 3)."""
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
    return f"{prefix}:{slugify(label)}"


def med_id(nom: str, dosage: str, forme: str, code: str = "") -> str:
    base = f"{slugify(nom)}__{slugify(dosage)}__{slugify(forme)}"
    return f"med:{base}" + (f"__{slugify(code)}" if code else "")


SYMMETRIC = {"EQUIVALENT_DE", "INTERAGIT_AVEC"}


def triple_id(subject_id, predicate, object_id, chunk_id, citation) -> str:
    if predicate in SYMMETRIC and subject_id > object_id:
        subject_id, object_id = object_id, subject_id
    key = "|".join([subject_id, predicate, object_id, chunk_id, citation.strip().lower()])
    return "t:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]