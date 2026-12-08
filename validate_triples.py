import csv
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from src.ids import make_id, triple_id

ROOT = Path(__file__).resolve().parent

TRIPLE_FILES = [
    ROOT / "data/graph/triples_ansm.jsonl",
    ROOT / "data/graph/triples_ansm_interactions.jsonl",
]
RECORDS_FILE = ROOT / "data/records/ansm_entries.jsonl"
ENTITIES_FILE = ROOT / "data/entities.csv"

LEVELS = {
    "contre_indication",
    "association_deconseillee",
    "precaution_emploi",
    "a_prendre_en_compte",
}

REQUIRED = [
    "subject", "predicate", "object", "chunk_id",
    "source", "tier", "version_date", "citation",
]

ID_RE = {
    "DRUG": re.compile(r"^DRUG_(0[1-9]|[1-3][0-9]|40)_[a-z0-9_]+$"),
    "CLS": re.compile(r"^CLS_[a-z0-9_]+$"),
}

# Phase A (optional fields) - validated only if present
try:
    from src.ansm_review_policy import validate_applicability_shape, REVIEW_STATUSES
except ImportError:
    from ansm_review_policy import validate_applicability_shape, REVIEW_STATUSES


def read_jsonl(path):
    rows = []
    errors = []

    if not path.exists():
        return rows, [f"Fichier introuvable : {path.relative_to(ROOT)}"]

    with path.open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("La ligne JSON n'est pas un objet")
                rows.append((line_number, value))
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(
                    f"{path.name}, ligne {line_number} : JSON invalide ({exc})"
                )

    return rows, errors


def load_source_records():
    rows, errors = read_jsonl(RECORDS_FILE)
    records = {}

    for line_number, record in rows:
        chunk_id = record.get("chunk_id")
        if not chunk_id:
            errors.append(
                f"ansm_entries.jsonl, ligne {line_number} : chunk_id manquant"
            )
            continue

        if chunk_id in records:
            errors.append(f"chunk_id source dupliqué : {chunk_id}")
            continue

        records[chunk_id] = record

    return records, errors


def load_drug_ids():
    ids = set()

    with ENTITIES_FILE.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            drug_id = (row.get("drug_id") or "").strip()
            if drug_id:
                ids.add(drug_id)

    return ids


def load_class_ids(records):
    ids = set()

    for record in records.values():
        if record.get("section") == "Classes":
            heading = record.get("heading", "").strip()
            if heading:
                ids.add(make_id("CLS", heading))

    return ids


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_one(t, records, drug_ids, class_ids):
    errors = []

    for field in REQUIRED:
        value = t.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"champ manquant ou vide : {field}")

    if errors:
        return errors

    predicate = t["predicate"]
    if predicate not in {"MEMBRE_DE", "INTERAGIT_AVEC"}:
        errors.append(f"prédicat non autorisé pour P3 : {predicate}")
        return errors

    # Vérification des identifiants et des types
    for field in ("subject", "object"):
        entity_id = t[field]

        if not isinstance(entity_id, str):
            errors.append(f"{field} doit être une chaîne")
            continue

        if entity_id.startswith("DRUG_"):
            if not ID_RE["DRUG"].fullmatch(entity_id):
                errors.append(f"{field} : format DRUG invalide ({entity_id})")
            elif entity_id not in drug_ids:
                errors.append(f"{field} : médicament absent de entities.csv ({entity_id})")

        elif entity_id.startswith("CLS_"):
            if not ID_RE["CLS"].fullmatch(entity_id):
                errors.append(f"{field} : format CLS invalide ({entity_id})")
            elif entity_id not in class_ids:
                errors.append(f"{field} : classe absente des enregistrements ANSM ({entity_id})")

        else:
            errors.append(f"{field} : préfixe non autorisé ({entity_id})")

    if t["subject"] == t["object"]:
        errors.append("subject et object identiques")

    if predicate == "MEMBRE_DE":
        if not t["subject"].startswith("DRUG_"):
            errors.append("MEMBRE_DE : subject doit être un DRUG")
        if not t["object"].startswith("CLS_"):
            errors.append("MEMBRE_DE : object doit être un CLS")
        if (t.get("niveau") or "").strip():
            errors.append("MEMBRE_DE : niveau doit être vide")

    if predicate == "INTERAGIT_AVEC":
        if not t["subject"].startswith(("DRUG_", "CLS_")):
            errors.append("INTERAGIT_AVEC : type subject invalide")
        if not t["object"].startswith(("DRUG_", "CLS_")):
            errors.append("INTERAGIT_AVEC : type object invalide")

        niveau = (t.get("niveau") or "").strip()
        if not niveau:
            errors.append("INTERAGIT_AVEC sans niveau")
        elif niveau not in LEVELS:
            errors.append(f"niveau invalide : {niveau}")

        if t["subject"] >= t["object"]:
            errors.append("INTERAGIT_AVEC : ordre canonique incorrect (subject doit être < object)")

    # Provenance ANSM
    if t["source"] != "ANSM":
        errors.append(f"source incorrecte pour P3 : {t['source']}")

    try:
        tier = int(t["tier"])
        if tier != t["tier"] and str(t["tier"]).strip() != str(tier):
            errors.append(f"tier non entier : {t['tier']}")
        if not 1 <= tier <= 4:
            errors.append(f"tier hors intervalle 1-4 : {t['tier']}")
    except (TypeError, ValueError):
        errors.append(f"tier non entier : {t['tier']}")

    if not valid_date(t["version_date"]):
        errors.append(f"version_date invalide : {t['version_date']}")

    # Phase A
    if "review_status" in t and t.get("review_status") is not None:
        rs = t.get("review_status")
        if not isinstance(rs, str) or not rs.strip():
            errors.append("review_status must be a non-empty string if present")
        elif rs.strip() not in REVIEW_STATUSES:
            errors.append(f"review_status invalid: {rs}")
        elif rs.strip() == "approved_active":
            ar = t.get("approval_ref")
            if ar is None or not isinstance(ar, str) or not ar.strip():
                errors.append("approval_ref required (non-empty string) if review_status=approved_active")
            app = t.get("applicability")
            if not isinstance(app, dict):
                errors.append("applicability required (object) if review_status=approved_active")

    if "applicability" in t and t.get("applicability") is not None:
        app_errs = validate_applicability_shape(t.get("applicability"))
        for ae in app_errs:
            errors.append(f"applicability: {ae}")

    for str_field in ("scope_note_fr", "legacy_review", "source_file"):
        if str_field in t and t.get(str_field) is not None and not isinstance(t.get(str_field), str):
            errors.append(f"{str_field} must be a string if present")

    # Vérification de la preuve avec le chunk ANSM original
    record = records.get(t["chunk_id"])

    if record is None:
        errors.append(f"chunk_id introuvable : {t['chunk_id']}")
    else:
        if record.get("source_name") != t["source"]:
            errors.append("source différente de l'enregistrement original")

        if str(record.get("version_date", "")) != str(t["version_date"]):
            errors.append("version_date différente de l'enregistrement original")

        try:
            if int(record.get("tier")) != int(t["tier"]):
                errors.append("tier différent de l'enregistrement original")
        except (TypeError, ValueError):
            errors.append("tier source invalide ou manquant")

        source_text = record.get("text", "")
        citation = t["citation"]

        if not isinstance(citation, str) or not citation.strip():
            errors.append("citation vide ou invalide")
        elif citation not in source_text:
            errors.append("citation absente du texte source ANSM")

        if predicate == "MEMBRE_DE" and record.get("section") != "Classes":
            errors.append("MEMBRE_DE : chunk source n'est pas une section Classes")

        if predicate == "INTERAGIT_AVEC" and record.get("section") != "Interactions":
            errors.append("INTERAGIT_AVEC : chunk source n'est pas une section Interactions")

    return errors


def main():
    print("=" * 65)
    print("VALIDATION DES TRIPLETS ANSM - PHARMEAZOR")
    print("=" * 65)

    if not ENTITIES_FILE.exists():
        print(f"ERREUR : fichier absent : {ENTITIES_FILE}")
        return 1

    records, source_errors = load_source_records()
    drug_ids = load_drug_ids()
    class_ids = load_class_ids(records)

    print(f"Enregistrements source chargés : {len(records)}")
    print(f"Médicaments de entities.csv    : {len(drug_ids)}")
    print(f"Classes ANSM reconnues         : {len(class_ids)}")
    print()

    total = 0
    valid_total = 0
    all_errors = []
    predicates = Counter()
    seen_evidence = set()

    for path in TRIPLE_FILES:
        rows, json_errors = read_jsonl(path)
        file_valid = 0

        all_errors.extend(json_errors)

        print(f"Fichier : {path.name}")
        print("-" * 65)

        for line_number, triple in rows:
            total += 1
            predicates[triple.get("predicate", "INCONNU")] += 1

            errors = validate_one(triple, records, drug_ids, class_ids)

            # Identifiant calculé comme dans src/ids.py
            if all(isinstance(triple.get(k), str) and triple[k].strip()
                   for k in ("subject", "predicate", "object", "chunk_id", "citation")):
                calculated_id = triple_id(
                    triple["subject"],
                    triple["predicate"],
                    triple["object"],
                    triple["chunk_id"],
                    triple["citation"],
                )
                if calculated_id in seen_evidence:
                    errors.append(f"preuve dupliquée : {calculated_id}")
                else:
                    seen_evidence.add(calculated_id)

            if errors:
                for error in errors:
                    all_errors.append(
                        f"{path.name}, ligne {line_number} : {error}"
                    )
            else:
                file_valid += 1
                valid_total += 1

        print(f"Triplets lus   : {len(rows)}")
        print(f"Triplets valides : {file_valid}")
        print()

    print("=" * 65)
    print("RÉSUMÉ")
    print("=" * 65)
    print(f"Total de triplets : {total}")
    print(f"Triplets valides  : {valid_total}")
    print(f"Triplets invalides: {total - valid_total}")
    print(f"Prédicats         : {dict(predicates)}")
    print(f"Erreurs détectées : {len(all_errors)}")

    if all_errors:
        print("\nDÉTAIL DES ERREURS")
        for error in all_errors:
            print(" -", error)

        report_path = ROOT / "data/graph/validation_ansm_errors.txt"
        report_path.write_text("\n".join(all_errors) + "\n", encoding="utf-8")
        print(f"\nRapport des erreurs : {report_path.relative_to(ROOT)}")
        return 1

    print("\nSUCCÈS : tous les triplets ANSM ont passé les contrôles.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
