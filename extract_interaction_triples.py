
import csv
import json
import re
import unicodedata
from pathlib import Path

from src.ids import make_id


ROOT = Path(__file__).resolve().parent
RECORDS_FILE = ROOT / "data" / "records" / "ansm_entries.jsonl"
ENTITIES_FILE = ROOT / "data" / "entities.csv"
OUTPUT_DIR = ROOT / "data" / "graph"

TRIPLES_FILE = OUTPUT_DIR / "triples_ansm_interactions.jsonl"
REVIEW_FILE = OUTPUT_DIR / "ansm_interactions_review.jsonl"
REPORT_FILE = ROOT / "ansm_interactions_report.txt"


LEVELS = {
    "CONTRE_INDICATION": "contre_indication",
    "ASSOCIATION_DECONSEILLEE": "association_deconseillee",
    "PRECAUTION_EMPLOI": "precaution_emploi",
    "A_PRENDRE_EN_COMPTE": "a_prendre_en_compte",
}


def normalize(value):
    """Normalize text for exact, accent-insensitive matching."""
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    value = value.upper()
    value = value.replace("’", "'").replace("'", " ")
    value = re.sub(r"[^A-Z0-9]+", " ", value)
    return " ".join(value.split())


def read_jsonl(path):
    records = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"JSON invalide dans {path}, ligne {line_number}: {error}"
                )
    return records


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for record in records:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )


def load_drug_aliases():
    """Use only the official DCI values in entities.csv."""
    aliases = {}

    with ENTITIES_FILE.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            drug_id = row["drug_id"].strip()

            names = [row.get("dci_fr", ""), row.get("dci_en", "")]

            for name in names:
                # English DCI field may contain alternatives separated by /
                for alias in str(name or "").split("/"):
                    key = normalize(alias)

                    if not key:
                        continue

                    if key in aliases and aliases[key] != drug_id:
                        raise ValueError(
                            f"Alias ambigu: {alias}: "
                            f"{aliases[key]} / {drug_id}"
                        )

                    aliases[key] = drug_id

    return aliases


def load_class_aliases(records):
    """Generate class IDs with the official make_id helper."""
    aliases = {}

    for record in records:
        if record.get("section") != "Classes":
            continue

        heading = record.get("heading", "").strip()

        if not heading:
            continue

        key = normalize(heading)
        class_id = make_id("CLS", heading)

        if key in aliases and aliases[key] != class_id:
            raise ValueError(
                f"Classe ambiguë: {heading}: "
                f"{aliases[key]} / {class_id}"
            )

        aliases[key] = class_id

    return aliases


def map_participant(name, drug_aliases, class_aliases):
    """Map an exact participant name to an official DRUG or CLS ID."""
    key = normalize(name)

    if key in drug_aliases:
        return drug_aliases[key]

    if key in class_aliases:
        return class_aliases[key]

    return None


def metadata_levels(value):
    """Read the French level labels stored in the record metadata."""
    value = normalize(value)
    found = set()

    if "CONTRE INDICATION" in value:
        found.add("contre_indication")

    if "ASSOCIATION DECON" in value:
        found.add("association_deconseillee")

    if (
        "PRECAUTION D EMPLOI" in value
        or "PRECAUTION EMPLOI" in value
    ):
        found.add("precaution_emploi")

    if "A PRENDRE EN COMPTE" in value:
        found.add("a_prendre_en_compte")

    return found


def classify_section_header(line):
    """Recognize explicit level headings, not abbreviated CI/ASDEC codes."""
    value = normalize(line)

    if not value or len(value) > 110:
        return None

    # A short heading line, optionally followed by a colon.
    if value.startswith("CONTRE INDICATION"):
        return "contre_indication"

    if value.startswith("ASSOCIATION") and "DECON" in value:
        return "association_deconseillee"

    if value.startswith("ASSOCIATION NECESSITANT UNE PRECAUTION"):
        return "precaution_emploi"

    if value.startswith("PRECAUTION D EMPLOI"):
        return "precaution_emploi"

    if value.startswith("A PRENDRE EN COMPTE"):
        return "a_prendre_en_compte"

    return None


def extract_sections(text):
    """
    Extract exact text segments beginning with explicit level headings.
    Each citation ends immediately before the next recognized heading.
    """
    lines = text.splitlines()
    headers = []
    current_position = 0

    for line in lines:
        level = classify_section_header(line)

        if level:
            headers.append((current_position, level))

        current_position += len(line) + 1

    sections = []

    for index, (start, level) in enumerate(headers):
        if index + 1 < len(headers):
            end = headers[index + 1][0]
        else:
            end = len(text)

        citation = text[start:end].strip()

        if citation:
            sections.append({
                "niveau": level,
                "citation": citation,
            })

    return sections


def review_record(record, reason, participants=None):
    return {
        "chunk_id": record.get("chunk_id", ""),
        "heading": record.get("heading", ""),
        "niveau_metadata": record.get("niveau", ""),
        "participants": participants or [],
        "reason": reason,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    records = read_jsonl(RECORDS_FILE)

    drug_aliases = load_drug_aliases()
    class_aliases = load_class_aliases(records)

    triples = []
    reviews = []

    interaction_records = [
        record for record in records
        if record.get("section") == "Interactions"
    ]

    for record in interaction_records:
        heading = record.get("heading", "")
        text = record.get("text", "")
        chunk_id = record.get("chunk_id", "")

        # 1. Only two-participant interactions are eligible.
        participants = [
            part.strip()
            for part in heading.split("+")
        ]

        if len(participants) != 2:
            reviews.append(review_record(
                record,
                "Nombre de participants différent de 2: "
                "révision manuelle nécessaire.",
                participants,
            ))
            continue

        # 2. Both participants must match official IDs exactly.
        mapped = [
            map_participant(
                participant,
                drug_aliases,
                class_aliases,
            )
            for participant in participants
        ]

        if any(value is None for value in mapped):
            reviews.append(review_record(
                record,
                "Participant non reconnu dans entities.csv "
                "ou dans les classes ANSM.",
                participants,
            ))
            continue

        subject, obj = mapped

        # INTERAGIT_AVEC is symmetric: store one canonical orientation.
        if subject > obj:
            subject, obj = obj, subject

        # 3. Read levels from explicit text headings.
        sections = extract_sections(text)
        text_levels = {
            section["niveau"]
            for section in sections
        }

        expected_levels = metadata_levels(
            record.get("niveau", "")
        )

        if not sections:
            reviews.append(review_record(
                record,
                "Aucun titre de niveau explicite trouvé dans le texte.",
                participants,
            ))
            continue

        # 4. Do not silently ignore metadata/text disagreements.
        if text_levels != expected_levels:
            reviews.append(review_record(
                record,
                "Différence entre les niveaux du texte et les métadonnées. "
                f"Texte={sorted(text_levels)} ; "
                f"métadonnées={sorted(expected_levels)}.",
                participants,
            ))
            continue

        # 5. Create one evidence triple per explicit section.
        for section in sections:
            citation = section["citation"]

            if citation not in text:
                reviews.append(review_record(
                    record,
                    "Citation introuvable exactement dans le texte source.",
                    participants,
                ))
                continue

            triples.append({
                "subject": subject,
                "predicate": "INTERAGIT_AVEC",
                "object": obj,
                "chunk_id": chunk_id,
                "source": "ANSM",
                "tier": int(record["tier"]),
                "version_date": record["version_date"],
                "citation": citation,
                "niveau": section["niveau"],
            })

    write_jsonl(TRIPLES_FILE, triples)
    write_jsonl(REVIEW_FILE, reviews)

    report = [
        "ANSM INTERACTION EXTRACTION REPORT",
        "=================================",
        f"Total interaction records: {len(interaction_records)}",
        f"Extracted evidence triples: {len(triples)}",
        f"Records requiring manual review: {len(reviews)}",
        f"Official drug aliases: {len(drug_aliases)}",
        f"Official class aliases: {len(class_aliases)}",
        "",
        "Extracted levels:",
    ]

    for level in sorted(LEVELS.values()):
        count = sum(
            1 for triple in triples
            if triple["niveau"] == level
        )
        report.append(f"  {level}: {count}")

    report.extend([
        "",
        "Important:",
        "- Existing triples_ansm.jsonl was not modified.",
        "- Mirror relations use canonical endpoint ordering.",
        "- Separate evidence records are preserved.",
        "- Unmapped and ambiguous records are sent to manual review.",
    ])

    REPORT_FILE.write_text(
        "\n".join(report) + "\n",
        encoding="utf-8",
    )

    print("\n".join(report))
    print("\nFiles created:")
    print(TRIPLES_FILE)
    print(REVIEW_FILE)
    print(REPORT_FILE)


if __name__ == "__main__":
    main()
