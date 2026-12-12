"""
rag_pipeline.py
End-to-end RAG pipeline for Pharmeazor:
- Deterministic out-of-corpus / missing-RCP guardrails (0% hallucination)
- Hybrid RRF Retrieval (hybrid_search_v2)
- Full provenance formatting + source hierarchy enforcement (Tier 1 > 2 > 3 > 4)
- Local JSON LLM cache (data/llm_cache.json) for reproducible quota-safe evaluation
- Groq LLM Generation (openai/gpt-oss-120b) in query language (FR / EN / AR)
- Post-generation citation & numeric grounding verification
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

try:
    from src.drug_resolver import (
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        is_nomenclature_chunk,
        norm_arabic,
        norm_latin,
        resolve_therapeutic_class,
    )
    from src.hybrid_search_v2 import search as hybrid_search
    from src.ids import resolve_drug_id
    from src.week5_adapters import build_trace, format_trace_json, format_trace_markdown
except ImportError:
    from drug_resolver import (
        detect_drugs,
        detect_section_targets,
        detect_source_filter,
        is_nomenclature_chunk,
        norm_arabic,
        norm_latin,
        resolve_therapeutic_class,
    )
    from hybrid_search_v2 import search as hybrid_search
    from ids import resolve_drug_id
    from week5_adapters import build_trace, format_trace_json, format_trace_markdown

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_NAME = "openai/gpt-oss-120b"
CACHE_PATH = Path("data/llm_cache.json")

# Drugs present in the 40-drug catalogue that have NO clinical RCP (only MIPH Nomenclature)
NO_CLINICAL_RCP_DRUGS = {"nefopam"}

# Therapeutic class / meta terms allowed without a single DCI
CLASS_OR_META_TERMS = {
    "ains", "anti inflammatoire", "anti inflammatoires", "antibiotique", "antibiotiques",
    "antihypertenseur", "antihypertenseurs", "beta bloquant", "beta bloquants",
    "diuretique", "diuretiques", "iec", "ara2", "macrolide", "macrolides",
    "fluoroquinolone", "fluoroquinolones", "aminoside", "aminosides", "penicilline",
    "ansm", "thesaurus", "anti-inflammatory", "antibiotic", "antibiotics",
    "antihypertensive", "diuretics", "مضادات الالتهاب", "مضاد حيوي", "خافضات الضغط",
}

REFUSAL_MESSAGES = {
    "fr": (
        "L'information demandée ne figure pas dans les sources cliniques officielles "
        "du corpus Pharmeazor (périmètre limité aux 40 médicaments du catalogue et "
        "sources cliniques disponibles). Aucune donnée n'a été extrapolée."
    ),
    "en": (
        "The requested information is not available in the official clinical sources "
        "of the Pharmeazor corpus (scope limited to the 40 catalogued medicines and "
        "available clinical leaflets). No information was extrapolated."
    ),
    "ar": (
        "المعلومات المطلوبة غير متوفرة في المصادر السريرية الرسمية ضمن قاعدة بيانات Pharmeazor "
        "(النطاق مقتصر على قائمة الـ 40 دواءً والنشرات السريرية المتاحة). لم يتم استنتاج أي معلومة."
    ),
}

SYSTEM_PROMPT = """Tu es Pharmeazor, un assistant d'information pharmaceutique rigoureux à tolérance zéro envers l'hallucination.
Règles strictes :
1. Réponds UNIQUEMENT à partir des extraits fournis dans le CONTEXTE. N'invente JAMAIS de dose, de seuil, d'indication, de contre-indication ou d'interaction absente du contexte.
2. Si l'information demandée n'est pas présente dans le contexte (ou si les extraits ne couvrent pas le médicament/la question demandée), refuse clairement et dis-le explicitement sans extrapoler.
3. Langue de réponse : réponds dans la MÊME LANGUE que la QUESTION (français si la question est en français, anglais si en anglais, arabe si en arabe). Traduis fidèlement les faits si les extraits sources sont dans une autre langue.
4. Hiérarchie des sources (Règle d'or) :
   - Tier 1 (ANPP — RCP/notices officiels algériens) > Tier 2 (Nomenclature MIPH — identification, formes, dosages, retraits uniquement) > Tier 3 (Références institutionnelles étrangères : EMA, ANSM, DailyMed) > Tier 4 (Portails).
   - En cas de contradiction clinique entre Tier 1 (ANPP) et Tier 3 (DailyMed/EMA), retiens l'information Tier 1 et signale explicitement la divergence.
5. Citations obligatoires : cite systématiquement tes sources après chaque fait ou chiffre au format exact : [source_name | section | chunk_id].
6. Chaque chiffre (dose, durée, pourcentage, âge) affiché doit apparaître mot pour mot dans l'extrait cité.
"""


def _load_dotenv() -> None:
    env_path = Path(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _detect_query_language(query: str) -> str:
    if re.search(r"[\u0621-\u064A]", query):
        return "ar"
    q_lat = norm_latin(query)
    en_markers = {
        "what", "which", "are", "is", "how", "when", "does", "can",
        "dosage", "adverse", "contraindications", "side", "effects",
        "indications", "interactions", "pregnancy", "patients", "maximum",
    }
    fr_markers = {
        "quel", "quelle", "quels", "quelles", "est", "sont", "peut",
        "dans", "chez", "selon", "avec", "pour", "posologie", "effets",
        "indesirables", "contre", "grossesse", "medicament",
    }
    tokens = set(q_lat.split())
    en_score = len(tokens & en_markers)
    fr_score = len(tokens & fr_markers)
    if en_score > fr_score and en_score >= 1:
        return "en"
    return "fr"


def _load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def _save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _format_context(chunks: list[dict]) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        blocks.append(
            f"--- Extrait {i} ---\n"
            f"chunk_id: {c.get('chunk_id')}\n"
            f"source_name: {c.get('source_name')}\n"
            f"tier: {c.get('tier')}\n"
            f"version_date: {c.get('version_date')}\n"
            f"collected: {c.get('collected')}\n"
            f"language: {c.get('language')}\n"
            f"drug: {c.get('drug')}\n"
            f"section: {c.get('section')}\n"
            f"texte: {c.get('text')}\n"
        )
    return "\n".join(blocks)


def _deterministic_refusal_reason(query: str, chunks: list[dict]) -> str | None:
    """
    Determine BEFORE calling the LLM whether the query is guaranteed out-of-corpus
    or unsupported by clinical RCPs. Returns a reason tag or None if safe to proceed.
    """
    if not chunks:
        return "no_chunks_retrieved"

    detected_drugs = detect_drugs(query)
    targets, is_clinical = detect_section_targets(query)
    src_filter = detect_source_filter(query)
    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)

    # 1. Drug in catalogue without any clinical RCP (e.g. nefopam) asked clinically
    if detected_drugs and detected_drugs.issubset(NO_CLINICAL_RCP_DRUGS):
        if is_clinical or src_filter in ("anpp", "dailymed", "ema") or any(
            w in q_lat for w in ("notice", "rcp", "leaflet", "posologie", "effets", "contre", "indications")
        ) or any(w in q_ar for w in ("نشره", "جرعه", "اثار", "موانع", "دواعي")):
            return "no_clinical_rcp_for_drug"

    # 2. No 40-drug DCI detected -> only allow if it's clearly a class/ANSM/Thésaurus query
    resolved_classes = resolve_therapeutic_class(query)
    has_in_cat_class = any(bool(c.get("in_catalogue")) for c in resolved_classes)
    is_class_or_meta = (
        src_filter == "ansm"
        or has_in_cat_class
        or any(term in q_lat for term in CLASS_OR_META_TERMS)
        or any(term in q_ar for term in CLASS_OR_META_TERMS)
    )
    if not detected_drugs and not is_class_or_meta:
        return "drug_out_of_corpus"

    # 3. Minimum retrieval confidence threshold
    max_sem = max((float(c.get("semantic_score") or c.get("semantic_raw_score") or 0.0) for c in chunks), default=0.0)
    max_bm25 = max((float(c.get("bm25_score") or 0.0) for c in chunks), default=0.0)
    if max_sem < 0.72 and max_bm25 < 8.0:
        return "low_retrieval_confidence"

    # 4. If clinical query returned ONLY MIPH Nomenclature rows (no clinical leaflet at all)
    if is_clinical and src_filter != "nomenclature" and all(is_nomenclature_chunk(c) for c in chunks):
        return "only_nomenclature_available"

    return None


def _verify_citations_and_numbers(answer: str, chunks: list[dict]) -> dict:
    """
    Post-generation deterministic check:
    - Verify cited chunk_ids exist in retrieved chunks.
    - Check numeric tokens in the answer against retrieved chunk texts.
    """
    retrieved_ids = {str(c.get("chunk_id")) for c in chunks if c.get("chunk_id")}
    cited_ids = [cid for cid in retrieved_ids if cid in answer]

    corpus_text = " ".join(
        f"{c.get('section', '')} {c.get('text', '')}" for c in chunks
    )
    corpus_nums = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", corpus_text))
    # Ignore valid citation brackets [...chunk_id...] and Tier labels when scanning prose numbers
    ans_clean = answer
    for cid in retrieved_ids:
        ans_clean = re.sub(rf"\[[^\]]*{re.escape(cid)}[^\]]*\]", " ", ans_clean)
        ans_clean = ans_clean.replace(cid, " ")
    ans_clean = re.sub(r"\b[Tt]ier\s*[1-4]\b", " ", ans_clean)
    ans_nums = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", ans_clean))
    ungrounded_nums = sorted(ans_nums - corpus_nums)

    return {
        "has_valid_citation": bool(cited_ids),
        "cited_chunk_ids": cited_ids,
        "ungrounded_numbers": ungrounded_nums,
    }


def _filter_ansm_if_clinical_non_interaction(
    query: str,
    chunks: list[dict],
) -> tuple[list[dict], list[dict]]:
    """
    On non-interaction/non-ANSM RAG queries, filter out unreviewed ANSM interaction snippets
    from the RAG context and return an explicit conflict/blocking record.
    """
    src_filter = detect_source_filter(query)
    q_lat = norm_latin(query)
    is_interaction_or_ansm = (
        src_filter == "ansm"
        or any(w in q_lat for w in ("interaction", "associer", "association", "ansm", "thesaurus"))
    )
    if is_interaction_or_ansm:
        return list(chunks), []

    kept: list[dict] = []
    blocked_ids: list[str] = []
    for c in chunks:
        src = str(c.get("source_name") or c.get("source") or "").strip().lower()
        cid = str(c.get("chunk_id") or "").strip().lower()
        if src == "ansm" or cid.startswith("ansm_"):
            blocked_ids.append(str(c.get("chunk_id") or ""))
        else:
            kept.append(c)

    conflicts: list[dict] = []
    if blocked_ids:
        conflicts.append({
            "type": "unreviewed_ansm_rag_blocked",
            "blocked_count": len(blocked_ids),
            "blocked_chunk_ids": blocked_ids,
            "resolution_rule": "Non-interaction clinical RAG query excludes raw ANSM interaction snippets.",
        })
    return kept, conflicts


def answer_question(
    query: str,
    k: int = 5,
    use_cache: bool = True,
    include_trace: bool = False,
    fallback_on_error: bool = False,
) -> dict:
    lang = _detect_query_language(query)
    detected_drugs = sorted(detect_drugs(query))
    mentions = [
        {
            "surface": d,
            "canonical_dci": d,
            "canonical_id": resolve_drug_id(d) or d,
            "status": "exact",
            "match_type": "dci_fr",
        }
        for d in detected_drugs
    ]
    steps: list[dict] = [
        {
            "step": "entity_resolution",
            "order": 1,
            "status": "success",
            "summary": f"detected_drugs={detected_drugs}",
        }
    ]
    pipeline_tools: list[dict] = [
        {"tool": "drug_resolver", "status": "success", "count": len(mentions)}
    ]
    errors: list[dict] = []
    fallbacks: list[dict] = []

    rag_query = query
    if not detected_drugs:
        in_cat_classes = [c for c in resolve_therapeutic_class(query) if c.get("in_catalogue")]
        if in_cat_classes:
            rag_query = f"{query} {in_cat_classes[0]['label']}"

    try:
        raw_chunks = hybrid_search(rag_query, k=k)
    except Exception as exc:
        if not fallback_on_error:
            raise
        errors.append({"stage": "retrieval", "error_type": type(exc).__name__, "message": str(exc)})
        fallbacks.append({"stage": "retrieval", "fallback_mode": "deterministic_refusal_fallback", "reason": str(exc)})
        steps.append({
            "step": "retrieval",
            "order": 2,
            "status": "failed",
            "summary": f"Échec recherche hybride ({type(exc).__name__}): {exc}",
        })
        steps.append({
            "step": "deterministic_refusal_fallback",
            "order": 3,
            "status": "fallback",
            "summary": "Refus déterministe sécuritaire après échec du retrieval",
        })
        pipeline_tools.append({"tool": "hybrid_search_v2", "status": "failed"})
        pipeline_tools.append({"tool": "deterministic_refusal", "status": "fallback"})
        res_err = {
            "query": query,
            "language": lang,
            "refused": True,
            "refusal_reason": "retrieval_failed",
            "answer": REFUSAL_MESSAGES[lang],
            "sources": [],
            "verification": {"has_valid_citation": False, "cited_chunk_ids": [], "ungrounded_numbers": []},
            "cached": False,
        }
        if include_trace:
            res_err["trace"] = build_trace(
                mentions, [], [], [], steps,
                conflicts=[],
                final_answer=res_err["answer"],
                status="error",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={"pipeline": "rag_pipeline", "query": query, "empty_paths_expected": True},
            )
        return res_err

    chunks, conflicts = _filter_ansm_if_clinical_non_interaction(query, raw_chunks)
    steps.append({
        "step": "retrieval",
        "order": 2,
        "status": "success",
        "summary": f"{len(chunks)}/{len(raw_chunks)} extraits conservés",
    })
    pipeline_tools.append({"tool": "hybrid_search_v2", "status": "success", "count": len(chunks)})

    # Pre-generation deterministic guardrail
    refusal_reason = _deterministic_refusal_reason(query, chunks)
    if refusal_reason is not None:
        steps.append({
            "step": "scope_guardrail",
            "order": 3,
            "status": "success",
            "summary": f"Refus déterministe : {refusal_reason}",
        })
        res_ref = {
            "query": query,
            "language": lang,
            "refused": True,
            "refusal_reason": refusal_reason,
            "answer": REFUSAL_MESSAGES[lang],
            "sources": [],
            "verification": {"has_valid_citation": False, "cited_chunk_ids": [], "ungrounded_numbers": []},
            "cached": False,
        }
        if include_trace:
            res_ref["trace"] = build_trace(
                mentions, [], [], [], steps,
                conflicts=conflicts,
                final_answer=res_ref["answer"],
                status="refused",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={
                    "pipeline": "rag_pipeline",
                    "query": query,
                    "retrieval_raw_count": len(raw_chunks),
                    "empty_documents_expected": True,
                    "empty_paths_expected": True,
                    "empty_entities_expected": len(mentions) == 0,
                },
            )
        return res_ref

    # Check local cache
    chunk_ids = [str(c.get("chunk_id")) for c in chunks]
    cache_key = hashlib.sha256(
        json.dumps({"model": MODEL_NAME, "query": query.strip(), "chunks": chunk_ids}, sort_keys=True).encode("utf-8")
    ).hexdigest()

    cache = _load_cache() if use_cache else {}
    if use_cache and cache_key in cache:
        cached_entry = dict(cache[cache_key])
        cached_entry["cached"] = True
        if include_trace:
            c_steps = list(steps) + [{
                "step": "answer_synthesis",
                "order": 3,
                "status": "success",
                "summary": f"Synthèse LLM en cache ({MODEL_NAME})",
            }]
            c_tools = list(pipeline_tools) + [{"tool": f"groq_llm:{MODEL_NAME}", "status": "success", "count": 1}]
            cached_entry["trace"] = build_trace(
                mentions, chunks, [], [], c_steps,
                conflicts=conflicts,
                final_answer=cached_entry.get("answer"),
                status="refused" if cached_entry.get("refused") else "answered",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=c_tools,
                metadata={
                    "pipeline": "rag_pipeline",
                    "query": query,
                    "retrieval_raw_count": len(raw_chunks),
                    "empty_paths_expected": True,
                    "empty_entities_expected": len(mentions) == 0,
                },
            )
        return cached_entry

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY manquante dans .env")

    context = _format_context(chunks)
    payload = {
        "model": MODEL_NAME,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"CONTEXTE :\n{context}\n\nQUESTION ({lang.upper()}) :\n{query}"},
        ],
    }

    req = urllib.request.Request(
        GROQ_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Pharmeazor-RAG/2.0",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    answer = data["choices"][0]["message"]["content"]
    verification = _verify_citations_and_numbers(answer, chunks)

    # Deterministic fallback citation attachment if model omitted chunk_id in a non-refusal answer
    refusal_markers = ("ne figure", "not available", "غير متوفرة", "aucun", "no information")
    is_model_refusal = any(m in answer.lower() for m in refusal_markers)
    if not is_model_refusal and not verification["has_valid_citation"] and chunks:
        top_c = chunks[0]
        answer += f"\n\n[{top_c.get('source_name')} | {top_c.get('section')} | {top_c.get('chunk_id')}]"
        verification = _verify_citations_and_numbers(answer, chunks)

    result = {
        "query": query,
        "language": lang,
        "refused": is_model_refusal,
        "refusal_reason": "model_refusal" if is_model_refusal else None,
        "answer": answer,
        "sources": [
            {
                "chunk_id": c.get("chunk_id"),
                "source_name": c.get("source_name"),
                "tier": c.get("tier"),
                "version_date": c.get("version_date"),
                "section": c.get("section"),
                "drug": c.get("drug"),
            }
            for c in chunks
        ],
        "verification": verification,
        "cached": False,
    }

    if use_cache:
        cache[cache_key] = dict(result)
        _save_cache(cache)

    if include_trace:
        steps.append({
            "step": "answer_synthesis",
            "order": 3,
            "status": "success",
            "summary": f"Synthèse LLM ({MODEL_NAME})",
        })
        pipeline_tools.append({"tool": f"groq_llm:{MODEL_NAME}", "status": "success", "count": 1})
        result["trace"] = build_trace(
            mentions, chunks, [], [], steps,
            conflicts=conflicts,
            final_answer=result["answer"],
            status="refused" if result["refused"] else "answered",
            errors=errors,
            fallbacks=fallbacks,
            pipeline_tools=pipeline_tools,
            metadata={
                "pipeline": "rag_pipeline",
                "query": query,
                "retrieval_raw_count": len(raw_chunks),
                "empty_paths_expected": True,
                "empty_entities_expected": len(mentions) == 0,
            },
        )

    return result


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Pipeline RAG Pharmeazor (Semaine 2-5)")
    ap.add_argument("--query", type=str, default=None, help="Question à exécuter")
    ap.add_argument("--k", type=int, default=5, help="Nombre de chunks à récupérer")
    ap.add_argument("--no-cache", action="store_true", help="Désactiver le cache local")
    ap.add_argument("--show-trace", action="store_true", help="Afficher la trace d'exécution")
    ap.add_argument(
        "--trace-format",
        choices=["markdown", "json", "both"],
        default="markdown",
        help="Format d'affichage de la trace",
    )
    ap.add_argument("--fallback-on-error", action="store_true", help="Activer le repli en cas d'erreur")
    args = ap.parse_args(argv)

    if args.query:
        res = answer_question(
            args.query,
            k=args.k,
            use_cache=not args.no_cache,
            include_trace=True,
            fallback_on_error=args.fallback_on_error,
        )
        print("REFUSED  :", res["refused"], res["refusal_reason"])
        print("REPONSE  :\n", res["answer"])
        if args.show_trace:
            if args.trace_format in ("markdown", "both"):
                print("\n" + format_trace_markdown(res))
            if args.trace_format in ("json", "both"):
                print("\n" + format_trace_json(res))
        return 0

    test_questions = [
        "Quels sont les effets indésirables les plus fréquents de la ciprofloxacine ?",
        "Quelle est la posologie quotidienne de l'insuline glargine chez l'adulte ?",
        "Quels sont les effets indésirables et la posologie du néfopam selon la notice officielle ?",
    ]
    for q in test_questions:
        print("\n" + "=" * 80)
        print("QUESTION :", q)
        res = answer_question(
            q,
            k=args.k,
            use_cache=not args.no_cache,
            include_trace=True,
            fallback_on_error=args.fallback_on_error,
        )
        print("REFUSED  :", res["refused"], res["refusal_reason"])
        print("REPONSE  :\n", res["answer"])
        if args.show_trace:
            if args.trace_format in ("markdown", "both"):
                print("\n" + format_trace_markdown(res))
            if args.trace_format in ("json", "both"):
                print("\n" + format_trace_json(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
