"""
trace_exporter.py
Week 5 (P3) Explainability, Structured Trace Export, Markdown Rendering,
and Trace Completeness Auditing for Pharmeazor.

Provides:
- Canonical structured trace schema builder (never fabricates missing fields)
- Safe JSON and readable 9-section Markdown exporters
- Trace completeness audit validator distinguishing:
  - complete valid trace (PASS)
  - valid empty result (PASS)
  - missing information (FAIL)
  - unexpected empty result (FAIL)
  - failed execution stage (FAIL, honestly recorded)
  - inconsistent / misleading trace (FAIL)
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any, Iterable

TRACE_SCHEMA_VERSION = "p3_week5_trace_v1"

REQUIRED_TRACE_FIELDS: tuple[str, ...] = (
    "entities_resolved",
    "documents_retrieved",
    "graph_paths",
    "rules_triggered",
    "tools_used",
    "steps",
)

STEP_STATUS_SUCCESS = "success"
STEP_STATUS_FAILED = "failed"
STEP_STATUS_SKIPPED = "skipped"
STEP_STATUS_FALLBACK = "fallback"
VALID_STEP_STATUSES = {
    STEP_STATUS_SUCCESS,
    STEP_STATUS_FAILED,
    STEP_STATUS_SKIPPED,
    STEP_STATUS_FALLBACK,
}

KNOWN_GRAPH_RELATIONS = {
    "CONTIENT",
    "MEMBRE_DE",
    "INTERAGIT_AVEC",
    "EQUIVALENT_DE",
    "TRAITE",
    "CONTRE_INDIQUE_DANS",
}

_PREDICATE_CANONICAL_MAP = {
    "CONTIENT_INV": "CONTIENT",
    "MEMBRE_DE_INV": "MEMBRE_DE",
}


def _safe_str(val: Any, default: str = "Non disponible") -> str:
    if val is None:
        return default
    try:
        s = str(val)
        return s if s != "" else default
    except Exception as exc:
        return f"[UNRENDERABLE: {type(exc).__name__}]"


def _sanitize_json_value(val: Any, _seen: set[int] | None = None) -> Any:
    if _seen is None:
        _seen = set()

    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, Path):
        return str(val)
    if isinstance(val, BaseException):
        return {"error_type": type(val).__name__, "message": _safe_str(val, "")}

    obj_id = id(val)
    if isinstance(val, (dict, list, tuple, set)):
        if obj_id in _seen:
            return "[CIRCULAR_REFERENCE]"
        next_seen = _seen | {obj_id}
        if isinstance(val, dict):
            out: dict[str, Any] = {}
            for k, v in val.items():
                sk = _safe_str(k, "")
                out[sk] = _sanitize_json_value(v, next_seen)
            return out
        if isinstance(val, set):
            return [_sanitize_json_value(x, next_seen) for x in sorted(val, key=lambda i: _safe_str(i, ""))]
        return [_sanitize_json_value(x, next_seen) for x in val]

    try:
        json.dumps(val)
        return val
    except Exception:
        return _safe_str(val, f"<{type(val).__name__}>")


def extract_edges_from_path(path: Any) -> list[dict[str, str]]:
    """Extract real edges from an alternating node/predicate list [u, rel, v, ...]."""
    if not isinstance(path, list) or len(path) < 3 or len(path) % 2 == 0:
        return []
    edges: list[dict[str, str]] = []
    for i in range(1, len(path), 2):
        u = path[i - 1]
        raw_rel = path[i]
        v = path[i + 1]
        if not all(isinstance(x, str) and x.strip() for x in (u, raw_rel, v)):
            return []
        raw_rel_s = raw_rel.strip()
        canon_rel = _PREDICATE_CANONICAL_MAP.get(raw_rel_s, raw_rel_s)
        edges.append({
            "from": u.strip(),
            "relation": raw_rel_s,
            "canonical_relation": canon_rel,
            "to": v.strip(),
        })
    return edges


def normalize_retrieved_document(doc: dict[str, Any]) -> dict[str, Any]:
    """Preserve real retrieved document metadata without inventing missing fields."""
    if not isinstance(doc, dict):
        return {"chunk_id": None, "source": None, "version_date": None, "score": None}

    raw_cid = doc.get("chunk_id")
    chunk_id = str(raw_cid).strip() if isinstance(raw_cid, str) and raw_cid.strip() else None

    raw_src = doc.get("source") if doc.get("source") is not None else doc.get("source_name")
    source = str(raw_src).strip() if isinstance(raw_src, str) and raw_src.strip() else None

    raw_vdate = doc.get("version_date")
    version_date = str(raw_vdate).strip() if raw_vdate not in (None, "") else None

    raw_score = doc.get("score") if doc.get("score") is not None else doc.get("rrf_score")
    score = None
    if raw_score is not None:
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            score = None

    out: dict[str, Any] = {
        "chunk_id": chunk_id,
        "source": source,
        "version_date": version_date,
        "score": score,
    }
    for opt_k in ("tier", "section", "drug", "bm25_score", "semantic_score", "bm25_rank", "semantic_rank"):
        if doc.get(opt_k) is not None:
            out[opt_k] = _sanitize_json_value(doc[opt_k])
    return out


def normalize_graph_path_from_finding(finding: dict[str, Any]) -> dict[str, Any] | None:
    """Convert a real symbolic finding into a structured graph_path entry if path exists."""
    path = finding.get("path")
    edges = extract_edges_from_path(path)
    if not edges:
        return None
    canon_rels: list[str] = []
    for e in edges:
        if e["canonical_relation"] not in canon_rels:
            canon_rels.append(e["canonical_relation"])
    ev_cids = [
        str(ev.get("chunk_id"))
        for ev in (finding.get("evidence") or [])
        if isinstance(ev, dict) and ev.get("chunk_id")
    ]
    return {
        "rule": finding.get("rule"),
        "path": list(path),
        "edges": edges,
        "relations": canon_rels,
        "niveau_ansm": finding.get("niveau_ansm"),
        "evidence_chunk_ids": ev_cids,
    }


def build_trace(
    *,
    entities_resolved: list[dict[str, Any]] | None = None,
    documents_retrieved: list[dict[str, Any]] | None = None,
    graph_paths: list[dict[str, Any]] | None = None,
    rules_triggered: list[dict[str, Any]] | None = None,
    tools_used: list[dict[str, Any]] | None = None,
    steps: list[dict[str, Any]] | None = None,
    conflicts: list[dict[str, Any]] | None = None,
    final_answer: str | None = None,
    status: str | None = None,
    errors: list[dict[str, Any]] | None = None,
    fallbacks: list[dict[str, Any]] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical trace object preserving exact execution facts."""
    meta = dict(metadata or {})
    meta.setdefault("schema_version", TRACE_SCHEMA_VERSION)
    meta.setdefault("timestamp_utc", _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    trace: dict[str, Any] = {
        "entities_resolved": list(entities_resolved or []),
        "documents_retrieved": list(documents_retrieved or []),
        "graph_paths": list(graph_paths or []),
        "rules_triggered": list(rules_triggered or []),
        "tools_used": list(tools_used or []),
        "steps": list(steps or []),
        "conflicts": list(conflicts or []),
        "final_answer": final_answer,
        "status": status if status is not None else "unknown",
        "errors": list(errors or []),
        "fallbacks": list(fallbacks or []),
        "metadata": meta,
    }
    return trace


def export_trace_json(trace: dict[str, Any], *, indent: int = 2) -> str:
    """Safely serialize trace to deterministic JSON without crashing on unexpected types."""
    try:
        sanitized = _sanitize_json_value(trace)
        return json.dumps(sanitized, ensure_ascii=False, indent=indent)
    except Exception as exc:
        fallback_payload = {
            "serialization_error": _safe_str(exc),
            "status": _safe_str((trace or {}).get("status"), "error") if isinstance(trace, dict) else "error",
            "final_answer": _safe_str((trace or {}).get("final_answer"), None) if isinstance(trace, dict) else None,
        }
        return json.dumps(fallback_payload, ensure_ascii=False, indent=indent)


def export_trace_markdown(trace: dict[str, Any]) -> str:
    """Render a readable Markdown explanation covering all 9 required audit sections."""
    if not isinstance(trace, dict):
        return "# Trace d'exécution Pharmeazor\n\n> Trace invalide (objet non dict)."

    meta = trace.get("metadata") if isinstance(trace.get("metadata"), dict) else {}
    query_txt = _safe_str(meta.get("query"), "_Non renseignée_")
    status_txt = _safe_str(trace.get("status"), "_Non renseigné_")
    lines: list[str] = [
        "# Trace d'exécution Pharmeazor (Semaine 5)",
        "",
        f"- **Requête :** {query_txt}",
        f"- **Statut d'exécution :** `{status_txt}`",
    ]
    if meta.get("pipeline"):
        lines.append(f"- **Pipeline :** `{_safe_str(meta.get('pipeline'))}`")
    if meta.get("timestamp_utc"):
        lines.append(f"- **Horodatage UTC :** `{_safe_str(meta.get('timestamp_utc'))}`")
    lines.append("")

    # 1. Resolved entities
    lines.append("## 1. Entités résolues (`entities_resolved`)")
    entities = trace.get("entities_resolved")
    if isinstance(entities, list) and entities:
        for ent in entities:
            if isinstance(ent, dict):
                eid = _safe_str(ent.get("canonical_id") or ent.get("drug_id") or ent.get("id"))
                lbl = _safe_str(ent.get("dci_fr") or ent.get("label") or ent.get("canonical_dci"))
                surf = _safe_str(ent.get("surface"), "")
                mtype = _safe_str(ent.get("match_type") or ent.get("status"), "")
                extra = f" — surface: `{surf}` ({mtype})" if surf else ""
                lines.append(f"- `{eid}` ({lbl}){extra}")
            else:
                lines.append(f"- {_safe_str(ent)}")
    else:
        lines.append("- _Aucune entité résolue._")
    lines.append("")

    # 2. Retrieved RAG documents
    lines.append("## 2. Documents RAG récupérés (`documents_retrieved`)")
    docs = trace.get("documents_retrieved")
    if isinstance(docs, list) and docs:
        for d in docs:
            if isinstance(d, dict):
                cid = _safe_str(d.get("chunk_id"), "_manquant_")
                src = _safe_str(d.get("source") or d.get("source_name"), "_manquant_")
                vdate = _safe_str(d.get("version_date"), "N/A")
                score = d.get("score")
                score_s = f"{float(score):.4f}" if isinstance(score, (int, float)) else _safe_str(score, "N/A")
                lines.append(f"- `{cid}` | source: `{src}` | version_date: `{vdate}` | score: `{score_s}`")
            else:
                lines.append(f"- {_safe_str(d)}")
    else:
        lines.append("- _Aucun document RAG récupéré._")
    lines.append("")

    # 3. Graph paths
    lines.append("## 3. Chemins de graphe (`graph_paths`)")
    gpaths = trace.get("graph_paths")
    if isinstance(gpaths, list) and gpaths:
        for gp in gpaths:
            if isinstance(gp, dict):
                path_seq = gp.get("path")
                path_str = " -> ".join(_safe_str(p) for p in path_seq) if isinstance(path_seq, list) else _safe_str(path_seq)
                rels = ", ".join(_safe_str(r) for r in (gp.get("relations") or [])) or "N/A"
                rule_s = _safe_str(gp.get("rule"), "N/A")
                lvl_s = f" | niveau_ansm: `{_safe_str(gp.get('niveau_ansm'))}`" if gp.get("niveau_ansm") else ""
                lines.append(f"- **[{rule_s}]** `{path_str}` (relations: `{rels}`{lvl_s})")
            else:
                lines.append(f"- {_safe_str(gp)}")
    else:
        lines.append("- _Aucun chemin de graphe parcouru/retenu._")
    lines.append("")

    # 4. Triggered rules
    lines.append("## 4. Règles déclenchées (`rules_triggered`)")
    rules = trace.get("rules_triggered")
    if isinstance(rules, list) and rules:
        for r in rules:
            if isinstance(r, dict):
                rname = _safe_str(r.get("rule") or r.get("rule_id"), "unknown")
                conc = _safe_str(r.get("conclusion") or r.get("decision"), "")
                lvl = f" [ANSM: `{_safe_str(r.get('niveau_ansm'))}`]" if r.get("niveau_ansm") else ""
                lines.append(f"- `{rname}`{lvl}: {conc}")
            else:
                lines.append(f"- {_safe_str(r)}")
    else:
        lines.append("- _Aucune règle symbolique déclenchée._")
    lines.append("")

    # 5. Tools and execution status
    lines.append("## 5. Outils invoqués (`tools_used`)")
    tools = trace.get("tools_used")
    if isinstance(tools, list) and tools:
        for t in tools:
            if isinstance(t, dict):
                tname = _safe_str(t.get("tool") or t.get("name"), "unknown")
                tstat = _safe_str(t.get("status"), "unknown")
                tdet = _safe_str(t.get("details"), "")
                det_s = f" — {tdet}" if tdet else ""
                lines.append(f"- `{tname}`: **`{tstat}`**{det_s}")
            else:
                lines.append(f"- {_safe_str(t)}")
    else:
        lines.append("- _Aucun outil invoqué._")
    lines.append("")

    # 6. Conflicts and resolution status
    lines.append("## 6. Conflits et blocages détectés (`conflicts`)")
    conflicts = trace.get("conflicts")
    if isinstance(conflicts, list) and conflicts:
        for c in conflicts:
            if isinstance(c, dict):
                ctype = _safe_str(c.get("type") or c.get("kind"), "conflict")
                cstat = _safe_str(c.get("resolution_status") or c.get("status"), "unresolved")
                cdesc = _safe_str(c.get("description") or c.get("reason") or c.get("pair"), "")
                lines.append(f"- `{ctype}` (**`{cstat}`**): {cdesc}")
            else:
                lines.append(f"- {_safe_str(c)}")
    else:
        lines.append("- _Aucun conflit détecté._")
    lines.append("")

    # 7. Execution steps
    lines.append("## 7. Étapes d'exécution (`steps`)")
    steps = trace.get("steps")
    if isinstance(steps, list) and steps:
        for idx, st in enumerate(steps, 1):
            if isinstance(st, dict):
                sname = _safe_str(st.get("step") or st.get("name"), f"step_{idx}")
                sstat = _safe_str(st.get("status"), "unknown")
                ssum = _safe_str(st.get("summary") or st.get("details"), "")
                lines.append(f"{idx}. `{sname}` — **`{sstat}`**{(': ' + ssum) if ssum else ''}")
            else:
                lines.append(f"{idx}. {_safe_str(st)}")
    else:
        lines.append("- _Aucune étape enregistrée._")
    lines.append("")

    # 8. Errors and fallbacks
    lines.append("## 8. Erreurs et mécanismes de repli (`errors` / `fallbacks`)")
    errors = trace.get("errors")
    fallbacks = trace.get("fallbacks")
    has_err = isinstance(errors, list) and len(errors) > 0
    has_fb = isinstance(fallbacks, list) and len(fallbacks) > 0
    if not has_err and not has_fb:
        lines.append("- _Aucune erreur ni repli activé._")
    else:
        if has_err:
            for e in errors:
                if isinstance(e, dict):
                    lines.append(f"- **Erreur [`{_safe_str(e.get('stage'))}`]:** `{_safe_str(e.get('error_type'))}` — {_safe_str(e.get('message'))}")
                else:
                    lines.append(f"- **Erreur:** {_safe_str(e)}")
        if has_fb:
            for fb in fallbacks:
                if isinstance(fb, dict):
                    lines.append(f"- **Fallback [`{_safe_str(fb.get('stage'))}`]:** `{_safe_str(fb.get('fallback_mode'))}` (raison: {_safe_str(fb.get('reason'))})")
                else:
                    lines.append(f"- **Fallback:** {_safe_str(fb)}")
    lines.append("")

    # 9. Final grounded answer
    lines.append("## 9. Réponse finale ancrée (`final_answer`)")
    ans = trace.get("final_answer")
    if isinstance(ans, str) and ans.strip():
        lines.append(ans.strip())
    elif ans is None:
        lines.append("_Réponse indisponible (`None`)._")
    else:
        lines.append(_safe_str(ans))

    return "\n".join(lines)


_EXPLICIT_TRUNCATION_MARKERS = ("[TRUNCATED]", "[truncated]", "[...]", "(truncated)", "<truncated>")


def _looks_truncated_text(val: Any, *, strict_identifier: bool = False) -> bool:
    if not isinstance(val, str):
        return False
    s = val.strip()
    if not s:
        return False
    if any(marker in s for marker in _EXPLICIT_TRUNCATION_MARKERS):
        return True
    if strict_identifier:
        return s.endswith("...") or s.endswith("…")
    return False


def validate_trace_completeness(trace: Any) -> dict[str, Any]:
    """
    Validate structural, semantic, and honesty completeness of a trace.

    Distinguishes:
    - complete_trace (PASS)
    - valid_empty_result (PASS)
    - missing_information (FAIL)
    - unexpected_empty_result (FAIL)
    - failed_execution_stage (FAIL, with honest_failure_recorded flag)
    - inconsistent_trace (FAIL)
    """
    issues: list[str] = []
    warnings: list[str] = []

    if not isinstance(trace, dict):
        return {
            "passed": False,
            "verdict": "FAIL",
            "classification": "missing_information",
            "honest_failure_recorded": False,
            "issues": ["Trace must be a non-empty dict."],
            "warnings": [],
        }

    # 1. Presence & types of all 6 required top-level fields
    missing_fields = [k for k in REQUIRED_TRACE_FIELDS if k not in trace]
    if missing_fields:
        issues.append(f"Missing required top-level fields: {', '.join(missing_fields)}")

    for k in REQUIRED_TRACE_FIELDS:
        if k in trace and not isinstance(trace[k], list):
            issues.append(f"Required field '{k}' must be a list, got {type(trace[k]).__name__}.")

    for opt_list in ("conflicts", "errors", "fallbacks"):
        if opt_list in trace and trace[opt_list] is not None and not isinstance(trace[opt_list], list):
            issues.append(f"Optional field '{opt_list}' must be a list when present.")

    meta = trace.get("metadata")
    if "metadata" in trace and meta is not None and not isinstance(meta, dict):
        issues.append("Field 'metadata' must be a dict when present.")
    meta = meta if isinstance(meta, dict) else {}

    if issues:
        return {
            "passed": False,
            "verdict": "FAIL",
            "classification": "missing_information",
            "honest_failure_recorded": False,
            "issues": issues,
            "warnings": warnings,
        }

    entities = trace["entities_resolved"]
    docs = trace["documents_retrieved"]
    gpaths = trace["graph_paths"]
    rules = trace["rules_triggered"]
    tools = trace["tools_used"]
    steps = trace["steps"]
    errors = trace.get("errors") or []
    fallbacks = trace.get("fallbacks") or []
    status = str(trace.get("status") or "unknown")
    final_answer = trace.get("final_answer")

    if meta.get("truncated") is True:
        issues.append("Trace metadata explicitly marks payload as truncated.")

    # 2. Validate retrieved documents (non-empty chunk_id & source, no truncation)
    for idx, doc in enumerate(docs):
        if not isinstance(doc, dict):
            issues.append(f"documents_retrieved[{idx}] is not a dict.")
            continue
        cid = doc.get("chunk_id")
        src = doc.get("source") if doc.get("source") is not None else doc.get("source_name")
        if not isinstance(cid, str) or not cid.strip():
            issues.append(f"documents_retrieved[{idx}] missing non-empty chunk_id.")
        elif _looks_truncated_text(cid, strict_identifier=True):
            issues.append(f"documents_retrieved[{idx}].chunk_id appears truncated: {cid!r}")
        if not isinstance(src, str) or not src.strip():
            issues.append(f"documents_retrieved[{idx}] missing non-empty source.")
        elif _looks_truncated_text(src, strict_identifier=True):
            issues.append(f"documents_retrieved[{idx}].source appears truncated: {src!r}")

    # 3. Validate final_answer presence & truncation
    if status in ("answered", "no_conclusion", "ambiguous", "out_of_scope", "refused"):
        if not isinstance(final_answer, str) or not final_answer.strip():
            issues.append(f"final_answer must be a non-empty string for status={status!r}.")
        elif _looks_truncated_text(final_answer):
            issues.append("final_answer appears truncated.")
    elif isinstance(final_answer, str) and _looks_truncated_text(final_answer):
        issues.append("final_answer appears truncated.")

    # 4. Validate steps completeness, valid statuses & chronological ordering
    unexpected_empty = False
    if not steps:
        issues.append("steps cannot be empty.")
        unexpected_empty = True

    step_by_name: dict[str, dict[str, Any]] = {}
    failed_steps: list[str] = []
    fallback_steps: list[str] = []
    last_order: int | float | None = None
    for idx, st in enumerate(steps):
        if not isinstance(st, dict):
            issues.append(f"steps[{idx}] is not a dict.")
            continue
        sname = st.get("step") or st.get("name")
        sstat = st.get("status")
        if not isinstance(sname, str) or not sname.strip():
            issues.append(f"steps[{idx}] missing step name.")
            continue
        if sstat not in VALID_STEP_STATUSES:
            issues.append(f"steps[{idx}] ({sname}) has invalid status {sstat!r}; expected one of {sorted(VALID_STEP_STATUSES)}.")
        if "order" in st and isinstance(st["order"], (int, float)):
            if last_order is not None and st["order"] < last_order:
                issues.append(f"steps[{idx}] ({sname}) order={st['order']} out of chronological sequence (< {last_order}).")
            last_order = st["order"]
        step_by_name[sname] = st
        if sstat == STEP_STATUS_FAILED:
            failed_steps.append(sname)
        elif sstat == STEP_STATUS_FALLBACK:
            fallback_steps.append(sname)

    # 5. Validate tools_used entries & statuses
    tool_by_name: dict[str, dict[str, Any]] = {}
    for idx, tl in enumerate(tools):
        if not isinstance(tl, dict):
            issues.append(f"tools_used[{idx}] is not a dict.")
            continue
        tname = tl.get("tool") or tl.get("name")
        tstat = tl.get("status")
        if not isinstance(tname, str) or not tname.strip():
            issues.append(f"tools_used[{idx}] missing tool name.")
            continue
        if tstat not in VALID_STEP_STATUSES:
            issues.append(f"tools_used[{idx}] ({tname}) invalid status {tstat!r}.")
        tool_by_name[tname] = tl

    # 6. Validate graph_paths structure & consistency with rules_triggered
    for idx, gp in enumerate(gpaths):
        if not isinstance(gp, dict):
            issues.append(f"graph_paths[{idx}] is not a dict.")
            continue
        p = gp.get("path")
        edges = extract_edges_from_path(p)
        if not edges:
            issues.append(f"graph_paths[{idx}] has missing or malformed path: {p!r}.")
        if _looks_truncated_text(gp.get("rule"), strict_identifier=True):
            issues.append(f"graph_paths[{idx}].rule appears truncated.")

    for idx, rl in enumerate(rules):
        if not isinstance(rl, dict):
            issues.append(f"rules_triggered[{idx}] is not a dict.")
            continue
        rname = rl.get("rule") or rl.get("rule_id")
        if not isinstance(rname, str) or not rname.strip():
            issues.append(f"rules_triggered[{idx}] missing rule name.")
        elif _looks_truncated_text(rname, strict_identifier=True):
            issues.append(f"rules_triggered[{idx}].rule appears truncated.")
        if _looks_truncated_text(rl.get("conclusion")):
            issues.append(f"rules_triggered[{idx}].conclusion appears truncated.")

    # 7. Honesty & internal consistency checks (failed/fallback vs success)
    inconsistent = False

    # Every recorded error stage must correspond to a failed/fallback step (never 'success')
    for idx, err in enumerate(errors):
        if isinstance(err, dict):
            estage = err.get("stage")
            if estage and estage in step_by_name:
                st_stat = step_by_name[estage].get("status")
                if st_stat == STEP_STATUS_SUCCESS:
                    issues.append(
                        f"Inconsistency: errors[{idx}] reports failure in stage {estage!r}, "
                        "but steps marked it 'success'."
                    )
                    inconsistent = True
            elif estage and not failed_steps and not fallback_steps:
                issues.append(
                    f"Inconsistency: errors[{idx}] reports failure in {estage!r}, "
                    "but no failed or fallback step is recorded."
                )
                inconsistent = True

    # A fallback step must have a fallback record and must not mark the failed source op as success
    if fallback_steps and not fallbacks:
        issues.append(
            f"Inconsistency: fallback step(s) {fallback_steps} present without fallbacks entry."
        )
        inconsistent = True
    for fb in fallbacks:
        if isinstance(fb, dict):
            fstage = fb.get("stage")
            if fstage and fstage in step_by_name and step_by_name[fstage].get("status") == STEP_STATUS_SUCCESS:
                issues.append(
                    f"Inconsistency: fallbacks records stage {fstage!r}, "
                    "but original step status is marked 'success'."
                )
                inconsistent = True

    # Missing retrieval evidence disguised as 'success'
    ret_step = step_by_name.get("retrieval") or step_by_name.get("rag_retrieval")
    if ret_step and ret_step.get("status") == STEP_STATUS_SUCCESS and len(docs) == 0:
        if meta.get("retrieval_raw_count") != 0 and not meta.get("empty_documents_expected"):
            issues.append(
                "Missing retrieval evidence: retrieval step marked 'success' with 0 documents "
                "and without explicit empty_documents_expected / retrieval_raw_count=0."
            )
            inconsistent = True

    # Essential collections unexpectedly empty when execution claimed 'answered' without errors
    empty_paths_ok = bool(
        meta.get("empty_paths_expected")
        or status in ("no_conclusion", "out_of_scope", "ambiguous", "refused", "error")
        or meta.get("graph_paths_found") == 0
        or (len(docs) > 0 and len(rules) == 0)
    )
    if len(gpaths) == 0 and not empty_paths_ok and not failed_steps:
        issues.append("graph_paths is unexpectedly empty without documented expectation or abstention.")
        unexpected_empty = True

    empty_tools_ok = bool(
        meta.get("empty_tools_expected")
        or status in ("out_of_scope", "ambiguous", "error")
    )
    if len(tools) == 0 and not empty_tools_ok:
        issues.append("tools_used is unexpectedly empty for an active pipeline run.")
        unexpected_empty = True

    # Entity completeness check for answered traces
    empty_entities_ok = bool(
        meta.get("empty_entities_expected")
        or meta.get("entities_not_required")
        or meta.get("is_class_meta")
        or status in ("out_of_scope", "ambiguous", "no_conclusion", "refused", "error")
    )
    if status == "answered" and len(entities) == 0 and not empty_entities_ok:
        issues.append(
            "entities_resolved is unexpectedly empty for status='answered' without documented "
            "empty_entities_expected / entities_not_required exemption."
        )
        unexpected_empty = True

    if status == "answered" and len(docs) == 0 and len(rules) == 0 and len(gpaths) == 0:
        issues.append("status='answered' has zero retrieved documents, zero triggered rules, and zero graph paths.")
        unexpected_empty = True

    # Rules with path should match graph_paths; failed graph step cannot produce graph_paths
    graph_step = step_by_name.get("graph_reasoning") or step_by_name.get("graph_load")
    if graph_step and graph_step.get("status") == STEP_STATUS_FAILED and len(gpaths) > 0:
        issues.append("Inconsistency: graph step failed yet graph_paths is non-empty.")
        inconsistent = True

    path_rules = {gp.get("rule") for gp in gpaths if isinstance(gp, dict) and gp.get("rule")}
    triggered_rule_names = {r.get("rule") or r.get("rule_id") for r in rules if isinstance(r, dict)}
    if not path_rules.issubset(triggered_rule_names):
        missing_r = sorted(str(x) for x in (path_rules - triggered_rule_names))
        issues.append(f"Inconsistency: graph_paths references rules not present in rules_triggered: {missing_r}.")
        inconsistent = True

    # Check failed stages explicitly recorded
    has_failed_stage = bool(failed_steps) or status == "error" or bool(errors)
    if failed_steps and not errors:
        warnings.append(f"Failed step(s) {failed_steps} recorded without detailed errors list entry.")

    if has_failed_stage and not issues:
        issues.append(f"Execution encountered failed stage(s): {', '.join(failed_steps or [status])}.")

    # Determine classification
    if inconsistent:
        classification = "inconsistent_trace"
    elif any("Missing required" in i or "missing non-empty" in i or "truncated" in i.lower() or "non-empty string" in i for i in issues):
        classification = "missing_information"
    elif unexpected_empty:
        classification = "unexpected_empty_result"
    elif has_failed_stage:
        classification = "failed_execution_stage"
    elif len(gpaths) == 0 or len(tools) == 0 or len(docs) == 0:
        classification = "valid_empty_result"
    else:
        classification = "complete_trace"

    passed = len(issues) == 0
    honest_failure = has_failed_stage and not inconsistent

    return {
        "passed": passed,
        "verdict": "PASS" if passed else "FAIL",
        "classification": classification,
        "honest_failure_recorded": honest_failure,
        "has_failed_stage": has_failed_stage,
        "fallback_activated": bool(fallback_steps or fallbacks),
        "issues": issues,
        "warnings": warnings,
    }


def audit_traces(traces: Iterable[Any]) -> dict[str, Any]:
    """Audit a sequence of traces and compute exact PASS/FAIL summary & completeness percentage."""
    results = []
    pass_count = 0
    fail_count = 0
    for idx, t in enumerate(traces):
        res = validate_trace_completeness(t)
        res_entry = {"index": idx, **res}
        results.append(res_entry)
        if res["passed"]:
            pass_count += 1
        else:
            fail_count += 1

    total_traces = len(results)
    percentage = (pass_count / total_traces) * 100.0 if total_traces > 0 else 0.0
    return {
        "total_traces": total_traces,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "summary": f"{pass_count}/{total_traces}",
        "completeness_percentage": round(percentage, 2),
        "results": results,
    }
