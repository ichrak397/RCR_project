"""
llm_extract.py
Shared P5 LLM Knowledge Graph Extraction Runner for Pharmeazor (Semaine 3).
- Model: openai/gpt-oss-120b via Groq (strict JSON mode)
- Scope: DailyMed & EMA chunks in Indications / Contre-indications ONLY
- Cache: persistent JSON cache (data/llm_extract_cache.json) keyed by (chunk_id, model, prompt_version)
- Quota protection: call counter, --max-calls guard (default 50), <4000-token guard,
  rate-limit sleep (--sleep), max 3 retries on HTTP 429 / transient errors
- Deterministic post-LLM verbatim citation check & graph_engine validation (0% rejected)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

from groq import Groq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.drug_resolver import norm_drug_key
from src.graph_engine import canonicalize, norm_text, validate_triple
from src.ids import make_id, resolve_drug_id

MODEL_NAME = "openai/gpt-oss-120b"
PROMPT_VERSION = "v1.0"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ENTITIES_PATH = ROOT / "data" / "entities.csv"
DEFAULT_CACHE_PATH = ROOT / "data" / "llm_extract_cache.json"

PRESETS = {
    "antihypertenseurs_a": [
        "amlodipine", "nifedipine", "perindopril", "ramipril",
        "enalapril", "losartan", "valsartan",
    ],
    "antihypertenseurs_b": [
        "bisoprolol", "atenolol", "nebivolol", "hydrochlorothiazide",
        "indapamide", "spironolactone", "methyldopa",
    ],
}

PREFIX_MAP = {
    "TRAITE": "IND",
    "CONTRE_INDIQUE_DANS": "CI",
}

SYSTEM_PROMPT = """You are a clinical knowledge graph extractor for Pharmeazor.
Extract explicit medical relations from the provided DailyMed/EMA leaflet excerpt using ONLY these two predicates:
- TRAITE: the drug is indicated to treat, manage, or prevent a specific disease, symptom, or condition.
- CONTRE_INDIQUE_DANS: the drug is contraindicated in a specific condition, allergy, population, or concomitant therapy.

Strict Rules:
1. Extract ONLY explicit facts stated in the text. Do NOT infer, generalize, or invent anything.
2. For each triple, return:
   - "predicate": "TRAITE" or "CONTRE_INDIQUE_DANS"
   - "object": concise normalized condition name (e.g. "Hypertension", "Angioedema", "Pregnancy", "Hypersensitivity")
   - "citation": an EXACT verbatim substring copied character-for-character from the excerpt (NEVER use "..." or skip words).
3. Return ONLY valid JSON matching:
{"triples": [{"predicate": "...", "object": "...", "citation": "..."}]}
If no explicit indication or contraindication appears in the excerpt, return {"triples": []}.
"""


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_drug_id_map(entities_path: Path = ENTITIES_PATH) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with entities_path.open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            did = (row.get("drug_id") or "").strip()
            if not did:
                continue
            dci_key = norm_drug_key(row.get("dci_fr", ""))
            if dci_key:
                mapping[dci_key] = did
            parts = did.split("_", 2)
            if len(parts) == 3:
                mapping[norm_drug_key(parts[2])] = did
    return mapping


def _load_cache(cache_path: Path) -> dict:
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def _save_cache(cache_path: Path, cache: dict) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _cache_key(chunk_id: str, text: str) -> str:
    text_hash = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return f"{chunk_id}|{MODEL_NAME}|{PROMPT_VERSION}|{text_hash}"


def _estimate_prompt_tokens(chunk: dict) -> int:
    user_msg = f"Drug: {chunk['drug']}\nSection: {chunk['section']}\nSource: {chunk['source_name']}\nText:\n{chunk['text']}"
    return int((len(SYSTEM_PROMPT.split()) + len(user_msg.split())) * 1.4)


def _call_groq_with_retry(
    client: Groq,
    user_msg: str,
    stats: dict,
    max_retries: int = 3,
) -> dict:
    approx_tokens = int((len(SYSTEM_PROMPT.split()) + len(user_msg.split())) * 1.4)
    if approx_tokens > 3800:
        raise ValueError(f"Prompt exceeds safe 4000-token limit (~{approx_tokens} tokens)")

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            stats["api_calls"] += 1
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            usage = getattr(resp, "usage", None)
            if usage:
                stats["prompt_tokens"] += int(getattr(usage, "prompt_tokens", 0) or 0)
                stats["completion_tokens"] += int(getattr(usage, "completion_tokens", 0) or 0)
            raw = resp.choices[0].message.content or "{}"
            return json.loads(raw)
        except Exception as exc:
            last_err = exc
            msg = str(exc).lower()
            is_transient = any(k in msg for k in ("429", "rate", "limit", "timeout", "temporar", "connection"))
            if is_transient and attempt < max_retries:
                stats["retries_429"] += 1
                wait_s = 4 * (2 ** attempt)
                print(f"  [Retry {attempt + 1}/{max_retries}] {exc} -> wait {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise
    raise last_err


def _repair_verbatim_citation(citation: str, chunk_text: str) -> str:
    """
    Verify verbatim citation against chunk_text (aligned with graph_engine.norm_text).
    Attempts minor quote/punctuation realignment while guaranteeing exact substring match.
    """
    cit = str(citation or "").strip()
    if not cit:
        return ""
    norm_chunk = norm_text(chunk_text)
    if norm_text(cit) in norm_chunk:
        return cit

    # Attempt minor punctuation/smart-quote trim
    trimmed = cit.strip("\"' \n\t.")
    if len(trimmed) >= 8 and norm_text(trimmed) in norm_chunk:
        return trimmed

    # Attempt smart-quote alignment and extract the exact slice from chunk_text
    def _fold_quotes(s: str) -> str:
        return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-")

    folded_cit = norm_text(_fold_quotes(trimmed or cit))
    folded_chunk = norm_text(_fold_quotes(chunk_text))
    if len(folded_cit) >= 8 and folded_cit in folded_chunk:
        # Map back to original chunk_text slice using word-boundary regex
        words = [re.escape(w) for w in folded_cit.split()]
        pattern = r"\s+".join(words).replace(r"\'", "['’]").replace(r'\"', '["“”]')
        m = re.search(pattern, chunk_text, flags=re.I)
        if m and norm_text(m.group(0)) in norm_chunk:
            return m.group(0)

    return ""


def _parse_drugs_arg(drugs_arg: list[str] | None, drug_list_file: Path | None, preset: str) -> list[str]:
    if drug_list_file is not None:
        raw_lines = drug_list_file.read_text(encoding="utf-8").splitlines()
        return [x.strip() for line in raw_lines for x in line.split(",") if x.strip() and not x.strip().startswith("#")]
    if drugs_arg:
        return [x.strip() for item in drugs_arg for x in item.split(",") if x.strip()]
    return PRESETS[preset]


def run_extraction(
    drugs: list[str],
    output_jsonl: Path,
    extractor: str = "P5",
    cache_path: Path = DEFAULT_CACHE_PATH,
    limit_chunks: int | None = None,
    max_calls: int = 50,
    sleep_s: float = 2.2,
    dry_run: bool = False,
) -> dict:
    _load_dotenv()
    drug_to_id = load_drug_id_map()
    target_drugs = {norm_drug_key(d) for d in drugs}

    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        all_chunks = [json.loads(line) for line in f if line.strip()]

    target_chunks = [
        c for c in all_chunks
        if norm_drug_key(c.get("drug", "")) in target_drugs
        and c.get("source_name") in ("DailyMed", "EMA")
        and any(k in str(c.get("section", "")).lower() for k in ("indic", "contre"))
    ]
    if limit_chunks is not None:
        target_chunks = target_chunks[:limit_chunks]

    cache = _load_cache(cache_path)
    uncached = [c for c in target_chunks if _cache_key(c["chunk_id"], c["text"]) not in cache]
    est_tokens = sum(_estimate_prompt_tokens(c) for c in uncached)

    stats = {
        "chunks_total": len(target_chunks),
        "estimated_api_calls": len(uncached),
        "estimated_prompt_tokens": est_tokens,
        "api_calls": 0,
        "cache_hits": 0,
        "skipped_max_calls": 0,
        "retries_429": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "triples_accepted": 0,
        "triples_rejected": 0,
    }

    if dry_run:
        print(
            f"[DRY-RUN] {len(target_chunks)} chunks sélectionnés pour {sorted(target_drugs)} "
            f"({len(target_chunks) - len(uncached)} en cache, {len(uncached)} appels Groq estimés, "
            f"~{est_tokens} tokens prompt estimés)."
        )
        for idx, c in enumerate(target_chunks, 1):
            in_cache = "CACHE" if _cache_key(c["chunk_id"], c["text"]) in cache else "API"
            print(f"  {idx:02d}. [{in_cache}] {c['chunk_id']} ({c['source_name']} | {c['section']} | ~{_estimate_prompt_tokens(c)} tok)")
        return stats

    client = None
    accepted_triples: list[dict] = []
    rejected_logs: list[dict] = []

    for idx, ch in enumerate(target_chunks, 1):
        cid = ch["chunk_id"]
        drug_norm = norm_drug_key(ch["drug"])
        subj_id = resolve_drug_id(ch["drug"]) or drug_to_id.get(drug_norm)
        if not subj_id:
            raise ValueError(f"Unknown or ambiguous drug_id for {ch['drug']!r}")

        ckey = _cache_key(cid, ch["text"])
        if ckey in cache:
            parsed = cache[ckey]
            stats["cache_hits"] += 1
            source_mode = "CACHE"
        else:
            if stats["api_calls"] >= max_calls:
                stats["skipped_max_calls"] += 1
                print(f"[{idx}/{len(target_chunks)}] [SKIP max_calls={max_calls}] {cid}")
                continue
            if client is None:
                api_key = os.environ.get("GROQ_API_KEY")
                if not api_key:
                    raise EnvironmentError("GROQ_API_KEY manquante dans .env ou l'environnement.")
                client = Groq(api_key=api_key)
            user_msg = f"Drug: {ch['drug']}\nSection: {ch['section']}\nSource: {ch['source_name']}\nText:\n{ch['text']}"
            parsed = _call_groq_with_retry(client, user_msg, stats)
            cache[ckey] = parsed
            _save_cache(cache_path, cache)
            source_mode = "API"
            if idx < len(target_chunks):
                time.sleep(sleep_s)

        items = parsed.get("triples", []) if isinstance(parsed, dict) else []
        chunk_lookup = {cid: ch}
        added_here = 0

        for item in items:
            if not isinstance(item, dict):
                continue
            pred = str(item.get("predicate", "")).strip()
            raw_obj = str(item.get("object", "")).strip()
            cit = _repair_verbatim_citation(item.get("citation", ""), ch["text"])

            if pred not in PREFIX_MAP or not raw_obj or not cit:
                stats["triples_rejected"] += 1
                rejected_logs.append({"chunk_id": cid, "reason": "invalid_or_missing_citation", "raw": item})
                continue

            prefix = PREFIX_MAP[pred]
            obj_id = raw_obj if raw_obj.startswith(prefix + "_") else make_id(prefix, raw_obj)
            if len(obj_id) <= len(prefix) + 1:
                stats["triples_rejected"] += 1
                rejected_logs.append({"chunk_id": cid, "reason": "empty_object_slug", "raw": item})
                continue

            triple = {
                "subject": subj_id,
                "predicate": pred,
                "object": obj_id,
                "chunk_id": cid,
                "source": ch["source_name"],
                "tier": int(ch["tier"]),
                "version_date": str(ch.get("version_date") or ch.get("collected") or ""),
                "citation": cit,
                "niveau": "",
                "extractor": extractor,
                "model": MODEL_NAME,
            }
            if ch.get("population"):
                triple["population"] = str(ch["population"]).strip()

            triple = canonicalize(triple)
            errs = validate_triple(triple, chunk_lookup)
            if errs:
                stats["triples_rejected"] += 1
                rejected_logs.append({"chunk_id": cid, "reason": errs, "triple": triple})
                continue

            accepted_triples.append(triple)
            stats["triples_accepted"] += 1
            added_here += 1

        print(f"[{idx}/{len(target_chunks)}] ({source_mode}) {cid} -> {added_here} valid triples")

    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl.open("w", encoding="utf-8", newline="\n") as jf:
        for t in accepted_triples:
            jf.write(json.dumps(t, ensure_ascii=False) + "\n")

    if rejected_logs:
        rej_path = output_jsonl.with_name(output_jsonl.stem + "_rejected.jsonl")
        with rej_path.open("w", encoding="utf-8", newline="\n") as rf:
            for r in rejected_logs:
                rf.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("\n=== RÉSUMÉ EXTRACTION LLM ===")
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    print(f"Fichier écrit : {output_jsonl}")
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Runner LLM Pharmeazor (Semaine 3)")
    ap.add_argument("--preset", choices=sorted(PRESETS.keys()), default="antihypertenseurs_a")
    ap.add_argument("--drugs", nargs="+", help="DCI séparées par virgules ou espaces (ex: 'amlodipine,nifedipine')")
    ap.add_argument("--drug-list", type=Path, default=None, help="Fichier texte listant les DCI")
    ap.add_argument("--output", "--out", dest="output", type=Path, default=ROOT / "data" / "graph" / "triples_llm_antihypertenseurs_a.jsonl")
    ap.add_argument("--extractor", default="P5")
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    ap.add_argument("--limit-chunks", "--limit", dest="limit_chunks", type=int, default=None, help="Limiter à N chunks (ex: 3)")
    ap.add_argument("--max-calls", type=int, default=50, help="Plafond d'appels API Groq par session (défaut: 50)")
    ap.add_argument("--sleep", type=float, default=2.2, help="Pause entre appels API en secondes")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    drugs = _parse_drugs_arg(args.drugs, args.drug_list, args.preset)
    run_extraction(
        drugs=drugs,
        output_jsonl=args.output,
        extractor=args.extractor,
        cache_path=args.cache,
        limit_chunks=args.limit_chunks,
        max_calls=args.max_calls,
        sleep_s=args.sleep,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
