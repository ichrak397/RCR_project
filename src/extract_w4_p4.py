"""Extraction LLM complete (Semaine 4) pour les 12 antalgiques/AINS + 4 antibiotiques restants.
Utilise uniquement la bibliotheque standard Python (urllib) + Groq API.
"""
import json
import os
import time
import urllib.request
from pathlib import Path

from src.ids import make_id, resolve_drug_id
from src.graph_engine import load_chunks, evidence_from_chunk, norm_text


ALL_ANALGESICS = [
    "DRUG_01_paracetamol",
    "DRUG_02_ibuprofene",
    "DRUG_03_diclofenac",
    "DRUG_04_ketoprofene",
    "DRUG_05_naproxene",
    "DRUG_06_acide_acetylsalicylique",
    "DRUG_07_meloxicam",
    "DRUG_08_piroxicam",
    "DRUG_09_celecoxib",
    "DRUG_10_tramadol",
    "DRUG_11_paracetamol_codeine",
    "DRUG_12_nefopam",
]

ALL_ANTIBIOTICS_P2 = [
    "DRUG_15_cefixime",
    "DRUG_16_cefuroxime",
    "DRUG_23_cotrimoxazole",
    "DRUG_24_metronidazole",
]

MODEL_NAME = "openai/gpt-oss-120b"
CHUNKS_PATH = Path("data/chunks.jsonl")
CACHE_DIR = Path("data/cache_w4_p4")


def load_env_key() -> str:
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"].strip()
    env_path = Path(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GROQ_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GROQ_API_KEY introuvable. Definissez-le avec: set GROQ_API_KEY=gsk_...")


GROQ_API_KEY = load_env_key()

SYSTEM_PROMPT = """Tu es un extracteur de faits medicaux strict pour un graphe de connaissances pharmaceutiques.
A partir du texte fourni (DailyMed ou EMA), extrais UNIQUEMENT les faits explicitement mentionnes :
1. TRAITE : indications therapeutiques (maladies, infections, douleurs, symptomes traites).
2. CONTRE_INDIQUE_DANS : contre-indications formelles (allergies, pathologies, populations ou associations strictement contre-indiquees).

Regles absolues :
- N'invente RIEN hors du texte.
- Ne pas extraire les phrases generales de bon usage des antibiotiques ("reduce the development of drug-resistant bacteria...").
- Ne pas extraire les simples precautions d'emploi comme CONTRE_INDIQUE_DANS.
- Chaque "citation" DOIT etre une sous-chaine COPIEE MOT POUR MOT depuis le texte fourni.
- Reponds UNIQUEMENT avec un objet JSON valide de la forme :
  {"triples": [{"predicate": "TRAITE" ou "CONTRE_INDIQUE_DANS", "label": "nom court de l'indication ou contre-indication", "citation": "extrait exact du texte"}]}
"""


def find_drug_chunks(raw_chunks_list: list[dict], target_drug_ids: list[str]) -> list[dict]:
    selected = []
    target_set = set(target_drug_ids)
    for ch in raw_chunks_list:
        src = str(ch.get("source_name", ""))
        if not ("dailymed" in src.lower() or "ema" in src.lower()):
            continue
        sec = (str(ch.get("section", "")) + " " + str(ch.get("chunk_id", ""))).lower()
        if not any(k in sec for k in ("indic", "contre", "contra", "therap")):
            continue

        d_id = resolve_drug_id(ch.get("drug", "")) or resolve_drug_id(ch.get("dci", ""))
        if d_id in target_set:
            ch_copy = dict(ch)
            ch_copy["_resolved_drug_id"] = d_id
            selected.append(ch_copy)
    return selected


def call_llm_with_cache(chunk: dict) -> list[dict]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{chunk['chunk_id']}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    user_msg = f"Medicament: {chunk['_resolved_drug_id']}\nSource: {chunk['source_name']}\nTexte:\n{chunk['text']}"
    payload = json.dumps({
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")

    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                    "User-Agent": "Pharmeazor-RCR/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"] or "{}"
            data = json.loads(content)
            triples = data.get("triples", [])
            cache_file.write_text(json.dumps(triples, ensure_ascii=False, indent=2), encoding="utf-8")
            time.sleep(1.5)
            return triples
        except Exception as e:
            print(f"  [Retry {attempt+1}/3] {chunk['chunk_id']} : {e}")
            time.sleep(4 * (attempt + 1))
    return []


def run_extraction(target_drugs: list[str], out_file: Path, chunks_dict: dict, raw_chunks: list[dict]):
    relevant_chunks = find_drug_chunks(raw_chunks, target_drugs)
    print(f"\n=== Extraction vers {out_file} | Drugs: {len(target_drugs)} | Chunks: {len(relevant_chunks)} ===")

    valid_triples = []
    rejected_sub = 0

    for idx, ch in enumerate(relevant_chunks, 1):
        print(f"[{idx}/{len(relevant_chunks)}] {ch['chunk_id']} ({ch['source_name']})...")
        raw_items = call_llm_with_cache(ch)
        ev = evidence_from_chunk(ch["chunk_id"], chunks_dict)

        for item in raw_items:
            pred = (item.get("predicate") or "").strip()
            label = (item.get("label") or "").strip()
            cit = (item.get("citation") or "").strip()

            if pred not in ("TRAITE", "CONTRE_INDIQUE_DANS") or not label or not cit:
                continue

            if norm_text(cit) not in norm_text(ch["text"]):
                rejected_sub += 1
                continue

            prefix = "IND" if pred == "TRAITE" else "CI"
            obj_id = make_id(prefix, label)

            triple = {
                "subject": ch["_resolved_drug_id"],
                "predicate": pred,
                "object": obj_id,
                "chunk_id": ev["chunk_id"],
                "source": ev["source"],
                "tier": ev["tier"],
                "version_date": ev["version_date"],
                "citation": cit,
                "niveau": "",
                "extractor": "P4",
                "model": MODEL_NAME,
            }
            valid_triples.append(triple)

    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        for t in valid_triples:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")

    print(f"Termine {out_file.name}: {len(valid_triples)} valides, {rejected_sub} citations non exactes rejetees.")


if __name__ == "__main__":
    chunks_dict = load_chunks(CHUNKS_PATH)
    raw_chunks = [json.loads(l) for l in open(CHUNKS_PATH, encoding="utf-8") if l.strip()]

    run_extraction(ALL_ANALGESICS, Path("data/graph/triples_llm_antalgiques.jsonl"), chunks_dict, raw_chunks)
    run_extraction(ALL_ANTIBIOTICS_P2, Path("data/graph/triples_llm_antibiotiques_p2.jsonl"), chunks_dict, raw_chunks)