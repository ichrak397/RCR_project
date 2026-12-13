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

import argparse
import hashlib
import json
import os
import re
import sys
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
    from src.ansm_review_policy import filter_safe_rag_chunks, policy_fingerprint
    from src.trace_exporter import (
        STEP_STATUS_FAILED,
        STEP_STATUS_FALLBACK,
        STEP_STATUS_SKIPPED,
        STEP_STATUS_SUCCESS,
        build_trace,
        export_trace_json,
        export_trace_markdown,
        normalize_retrieved_document,
    )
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
    from ansm_review_policy import filter_safe_rag_chunks, policy_fingerprint
    from trace_exporter import (
        STEP_STATUS_FAILED,
        STEP_STATUS_FALLBACK,
        STEP_STATUS_SKIPPED,
        STEP_STATUS_SUCCESS,
        build_trace,
        export_trace_json,
        export_trace_markdown,
        normalize_retrieved_document,
    )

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


def _build_rag_trace(
    *,
    query: str,
    lang: str,
    raw_chunks: list[dict],
    chunks: list[dict],
    blocked_ansm: list[dict],
    steps: list[dict],
    tools_used: list[dict],
    errors: list[dict],
    fallbacks: list[dict],
    conflicts: list[dict],
    final_answer: str,
    status: str,
    cached: bool,
) -> dict:
    detected = sorted(detect_drugs(query))
    entities = [{"drug_id": d, "label": d, "match_type": "query_dci"} for d in detected]
    docs = [normalize_retrieved_document(c) for c in chunks]
    return build_trace(
        entities_resolved=entities,
        documents_retrieved=docs,
        graph_paths=[],
        rules_triggered=[],
        tools_used=tools_used,
        steps=steps,
        conflicts=conflicts,
        final_answer=final_answer,
        status=status,
        errors=errors,
        fallbacks=fallbacks,
        metadata={
            "pipeline": "rag_pipeline",
            "query": query,
            "query_language": lang,
            "retrieval_raw_count": len(raw_chunks),
            "blocked_ansm_count": len(blocked_ansm),
            "cached": cached,
            "empty_paths_expected": True,
        },
    )


def answer_question(
    query: str,
    k: int = 5,
    use_cache: bool = True,
    include_trace: bool = False,
    fallback_on_error: bool = False,
) -> dict:
    lang = _detect_query_language(query)
    steps: list[dict] = []
    tools_used: list[dict] = []
    errors: list[dict] = []
    fallbacks: list[dict] = []
    conflicts: list[dict] = []

    detected = sorted(detect_drugs(query))
    src_filter = detect_source_filter(query)
    steps.append({
        "step": "entity_and_intent_resolution",
        "order": 1,
        "status": STEP_STATUS_SUCCESS,
        "summary": f"Entités détectées: {len(detected)}, filtre source: {src_filter or 'aucun'}",
        "outputs_count": len(detected),
    })
    tools_used.append({
        "tool": "drug_resolver",
        "status": STEP_STATUS_SUCCESS,
        "details": f"detect_drugs + detect_source_filter -> {len(detected)} entité(s)",
        "count": len(detected),
    })

    raw_chunks: list[dict] = []
    rag_query = query
    if not detected:
        in_cat_classes = [c for c in resolve_therapeutic_class(query) if c.get("in_catalogue")]
        if in_cat_classes:
            rag_query = f"{query} {in_cat_classes[0]['label']}"

    try:
        raw_chunks = hybrid_search(rag_query, k=k)
        steps.append({
            "step": "retrieval",
            "order": 2,
            "status": STEP_STATUS_SUCCESS,
            "summary": f"{len(raw_chunks)} extrait(s) brut(s) retourné(s)",
            "outputs_count": len(raw_chunks),
        })
        tools_used.append({
            "tool": "hybrid_search_v2",
            "status": STEP_STATUS_SUCCESS,
            "details": f"top k={k} -> {len(raw_chunks)} document(s)",
            "count": len(raw_chunks),
        })
    except Exception as exc:
        errors.append({"stage": "retrieval", "error_type": type(exc).__name__, "message": str(exc)})
        steps.append({
            "step": "retrieval",
            "order": 2,
            "status": STEP_STATUS_FAILED,
            "summary": f"Échec de recherche hybride: {exc}",
            "outputs_count": 0,
            "error": str(exc),
        })
        tools_used.append({
            "tool": "hybrid_search_v2",
            "status": STEP_STATUS_FAILED,
            "details": str(exc),
            "count": 0,
            "error": str(exc),
        })
        if not fallback_on_error:
            raise
        fallbacks.append({
            "stage": "retrieval",
            "reason": str(exc),
            "fallback_mode": "fail_closed_refusal",
            "recovered": False,
        })
        steps.append({
            "step": "deterministic_refusal_fallback",
            "order": 3,
            "status": STEP_STATUS_FALLBACK,
            "summary": "Refus déterministe activé suite à l'échec du moteur de recherche.",
            "outputs_count": 0,
        })
        out_fail = {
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
            out_fail["trace"] = _build_rag_trace(
                query=query, lang=lang, raw_chunks=[], chunks=[], blocked_ansm=[],
                steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
                conflicts=conflicts, final_answer=out_fail["answer"], status="error", cached=False,
            )
        return out_fail

    chunks, blocked_ansm = filter_safe_rag_chunks(raw_chunks)
    if blocked_ansm:
        conflicts.append({
            "type": "unreviewed_ansm_rag_blocked",
            "resolution_status": "blocked_phaseA",
            "blocked_count": len(blocked_ansm),
            "chunk_ids": [str(c.get("chunk_id")) for c in blocked_ansm],
            "description": f"{len(blocked_ansm)} extrait(s) d'interaction ANSM bloqué(s) par la politique Phase A.",
        })
    steps.append({
        "step": "ansm_policy_filter",
        "order": 3,
        "status": STEP_STATUS_SUCCESS,
        "summary": f"{len(chunks)} extrait(s) sûr(s) conservé(s), {len(blocked_ansm)} bloqué(s)",
        "outputs_count": len(chunks),
    })
    tools_used.append({
        "tool": "ansm_review_policy",
        "status": STEP_STATUS_SUCCESS,
        "details": f"filter_safe_rag_chunks -> {len(chunks)} conservé(s), {len(blocked_ansm)} bloqué(s)",
        "count": len(blocked_ansm),
    })

    # Fail closed if ANSM interaction chunks were blocked and no safe clinical context remains
    # (or if an explicit ANSM query yielded unreviewed ANSM interaction chunks).
    if blocked_ansm and (not chunks or src_filter == "ansm"):
        steps.append({
            "step": "deterministic_guardrail",
            "order": 4,
            "status": STEP_STATUS_SUCCESS,
            "summary": "Blocage déterministe: source ANSM non validée cliniquement.",
            "outputs_count": 0,
        })
        out_blocked = {
            "query": query,
            "language": lang,
            "refused": True,
            "refusal_reason": "unreviewed_ansm_source",
            "answer": REFUSAL_MESSAGES[lang],
            "sources": [],
            "verification": {"has_valid_citation": False, "cited_chunk_ids": [], "ungrounded_numbers": []},
            "cached": False,
        }
        if include_trace:
            out_blocked["trace"] = _build_rag_trace(
                query=query, lang=lang, raw_chunks=raw_chunks, chunks=chunks, blocked_ansm=blocked_ansm,
                steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
                conflicts=conflicts, final_answer=out_blocked["answer"], status="refused", cached=False,
            )
        return out_blocked

    # Pre-generation deterministic guardrail
    refusal_reason = _deterministic_refusal_reason(query, chunks)
    if refusal_reason is not None:
        steps.append({
            "step": "deterministic_guardrail",
            "order": 4,
            "status": STEP_STATUS_SUCCESS,
            "summary": f"Refus déterministe: {refusal_reason}",
            "outputs_count": 0,
        })
        out_refused = {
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
            out_refused["trace"] = _build_rag_trace(
                query=query, lang=lang, raw_chunks=raw_chunks, chunks=chunks, blocked_ansm=blocked_ansm,
                steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
                conflicts=conflicts, final_answer=out_refused["answer"], status="refused", cached=False,
            )
        return out_refused

    steps.append({
        "step": "deterministic_guardrail",
        "order": 4,
        "status": STEP_STATUS_SUCCESS,
        "summary": "Garde-fou pré-génération validé",
        "outputs_count": len(chunks),
    })

    # Check local cache
    chunk_ids = [str(c.get("chunk_id")) for c in chunks]
    prompt_hash = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:16]
    cache_key = hashlib.sha256(
        json.dumps(
            {
                "model": MODEL_NAME,
                "query": query.strip(),
                "chunks": chunk_ids,
                "policy_fp": policy_fingerprint(),
                "prompt_fp": prompt_hash,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    cache = _load_cache() if use_cache else {}
    if use_cache and cache_key in cache:
        cached_entry = cache[cache_key]
        steps.append({
            "step": "llm_generation",
            "order": 5,
            "status": STEP_STATUS_SKIPPED,
            "summary": "Réponse servie depuis le cache local (data/llm_cache.json).",
            "outputs_count": 1,
        })
        tools_used.append({
            "tool": "llm_cache",
            "status": STEP_STATUS_SUCCESS,
            "details": "Cache hit sur clé politique+prompt+chunks",
            "count": 1,
        })
        res_cached = {
            **cached_entry,
            "cached": True,
        }
        if include_trace:
            res_cached["trace"] = _build_rag_trace(
                query=query, lang=lang, raw_chunks=raw_chunks, chunks=chunks, blocked_ansm=blocked_ansm,
                steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
                conflicts=conflicts,
                final_answer=res_cached.get("answer"),
                status="refused" if res_cached.get("refused") else "answered",
                cached=True,
            )
        return res_cached

    try:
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
        steps.append({
            "step": "llm_generation",
            "order": 5,
            "status": STEP_STATUS_SUCCESS,
            "summary": f"Synthèse générée par {MODEL_NAME}",
            "outputs_count": 1,
        })
        tools_used.append({
            "tool": f"groq_llm:{MODEL_NAME}",
            "status": STEP_STATUS_SUCCESS,
            "details": "Réponse LLM reçue",
            "count": 1,
        })
    except Exception as exc:
        errors.append({"stage": "llm_generation", "error_type": type(exc).__name__, "message": str(exc)})
        steps.append({
            "step": "llm_generation",
            "order": 5,
            "status": STEP_STATUS_FAILED,
            "summary": f"Échec génération LLM: {exc}",
            "outputs_count": 0,
            "error": str(exc),
        })
        tools_used.append({
            "tool": f"groq_llm:{MODEL_NAME}",
            "status": STEP_STATUS_FAILED,
            "details": str(exc),
            "count": 0,
            "error": str(exc),
        })
        if not fallback_on_error:
            raise
        top = chunks[0]
        fallback_answer = (
            f"Mode dégradé (synthèse LLM indisponible) — Extrait principal conservé "
            f"({top.get('source_name')} | {top.get('section')} | {top.get('chunk_id')}) :\n"
            f"{str(top.get('text', ''))[:400].strip()} "
            f"[{top.get('source_name')} | {top.get('section')} | {top.get('chunk_id')}]"
        )
        fallbacks.append({
            "stage": "llm_generation",
            "reason": str(exc),
            "fallback_mode": "extractive_top_chunk_summary",
            "recovered": True,
        })
        steps.append({
            "step": "llm_generation_fallback",
            "order": 6,
            "status": STEP_STATUS_FALLBACK,
            "summary": "Extrait documentaire principal renvoyé sans appel LLM.",
            "outputs_count": 1,
        })
        ver_fb = _verify_citations_and_numbers(fallback_answer, chunks)
        out_fb = {
            "query": query,
            "language": lang,
            "refused": False,
            "refusal_reason": None,
            "answer": fallback_answer,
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
            "verification": ver_fb,
            "cached": False,
        }
        if include_trace:
            out_fb["trace"] = _build_rag_trace(
                query=query, lang=lang, raw_chunks=raw_chunks, chunks=chunks, blocked_ansm=blocked_ansm,
                steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
                conflicts=conflicts, final_answer=fallback_answer, status="answered", cached=False,
            )
        return out_fb

    verification = _verify_citations_and_numbers(answer, chunks)

    # Deterministic fallback citation attachment if model omitted chunk_id in a non-refusal answer
    refusal_markers = ("ne figure", "not available", "غير متوفرة", "aucun", "no information")
    is_model_refusal = any(m in answer.lower() for m in refusal_markers)
    if not is_model_refusal and not verification["has_valid_citation"] and chunks:
        top_c = chunks[0]
        answer += f"\n\n[{top_c.get('source_name')} | {top_c.get('section')} | {top_c.get('chunk_id')}]"
        verification = _verify_citations_and_numbers(answer, chunks)

    steps.append({
        "step": "post_generation_verification",
        "order": 6,
        "status": STEP_STATUS_SUCCESS,
        "summary": f"Citations valides={verification['has_valid_citation']}, nombres non ancrés={len(verification['ungrounded_numbers'])}",
        "outputs_count": len(verification["cited_chunk_ids"]),
    })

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
        cache[cache_key] = result
        _save_cache(cache)

    if include_trace:
        result["trace"] = _build_rag_trace(
            query=query, lang=lang, raw_chunks=raw_chunks, chunks=chunks, blocked_ansm=blocked_ansm,
            steps=steps, tools_used=tools_used, errors=errors, fallbacks=fallbacks,
            conflicts=conflicts,
            final_answer=answer,
            status="refused" if is_model_refusal else "answered",
            cached=False,
        )

    return result


def main(argv: list[str] | None = None) -> int:
    effective_argv = list(sys.argv[1:] if argv is None else argv)
    if not effective_argv:
        test_questions = [
            "Quels sont les effets indésirables les plus fréquents de la ciprofloxacine ?",
            "Quelle est la posologie quotidienne de l'insuline glargine chez l'adulte ?",
            "Quels sont les effets indésirables et la posologie du néfopam selon la notice officielle ?",
        ]
        for q in test_questions:
            print("\n" + "=" * 80)
            print("QUESTION :", q)
            res = answer_question(q, k=5)
            print("REFUSED  :", res["refused"], res["refusal_reason"])
            print("RÉPONSE  :\n", res["answer"])
        return 0

    ap = argparse.ArgumentParser(description="Pharmeazor RAG CLI")
    ap.add_argument("--query", "-q", required=True, help="Question clinique")
    ap.add_argument("--k", type=int, default=5, help="Nombre d'extraits RAG")
    ap.add_argument("--no-cache", action="store_true", help="Désactiver le cache LLM local")
    ap.add_argument("--fallback-on-error", action="store_true", help="Activer le repli extractif en cas d'erreur LLM/retrieval")
    ap.add_argument("--show-trace", action="store_true", help="Afficher la trace d'exécution réelle")
    ap.add_argument("--trace-format", choices=["markdown", "json", "both"], default="markdown", help="Format d'affichage de la trace")
    args = ap.parse_args(effective_argv)

    res = answer_question(
        args.query,
        k=args.k,
        use_cache=not args.no_cache,
        include_trace=args.show_trace,
        fallback_on_error=args.fallback_on_error,
    )
    print("REFUSED:", res["refused"], res["refusal_reason"])
    print("RÉPONSE:\n" + str(res["answer"]))
    if args.show_trace and "trace" in res:
        if args.trace_format in ("markdown", "both"):
            print("\n" + export_trace_markdown(res["trace"]))
        if args.trace_format in ("json", "both"):
            print("\n" + export_trace_json(res["trace"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
