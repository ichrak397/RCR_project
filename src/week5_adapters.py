"""
week5_adapters.py
Dynamic integration adapters for Pharmeazor Week 5 (P5):
  - P1: src/citation_conflict_manager.py (citations verification, version & ANSM conflict resolution)
  - P3: src/trace_exporter.py (structured trace & Markdown/--show-trace export)
  - P4: src/tools_clinical.py (max daily dose, Cockcroft-Gault renal clearance, OpenFDA Drug Label)
  - P3: src/rules_engine.py (symbolic rules engine)

Golden Rule (§0.3):
  - Dynamically imports teammate modules when merged on `main` without duplicating their code.
  - When a module is not yet merged, explicitly reports `module_unavailable` / `unavailable`
    in `tools_used` and `trace` rather than faking results.
"""

from __future__ import annotations

import importlib
import inspect
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

from src.graph_engine import LEVEL_RANK

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ANSM_ENTRIES_PATH = ROOT / "data" / "records" / "ansm_entries.jsonl"

_CORPUS_INDEX: dict[str, dict] | None = None


def _try_import(module_name: str):
    """Dynamically try importing an optional teammate module without caching failures."""
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def get_integration_status() -> dict[str, str]:
    """Report real availability of teammate Week 4/5 modules on the current branch."""
    return {
        "P1_citation_conflict_manager": "loaded" if _try_import("src.citation_conflict_manager") else "module_unavailable",
        "P3_rules_engine": "loaded" if _try_import("src.rules_engine") else "module_unavailable",
        "P3_trace_exporter": "loaded" if _try_import("src.trace_exporter") else "module_unavailable",
        "P4_tools_clinical": "loaded" if _try_import("src.tools_clinical") else "module_unavailable",
    }


def _strip_accents_low(text: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFKD", str(text).lower())
        if not unicodedata.combining(c)
    )
    s = s.replace("\u00b5", "u").replace("\u03bc", "u")
    return re.sub(r"\s+", " ", s).strip()


def _load_corpus_index() -> dict[str, dict]:
    """Lazy-load all valid chunk metadata from chunks.jsonl + ansm_entries.jsonl."""
    global _CORPUS_INDEX
    if _CORPUS_INDEX is not None:
        return _CORPUS_INDEX
    idx: dict[str, dict] = {}
    for path in (CHUNKS_PATH, ANSM_ENTRIES_PATH):
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                cid = str(obj.get("chunk_id") or "")
                if cid:
                    idx[cid] = obj
    _CORPUS_INDEX = idx
    return _CORPUS_INDEX


def _canonical_section(section: str) -> str:
    s = _strip_accents_low(section)
    if "4.3" in s or "contre" in s or "contraindication" in s:
        return "contre_indications"
    if "4.1" in s or "indication" in s:
        return "indications"
    if "4.2" in s or "posolog" in s or "dosage" in s:
        return "posologie"
    if "4.5" in s or "interaction" in s:
        return "interactions"
    if "4.6" in s or "grossesse" in s or "pregnan" in s:
        return "grossesse"
    if "4.8" in s or "effets" in s or "adverse" in s:
        return "effets_indesirables"
    if "4.4" in s or "mises en garde" in s or "warning" in s:
        return "mises_en_garde"
    return s or "autre"


def _parse_version_key(vdate: str) -> tuple[int, int, int]:
    """Convert YYYY-MM-DD / YYYY-MM / YYYY strings into sortable date tuples."""
    s = str(vdate or "").strip()
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", s)
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1))


def _format_citation(raw: dict) -> dict:
    excerpt = str(raw.get("excerpt") or raw.get("citation") or raw.get("text") or "")[:280].strip()
    return {
        "chunk_id": str(raw.get("chunk_id") or ""),
        "source": str(raw.get("source") or raw.get("source_name") or ""),
        "tier": int(raw.get("tier") or 3),
        "version_date": str(raw.get("version_date") or raw.get("collected") or ""),
        "excerpt": excerpt,
        "citation": excerpt,  # Backward compatibility for Semaine 4 tests
    }


def collect_alternate_version_chunks(rag_chunks: list[dict], max_extra: int = 3) -> list[dict]:
    """
    When a query compares document versions, scan the corpus index for alternate
    clinical chunks matching the same (drug, canonical_section) with distinct version_date.
    """
    corpus_idx = _load_corpus_index()
    seen_cids = {str(c.get("chunk_id") or "") for c in rag_chunks}
    target_keys: list[tuple[str, str, str]] = []
    for c in rag_chunks[:4]:
        d_norm = _strip_accents_low(str(c.get("drug") or ""))
        s_norm = _canonical_section(str(c.get("section") or ""))
        vdate = str(c.get("version_date") or "").strip()
        if d_norm and s_norm and int(c.get("tier") or 3) != 2:
            target_keys.append((d_norm, s_norm, vdate))

    extras: list[dict] = []
    seen_dates_per_key: dict[tuple[str, str], set[str]] = {}
    for d_norm, s_norm, vd in target_keys:
        if vd:
            seen_dates_per_key.setdefault((d_norm, s_norm), set()).add(vd)

    for cid, ch in corpus_idx.items():
        if len(extras) >= max_extra:
            break
        if cid in seen_cids or int(ch.get("tier") or 3) == 2:
            continue
        d_norm = _strip_accents_low(str(ch.get("drug") or ""))
        s_norm = _canonical_section(str(ch.get("section") or ""))
        vd = str(ch.get("version_date") or "").strip()
        if (d_norm, s_norm) in seen_dates_per_key and vd and vd not in seen_dates_per_key[(d_norm, s_norm)]:
            seen_dates_per_key[(d_norm, s_norm)].add(vd)
            seen_cids.add(cid)
            extras.append({**ch, "score": 0.0})
    return extras


def verify_citations_and_conflicts(
    symbolic_findings: list[dict],
    rag_chunks: list[dict],
    extra_chunks: list[dict] | None = None,
    graph=None,
) -> tuple[list[dict], list[dict], str]:
    """
    Verify all citations strictly against the corpus/extra_chunks and detect/resolve
    both ANSM interaction severity conflicts and document version conflicts.

    Delegates to P1 `src/citation_conflict_manager.py` if merged, otherwise uses
    deterministic fallback.
    """
    p1 = _try_import("src.citation_conflict_manager")
    corpus_idx = _load_corpus_index()
    extra_map = {str(c.get("chunk_id")): c for c in (extra_chunks or []) if c.get("chunk_id")}

    # Collect raw candidate citations in priority order: symbolic evidence, extra_chunks, rag_chunks
    candidates: list[dict] = []
    seen_cids: set[str] = set()
    for f in symbolic_findings:
        for ev in f.get("evidence", []):
            cid = str(ev.get("chunk_id") or "")
            if cid and cid not in seen_cids:
                seen_cids.add(cid)
                candidates.append(ev)
    for c in (extra_chunks or []) + rag_chunks:
        cid = str(c.get("chunk_id") or "")
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            candidates.append(c)

    if p1 is not None and hasattr(p1, "verify_citations") and hasattr(p1, "resolve_conflicts"):
        verified_cits = p1.verify_citations(candidates, corpus_idx, extra_map)
        conflicts = p1.resolve_conflicts(symbolic_findings, rag_chunks + list(extra_chunks or []), graph=graph)
        return verified_cits, conflicts, "loaded (P1)"

    # Deterministic adapter fallback: keep ONLY citations whose chunk_id exists in corpus or extra_chunks
    verified_cits: list[dict] = []
    for raw in candidates:
        cid = str(raw.get("chunk_id") or "")
        if cid in corpus_idx or cid in extra_map:
            base = dict(corpus_idx.get(cid) or extra_map.get(cid) or {})
            merged = {**base, **raw}
            verified_cits.append(_format_citation(merged))

    conflicts: list[dict] = []

    # 1. ANSM severity conflicts across symbolic findings (or G.graph["interaction_conflicts"])
    ansm_findings = [f for f in symbolic_findings if f.get("niveau_ansm")]
    distinct_levels = []
    for f in ansm_findings:
        lvl = str(f["niveau_ansm"])
        if lvl not in distinct_levels:
            distinct_levels.append(lvl)
    if len(distinct_levels) >= 2:
        ranked = sorted(distinct_levels, key=lambda l: LEVEL_RANK.get(l, 99))
        winner_lvl = ranked[0] if all(l in LEVEL_RANK for l in distinct_levels) else None
        sources_comp = [
            {
                "niveau_ansm": f.get("niveau_ansm"),
                "rule": f.get("rule"),
                "path": f.get("path", []),
                "evidence": [ev.get("chunk_id") for ev in f.get("evidence", [])[:2]],
            }
            for f in ansm_findings
        ]
        conflicts.append({
            "type": "ansm_interaction_level_conflict",
            "sources_compared": sources_comp,
            "resolution_rule": (
                "ansm_strict_hierarchy (contre_indication > association_deconseillee > "
                "precaution_emploi > a_prendre_en_compte)"
                if winner_lvl else "unresolved_conflict_manual_review"
            ),
            "winner": winner_lvl,
            "details": (
                f"Niveaux ANSM concurrents détectés ({', '.join(ranked)}) — "
                f"niveau retenu par hiérarchie stricte : {winner_lvl}; preuves des deux côtés conservées."
                if winner_lvl else "Conflit ANSM impossible à trancher automatiquement."
            ),
        })

    # 2. Document version conflicts across (rag_chunks + extra_chunks)
    all_doc_chunks = list(extra_chunks or []) + list(rag_chunks or [])
    by_drug_sec: dict[tuple[str, str], list[dict]] = {}
    for ch in all_doc_chunks:
        drug_k = _strip_accents_low(str(ch.get("drug") or ""))
        sec_k = _canonical_section(str(ch.get("section") or ""))
        if drug_k:
            by_drug_sec.setdefault((drug_k, sec_k), []).append(ch)

    for (drug_k, sec_k), group in by_drug_sec.items():
        by_cid: dict[str, dict] = {}
        for c in group:
            cid = str(c.get("chunk_id") or "")
            if cid and cid not in by_cid:
                by_cid[cid] = c
        unique_chunks = list(by_cid.values())
        dates = {str(c.get("version_date") or "").strip() for c in unique_chunks if str(c.get("version_date") or "").strip()}
        if len(dates) >= 2:
            ordered = sorted(
                unique_chunks,
                key=lambda c: (_parse_version_key(c.get("version_date", "")), -int(c.get("tier") or 9)),
                reverse=True,
            )
            winner_c = ordered[0]
            conflicts.append({
                "type": "document_version_conflict",
                "sources_compared": [
                    {
                        "chunk_id": c.get("chunk_id"),
                        "source": c.get("source_name") or c.get("source"),
                        "tier": int(c.get("tier") or 3),
                        "version_date": str(c.get("version_date") or ""),
                        "section": c.get("section"),
                    }
                    for c in ordered
                ],
                "resolution_rule": "latest_version_date_priority (history_preserved)",
                "winner": {
                    "chunk_id": winner_c.get("chunk_id"),
                    "source": winner_c.get("source_name") or winner_c.get("source"),
                    "version_date": str(winner_c.get("version_date") or ""),
                },
                "details": (
                    f"Plusieurs versions détectées pour ({drug_k} / {sec_k}) : "
                    f"priorité à `{winner_c.get('chunk_id')}` ({winner_c.get('version_date')}), "
                    "historique antérieur conservé."
                ),
            })

    return verified_cits, conflicts, "adapter_fallback (P1 non mergé)"


def _parse_clinical_tool_requests(query: str, mentions: list[dict], drug_ids: list[str]) -> list[tuple[str, dict]]:
    """Detect whether the query explicitly calls for a P4 clinical tool and extract its inputs."""
    q_low = _strip_accents_low(query)
    requests: list[tuple[str, dict]] = []

    # 1. Cockcroft-Gault renal clearance calculator
    if any(k in q_low for k in ("cockcroft", "clairance", "dfg", "creatinine")):
        m_age = re.search(r"(\d{1,3})\s*ans?\b", q_low)
        m_wt = re.search(r"(\d{2,3}(?:[.,]\d+)?)\s*kg\b", q_low)
        m_cr = re.search(r"(\d+(?:[.,]\d+)?)\s*(umol/l|µmol/l|micromol/l|mg/dl|mg/l)\b", q_low)
        sex = "F" if any(w in q_low.split() for w in ("femme", "patiente", "female", "f")) else "M"
        requests.append((
            "cockcroft_gault",
            {
                "age": int(m_age.group(1)) if m_age else None,
                "weight_kg": float(m_wt.group(1).replace(",", ".")) if m_wt else None,
                "creatinine": float(m_cr.group(1).replace(",", ".")) if m_cr else None,
                "creatinine_unit": m_cr.group(2) if m_cr else None,
                "sex": sex,
                "drugs": drug_ids,
            },
        ))

    # 2. Max daily dose verifier
    dose_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(g|mg)\s*(?:/\s*j|par\s+jour|/jour|quotidien)", q_low)
    if dose_match or any(k in q_low for k in ("dose maximale", "dose quotidienne", "surdosage", "cumul")):
        dose_mg = None
        if dose_match:
            val = float(dose_match.group(1).replace(",", "."))
            dose_mg = val * 1000.0 if dose_match.group(2) == "g" else val
        requests.append((
            "check_max_daily_dose",
            {
                "drugs": drug_ids,
                "mentions": [m.get("surface") for m in mentions],
                "proposed_daily_dose_mg": dose_mg,
            },
        ))

    # 3. OpenFDA Drug Label API lookup
    if any(k in q_low for k in ("openfda", "fda", "effective_time", "boxed_warning")):
        requests.append((
            "query_openfda",
            {
                "drugs": drug_ids,
                "mentions": [m.get("canonical_dci") or m.get("surface") for m in mentions],
                "query": query,
            },
        ))

    return requests


def detect_and_run_clinical_tools(
    query: str,
    mentions: list[dict],
    drug_ids: list[str],
) -> list[dict]:
    """
    Execute P4 `src/tools_clinical.py` tools when present; if P4 is not merged on `main`,
    honestly return `status: "unavailable"` with `module_unavailable` detail (no simulated results).
    """
    tool_requests = _parse_clinical_tool_requests(query, mentions, drug_ids)
    if not tool_requests:
        return []

    p4 = _try_import("src.tools_clinical")
    tools_used: list[dict] = []

    for tool_name, tool_input in tool_requests:
        t0 = time.perf_counter()
        if p4 is None:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tools_used.append({
                "tool_name": tool_name,
                "input": tool_input,
                "output": {
                    "status": "module_unavailable",
                    "detail": "Module P4 src/tools_clinical.py non encore mergé sur main.",
                },
                "status": "unavailable",
                "latency_ms": latency_ms,
            })
            continue

        try:
            if hasattr(p4, "run_tool"):
                raw_out = p4.run_tool(tool_name, tool_input)
            elif hasattr(p4, tool_name):
                fn = getattr(p4, tool_name)
                raw_out = fn(**tool_input) if isinstance(tool_input, dict) else fn(tool_input)
            else:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                tools_used.append({
                    "tool_name": tool_name,
                    "input": tool_input,
                    "output": {"status": "module_unavailable", "detail": f"Fonction {tool_name} absente de tools_clinical.py"},
                    "status": "unavailable",
                    "latency_ms": latency_ms,
                })
                continue

            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if isinstance(raw_out, dict):
                st = str(raw_out.get("status") or ("cache" if raw_out.get("from_cache") else "ok"))
                out_payload = raw_out
            else:
                st = "ok"
                out_payload = {"result": raw_out}
            tools_used.append({
                "tool_name": tool_name,
                "input": tool_input,
                "output": out_payload,
                "status": st,
                "latency_ms": latency_ms,
            })
        except (TimeoutError, ConnectionError, OSError) as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tools_used.append({
                "tool_name": tool_name,
                "input": tool_input,
                "output": {"error": str(exc), "fallback": "local_corpus_only"},
                "status": "offline_fallback",
                "latency_ms": latency_ms,
            })
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tools_used.append({
                "tool_name": tool_name,
                "input": tool_input,
                "output": {"error": str(exc)},
                "status": "error",
                "latency_ms": latency_ms,
            })

    return tools_used


_P3_STATUS_MAP = {
    "success": "success",
    "failed": "failed",
    "skipped": "skipped",
    "fallback": "fallback",
    "ok": "success",
    "warning": "success",
    "cache": "success",
    "live": "success",
    "loaded": "success",
    "none": "success",
    "empty": "success",
    "ambiguous": "success",
    "no_conclusion": "success",
    "stopped": "skipped",
    "refused": "skipped",
    "unavailable": "skipped",
    "module_unavailable": "skipped",
    "offline_fallback": "fallback",
    "error": "failed",
}


def _to_p3_status(raw_status: Any) -> str:
    s = str(raw_status or "").strip().lower()
    return _P3_STATUS_MAP.get(s, "success")


def build_trace(
    mentions: list[dict],
    rag_chunks: list[dict],
    symbolic_findings: list[dict],
    tools_used: list[dict],
    steps: list[dict],
    ambiguous: dict | None = None,
    *,
    conflicts: list[dict] | None = None,
    final_answer: str | None = None,
    status: str | None = None,
    errors: list[dict] | None = None,
    fallbacks: list[dict] | None = None,
    metadata: dict | None = None,
    pipeline_tools: list[dict] | None = None,
) -> dict[str, Any]:
    """
    Build the exact Week 5 execution trace (delegating to P3 `src/trace_exporter.py`
    with keyword-only arguments when loaded, or deterministic structured adapter).
    """
    p3 = _try_import("src.trace_exporter")

    entities_resolved = [
        {
            "surface": m.get("surface"),
            "canonical_dci": m.get("canonical_dci"),
            "dci_fr": m.get("canonical_dci"),
            "canonical_id": m.get("canonical_id"),
            "status": m.get("status"),
            "match_type": m.get("match_type"),
        }
        for m in mentions
    ]
    if ambiguous is not None:
        entities_resolved.append({
            "surface": ambiguous.get("query") or ambiguous.get("surface"),
            "canonical_dci": None,
            "canonical_id": None,
            "status": "ambiguous",
            "candidates": [c.get("dci") for c in ambiguous.get("candidates", [])],
        })

    if p3 is not None and hasattr(p3, "normalize_retrieved_document"):
        docs_retrieved = [p3.normalize_retrieved_document(c) for c in rag_chunks]
    else:
        docs_retrieved = []
        for c in rag_chunks:
            raw_v = c.get("version_date")
            raw_sc = c.get("score") if c.get("score") is not None else c.get("rrf_score")
            docs_retrieved.append({
                "chunk_id": c.get("chunk_id"),
                "source": c.get("source_name") or c.get("source"),
                "tier": c.get("tier"),
                "version_date": str(raw_v).strip() if raw_v not in (None, "") else None,
                "section": c.get("section"),
                "score": round(float(raw_sc), 4) if raw_sc is not None else None,
            })

    if p3 is not None and hasattr(p3, "normalize_graph_path_from_finding"):
        graph_paths = [
            gp for f in symbolic_findings
            for gp in [p3.normalize_graph_path_from_finding(f)]
            if gp is not None
        ]
    else:
        graph_paths = [
            {
                "rule": f.get("rule"),
                "path": list(f.get("path", [])),
                "relations": [f["path"][i] for i in range(1, len(f.get("path", [])), 2)],
                "niveau_ansm": f.get("niveau_ansm"),
            }
            for f in symbolic_findings
            if f.get("path")
        ]

    rules_triggered = []
    for f in symbolic_findings:
        r = f.get("rule")
        if not r:
            continue
        rules_triggered.append({
            "rule": r,
            "conclusion": f.get("conclusion"),
            "niveau_ansm": f.get("niveau_ansm"),
            "evidence_chunk_ids": [
                str(ev.get("chunk_id"))
                for ev in (f.get("evidence") or [])
                if isinstance(ev, dict) and ev.get("chunk_id")
            ],
        })

    trace_tools: list[dict[str, Any]] = []
    for pt in (pipeline_tools or []):
        tname = pt.get("tool") or pt.get("tool_name") or pt.get("name")
        entry = {
            "tool": tname,
            "status": _to_p3_status(pt.get("status")),
        }
        if pt.get("details") is not None:
            entry["details"] = pt.get("details")
        if pt.get("count") is not None:
            entry["count"] = pt.get("count")
        trace_tools.append(entry)

    seen_tools = {t.get("tool") for t in trace_tools if t.get("tool")}
    for ct in (tools_used or []):
        tname = ct.get("tool") or ct.get("tool_name") or ct.get("name")
        if not tname or tname in seen_tools:
            continue
        seen_tools.add(tname)
        raw_st = str(ct.get("status") or "ok")
        trace_tools.append({
            "tool": tname,
            "status": _to_p3_status(raw_st),
            "details": f"raw_status={raw_st}",
        })

    norm_steps: list[dict[str, Any]] = []
    for idx, st in enumerate(steps or [], start=1):
        norm_st = {
            "step": st.get("step") or st.get("name"),
            "order": st.get("order") if st.get("order") is not None else idx,
            "status": _to_p3_status(st.get("status")),
            "summary": st.get("summary") if st.get("summary") is not None else st.get("detail", ""),
        }
        norm_steps.append(norm_st)

    meta = dict(metadata or {})
    meta.setdefault("integration_status", get_integration_status())

    if p3 is not None and hasattr(p3, "build_trace"):
        try:
            sig = inspect.signature(p3.build_trace)
            accepts_kwargs_only = any(
                p.kind == inspect.Parameter.KEYWORD_ONLY
                for p in sig.parameters.values()
            )
        except (TypeError, ValueError):
            accepts_kwargs_only = False

        if accepts_kwargs_only:
            return p3.build_trace(
                entities_resolved=entities_resolved,
                documents_retrieved=docs_retrieved,
                graph_paths=graph_paths,
                rules_triggered=rules_triggered,
                tools_used=trace_tools,
                steps=norm_steps,
                conflicts=list(conflicts or []),
                final_answer=final_answer,
                status=status,
                errors=list(errors or []),
                fallbacks=list(fallbacks or []),
                metadata=meta,
            )

        trace_obj = {
            "entities_resolved": entities_resolved,
            "documents_retrieved": docs_retrieved,
            "graph_paths": graph_paths,
            "rules_triggered": rules_triggered,
            "tools_used": trace_tools,
            "steps": norm_steps,
            "conflicts": list(conflicts or []),
            "final_answer": final_answer,
            "status": status,
            "errors": list(errors or []),
            "fallbacks": list(fallbacks or []),
            "metadata": meta,
            "integration_status": meta["integration_status"],
        }
        return p3.build_trace(trace_obj)

    return {
        "entities_resolved": entities_resolved,
        "documents_retrieved": docs_retrieved,
        "graph_paths": graph_paths,
        "rules_triggered": rules_triggered,
        "tools_used": trace_tools,
        "steps": norm_steps,
        "conflicts": list(conflicts or []),
        "final_answer": final_answer,
        "status": status,
        "errors": list(errors or []),
        "fallbacks": list(fallbacks or []),
        "metadata": meta,
        "integration_status": meta["integration_status"],
    }


def format_trace_json(result: dict) -> str:
    """Render canonical trace JSON via P3 `export_trace_json` when present."""
    trace_payload = result.get("trace", result) if isinstance(result, dict) else result
    p3 = _try_import("src.trace_exporter")
    if p3 is not None and hasattr(p3, "export_trace_json"):
        return p3.export_trace_json(trace_payload)
    return json.dumps(trace_payload, ensure_ascii=False, indent=2)


def format_trace_markdown(result: dict) -> str:
    """Render trace + citations + conflicts + tools cleanly for CLI `--show-trace`."""
    p3 = _try_import("src.trace_exporter")
    if p3 is not None:
        if hasattr(p3, "format_trace_markdown"):
            return p3.format_trace_markdown(result)
        if hasattr(p3, "export_trace_markdown"):
            trace_payload = result.get("trace", result) if isinstance(result, dict) else result
            return p3.export_trace_markdown(trace_payload)

    tr = result.get("trace", {})
    lines = [
        "### Trace d'exécution Pharmeazor (Semaine 5)",
        f"- **Statut :** `{result.get('status')}`",
        f"- **Intégration modules :** `{json.dumps(tr.get('metadata', {}).get('integration_status', tr.get('integration_status', {})), ensure_ascii=False)}`",
        f"- **Entités résolues ({len(tr.get('entities_resolved', []))}) :** `{json.dumps(tr.get('entities_resolved', []), ensure_ascii=False)}`",
        f"- **Documents récupérés ({len(tr.get('documents_retrieved', []))}) :** {[d.get('chunk_id') for d in tr.get('documents_retrieved', [])]}",
        f"- **Chemins graphe ({len(tr.get('graph_paths', []))}) :** `{json.dumps(tr.get('graph_paths', []), ensure_ascii=False)}`",
        f"- **Règles déclenchées :** `{[r.get('rule') if isinstance(r, dict) else r for r in tr.get('rules_triggered', [])]}`",
        f"- **Outils cliniques (`tools_used`) :** `{json.dumps(result.get('tools_used', []), ensure_ascii=False)}`",
        f"- **Conflits & Versions (`conflicts`) :** `{json.dumps(result.get('conflicts', []), ensure_ascii=False)}`",
        f"- **Citations vérifiées ({len(result.get('citations', []))}) :** {[c.get('chunk_id') for c in result.get('citations', [])]}",
        "- **Étapes exécutées :**",
    ]
    for st in tr.get("steps", []):
        lines.append(f"  - `{st.get('step')}` [{st.get('status')}] : {st.get('summary') or st.get('detail')}")
    return "\n".join(lines)
