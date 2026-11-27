from pathlib import Path
import json

files = [
    Path("data/graph/triples_ansm_interactions.jsonl"),
    Path("data/records/ansm_entries.jsonl"),
]

for path in files:
    print(f"\n--- {path} ---")

    if not path.exists():
        print("Fichier introuvable")
        continue

    raw = path.read_bytes()

    try:
        content = raw.decode("utf-8")
        print("UTF-8 : OK")
    except UnicodeDecodeError as e:
        print("Erreur UTF-8 :", e)
        continue

    print("BOM UTF-8 :", raw.startswith(b"\xef\xbb\xbf"))

    suspicious = ("�", "Ã", "Â", "â€")
    count = 0
    total = 0

    for line in content.splitlines():
        if not line.strip():
            continue

        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            print("JSON invalide")
            continue

        for field in ("citation", "text"):
            value = record.get(field, "")
            if isinstance(value, str):
                total += 1
                if any(x in value for x in suspicious):
                    count += 1

    print("Champs examinés :", total)
    print("Champs suspects :", count)
