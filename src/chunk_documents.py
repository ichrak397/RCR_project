import json
from pathlib import Path

# Fichiers d'entrée (on ajoutera ceux de P2 ici dès qu'ils sont pushés)
INPUT_FILES = [
    "data/records/foreign_records_with_ansm.jsonl",
    "data/records/official_records.jsonl",
    # "data/records/portals_records.jsonl",
]

OUTPUT_FILE = "data/chunks.jsonl"

# Paramètres de chunking (docs/chunk_format.md Section 4)
CHUNK_SIZE = 250       # cible 200-300 mots
OVERLAP = 50           # 20% d'overlap (50 / 250 = 20%)

REQUIRED_FIELDS = [
    "chunk_id", "drug", "text", "source_name", "tier",
    "url", "file", "section", "language", "version_date", "collected"
]


def split_words(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[str]:
    words = text.split()
    if len(words) <= 300:
        return [text.strip()]

    chunks = []
    step = chunk_size - overlap
    for start in range(0, len(words), step):
        end = start + chunk_size
        piece = " ".join(words[start:end]).strip()
        if piece:
            chunks.append(piece)
        if end >= len(words):
            break
    return chunks


def validate_chunk(chunk: dict, seen_ids: set) -> list[str]:
    errors = []
    for field in REQUIRED_FIELDS:
        if field not in chunk:
            errors.append(f"Missing field: {field}")

    cid = chunk.get("chunk_id")
    if not cid or cid in seen_ids:
        errors.append(f"Duplicate or empty chunk_id: {cid}")

    tier = chunk.get("tier")
    if not isinstance(tier, int) or tier not in (1, 2, 3, 4):
        errors.append(f"Invalid tier: {tier}")

    lang = chunk.get("language")
    if lang not in ("fr", "en"):
        errors.append(f"Invalid language: {lang}")

    if not chunk.get("text") or not str(chunk["text"]).strip():
        errors.append("Empty text")

    return errors


def main():
    all_chunks = []
    seen_ids = set()
    validation_errors = 0

    for file_path in INPUT_FILES:
        path = Path(file_path)
        if not path.exists():
            print(f"[SKIP] File not found: {file_path}")
            continue

        with path.open("r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                text = str(record.get("text", "")).strip()
                if not text:
                    continue

                pieces = split_words(text)
                base_id = record["chunk_id"]

                for idx, piece in enumerate(pieces, start=1):
                    new_chunk = dict(record)
                    new_chunk["text"] = piece
                    new_chunk["chunk_id"] = base_id if len(pieces) == 1 else f"{base_id}_p{idx:02d}"

                    # Assurer l'unicité même si un ID existait déjà
                    if new_chunk["chunk_id"] in seen_ids:
                        suffix = 2
                        while f"{new_chunk['chunk_id']}_{suffix}" in seen_ids:
                            suffix += 1
                        new_chunk["chunk_id"] = f"{new_chunk['chunk_id']}_{suffix}"

                    errs = validate_chunk(new_chunk, seen_ids)
                    if errs:
                        validation_errors += 1
                        print(f"[ERROR] {file_path}:{line_num} ({new_chunk['chunk_id']}): {errs}")
                        continue

                    seen_ids.add(new_chunk["chunk_id"])
                    all_chunks.append(new_chunk)

    out_path = Path(OUTPUT_FILE)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"\nDone! Saved {len(all_chunks)} valid chunks to {OUTPUT_FILE}")
    print(f"Validation errors skipped: {validation_errors}")


if __name__ == "__main__":
    main()