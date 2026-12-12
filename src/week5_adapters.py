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

    if p1 is not None and hasattr(p1, "ChunkRegistry") and hasattr(p1, "CitationConflictManager"):
        # Build a scoped ChunkRegistry containing all cited/retrieved drugs + extra_chunks
        # so P1's validate_citations and is_obsolete execute cleanly without O(N_corpus) scans per call.
        target_drugs = {
            _strip_accents_low(str(ch.get("drug") or ""))
            for ch in (candidates + rag_chunks + list(extra_chunks or []))
            if ch.get("drug")
        }
        scoped_chunks: list[dict] = []
        scoped_seen: set[str] = set()
        for cid in seen_cids:
            ch = corpus_idx.get(cid)
            if ch is not None and cid not in scoped_seen:
                scoped_seen.add(cid)
                scoped_chunks.append(ch)
        if target_drugs:
            for cid, ch in corpus_idx.items():
                if cid in scoped_seen:
                    continue
                if _strip_accents_low(str(ch.get("drug") or "")) in target_drugs:
                    scoped_seen.add(cid)
                    scoped_chunks.append(ch)
        for cid, ch in extra_map.items():
            if cid not in scoped_seen:
                scoped_seen.add(cid)
                scoped_chunks.append(ch)

        reg = p1.ChunkRegistry()
        reg.add_chunks(scoped_chunks)
        mgr = p1.CitationConflictManager(reg)

        p1_candidates: list[dict] = []
        for raw in candidates:
            cid = str(raw.get("chunk_id") or "")
            base = corpus_idx.get(cid) or extra_map.get(cid) or {}
            excerpt = str(
                raw.get("excerpt")
                or raw.get("citation")
                or (raw.get("text") or base.get("text") or "")[:280]
            ).strip()
            c_item: dict[str, Any] = {"chunk_id": cid, "excerpt": excerpt}
            if raw.get("source") or raw.get("source_name"):
                c_item["source"] = raw.get("source") or raw.get("source_name")
            p1_candidates.append(c_item)

        report = mgr.validate_citations(p1_candidates)
        verified_cits: list[dict] = []
        for vc in report.valid:
            cid = str(vc.get("chunk_id") or "")
            base = corpus_idx.get(cid) or extra_map.get(cid) or {}
            ex = str(vc.get("excerpt") or "")
            verified_cits.append({
                "chunk_id": cid,
                # Preserve the corpus source label (e.g. "DailyMed") for the public
                # citation contract; P1 canonicalization is kept for conflict logic.
                "source": str(base.get("source_name") or vc.get("source") or ""),
                "tier": int(vc.get("tier") or 3),
                "version_date": str(vc.get("version_date") or ""),
                "excerpt": ex,
                "citation": ex,
            })

        conflicts: list[dict] = []

        # 1. ANSM interaction severity conflicts (using P1 normalize_severity, LEVEL_RANK & resolve_conflict)
        ansm_findings = [f for f in symbolic_findings if f.get("niveau_ansm")]
        distinct_levels: list[str] = []
        p1_claims: list[dict] = []
        for idx, f in enumerate(ansm_findings):
            sev = p1.normalize_severity(f.get("niveau_ansm")) or str(f.get("niveau_ansm"))
            if sev not in distinct_levels:
                distinct_levels.append(sev)
            evs = f.get("evidence") or []
            first_ev = evs[0] if evs else {}
            p1_claims.append({
                "chunk_id": first_ev.get("chunk_id") or f"finding_{idx}",
                "source": first_ev.get("source") or "ANSM",
                "tier": first_ev.get("tier") or 3,
                "version_date": first_ev.get("version_date") or "",
                "value": sev,
            })

        if len(distinct_levels) >= 2:
            ranked = sorted(distinct_levels, key=lambda l: p1.LEVEL_RANK.get(l, 99))
            p1_resolved = mgr.resolve_conflict(
                p1_claims,
                domain="interaction_severity",
                conflict_type="ansm_interaction_level_conflict",
            )
            winner_lvl = ranked[0] if all(l in p1.LEVEL_RANK for l in distinct_levels) else None
            if p1_resolved and isinstance(p1_resolved.get("winner"), dict):
                w_val = p1.normalize_severity(p1_resolved["winner"].get("value"))
                if w_val:
                    winner_lvl = w_val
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
                "p1_resolution": p1_resolved.get("resolution_rule") if p1_resolved else None,
                "details": (
                    f"Niveaux ANSM concurrents détectés ({', '.join(ranked)}) — "
                    f"niveau retenu par hiérarchie stricte : {winner_lvl}; preuves des deux côtés conservées."
                    if winner_lvl else "Conflit ANSM impossible à trancher automatiquement."
                ),
            })

        # 2. Document version conflicts via P1 latest_versions + cross-source date comparison
        all_doc_chunks = list(extra_chunks or []) + list(rag_chunks or [])
        _, p1_obsolete = mgr.latest_versions(all_doc_chunks)
        by_drug_sec: dict[tuple[str, str], list[dict]] = {}
        for ch in all_doc_chunks:
            drug_k = _strip_accents_low(str(ch.get("drug") or ""))
            sec_k = _canonical_section(str(ch.get("section") or ""))
            if drug_k:
                by_drug_sec.setdefault((drug_k, sec_k), []).append(ch)

        seen_winner_ids: set[str] = set()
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
                    key=lambda c: (
                        p1.parse_date(c.get("version_date")),
                        -p1.source_tier(c.get("source_name") or c.get("source"), c.get("tier")),
                    ),
                    reverse=True,
                )
                winner_c = ordered[0]
                seen_winner_ids.add(str(winner_c.get("chunk_id") or ""))
                conflicts.append({
                    "type": "document_version_conflict",
                    "sources_compared": [
                        {
                            "chunk_id": c.get("chunk_id"),
                            "source": p1.canonical_source(c.get("source_name") or c.get("source")),
                            "tier": p1.source_tier(c.get("source_name") or c.get("source"), c.get("tier")),
                            "version_date": str(c.get("version_date") or ""),
                            "section": c.get("section"),
                        }
                        for c in ordered
                    ],
                    "resolution_rule": "latest_version_date_priority (history_preserved)",
                    "winner": {
                        "chunk_id": winner_c.get("chunk_id"),
                        "source": p1.canonical_source(winner_c.get("source_name") or winner_c.get("source")),
                        "version_date": str(winner_c.get("version_date") or ""),
                    },
                    "details": (
                        f"Plusieurs versions détectées pour ({drug_k} / {sec_k}) : "
                        f"priorité à `{winner_c.get('chunk_id')}` ({winner_c.get('version_date')}), "
                        "historique antérieur conservé."
                    ),
                })

        for obs in p1_obsolete:
            cands_rep = obs.get("replacement_candidates") or []
            old_ch = obs.get("chunk") or {}
            if cands_rep and str(cands_rep[0].get("chunk_id") or "") not in seen_winner_ids:
                conflicts.append({
                    "type": "document_version_conflict",
                    "sources_compared": [cands_rep[0], mgr._ref(old_ch)],
                    "resolution_rule": "latest_version_date_priority (P1 latest_versions)",
                    "winner": cands_rep[0],
                    "details": f"Version obsolète signalée par P1 pour `{old_ch.get('chunk_id')}`.",
                })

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
    m_wt = re.search(r"(\d{2,3}(?:[.,]\d+)?)\s*kg\b", q_low)
    parsed_weight = float(m_wt.group(1).replace(",", ".")) if m_wt else None

    # 1. Cockcroft-Gault renal clearance calculator
    if any(k in q_low for k in ("cockcroft", "clairance", "dfg", "creatinine")):
        m_age = re.search(r"(\d{1,3})\s*ans?\b", q_low)
        m_cr = re.search(r"(\d+(?:[.,]\d+)?)\s*(umol/l|µmol/l|micromol/l|mg/dl|mg/l)\b", q_low)
        sex = "F" if any(w in q_low.split() for w in ("femme", "patiente", "female", "f")) else "M"
        requests.append((
            "cockcroft_gault",
            {
                "age": int(m_age.group(1)) if m_age else None,
                "weight_kg": parsed_weight,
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
                "mentions": [m.get("canonical_dci") or m.get("surface") for m in mentions],
                "proposed_daily_dose_mg": dose_mg,
                "weight_kg": parsed_weight,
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


def _call_p4_tool(p4: Any, tool_name: str, tool_input: dict) -> dict | Any:
    """Invoke either the real P4 `src/tools_clinical.py` functions or mock test stubs cleanly."""
    if tool_name == "cockcroft_gault":
        if hasattr(p4, "calculate_cockcroft_gault"):
            cr_val = tool_input.get("creatinine")
            cr_unit = str(tool_input.get("creatinine_unit") or "umol/l").lower()
            if cr_val is not None:
                if "mg/dl" in cr_unit:
                    cr_val = cr_val * 88.4
                elif "mg/l" in cr_unit:
                    cr_val = cr_val * 8.84
            return p4.calculate_cockcroft_gault(
                age_years=float(tool_input.get("age") or 0),
                weight_kg=float(tool_input.get("weight_kg") or 0),
                creatinine_umol_l=float(cr_val or 0),
                sex=str(tool_input.get("sex") or "M"),
            )
        if hasattr(p4, "cockcroft_gault"):
            return p4.cockcroft_gault(**tool_input)

    if tool_name == "check_max_daily_dose" and hasattr(p4, "check_max_daily_dose"):
        fn = p4.check_max_daily_dose
        try:
            params = inspect.signature(fn).parameters
        except (TypeError, ValueError):
            params = {}
        if "dci" in params and "daily_dose_mg" in params:
            mentions_l = [m for m in (tool_input.get("mentions") or []) if m]
            drugs_l = [d for d in (tool_input.get("drugs") or []) if d]
            dci = mentions_l[0] if mentions_l else (drugs_l[0].split("_", 2)[-1] if drugs_l else "")
            return fn(
                dci=str(dci),
                daily_dose_mg=float(tool_input.get("proposed_daily_dose_mg") or 0),
                weight_kg=tool_input.get("weight_kg"),
            )
        legacy_in = {k: v for k, v in tool_input.items() if k in params or not params}
        return fn(**legacy_in)

    if tool_name == "query_openfda":
        if hasattr(p4, "query_openfda_label"):
            mentions_l = [m for m in (tool_input.get("mentions") or []) if m]
            drugs_l = [d for d in (tool_input.get("drugs") or []) if d]
            drug_name = mentions_l[0] if mentions_l else (drugs_l[0].split("_", 2)[-1] if drugs_l else "")
            return p4.query_openfda_label(drug_name=str(drug_name))
        if hasattr(p4, "query_openfda"):
            return p4.query_openfda(**tool_input)

    if hasattr(p4, "run_tool"):
        return p4.run_tool(tool_name, tool_input)
    raise AttributeError(f"Fonction {tool_name} absente de tools_clinical.py")


_TOOL_CANONICAL_MAP = {
    "max_daily_dose_checker": "check_max_daily_dose",
    "check_max_daily_dose": "check_max_daily_dose",
    "cockcroft_gault_calculator": "cockcroft_gault",
    "cockcroft_gault": "cockcroft_gault",
    "openfda_drug_label": "query_openfda",
    "query_openfda": "query_openfda",
}


def _normalize_p4_item(
    raw_out: dict,
    default_name: str,
    fallback_input: Any,
    fallback_latency: float,
) -> dict:
    """Normalize a raw P4 tool payload into the Week 5 `tools_used` schema."""
    if {"tool_name", "input", "output", "status", "latency_ms"}.issubset(raw_out.keys()):
        out_payload = dict(raw_out.get("output") or {})
        raw_st = str(raw_out.get("status") or "ok")
        prov = str(out_payload.get("provenance") or "").lower()
        # Never present a cached response as live; flag offline network misses explicitly.
        if prov == "cache":
            st = "cache"
        elif prov == "live" and raw_st in ("PASS", "ok"):
            st = "live"
        elif prov == "indisponible" and raw_st == "error":
            st = "offline_fallback"
            out_payload.setdefault("fallback", "local_corpus_only")
        elif raw_st == "PASS":
            st = "ok"
        else:
            st = raw_st
        lat = raw_out.get("latency_ms")
        return {
            "tool_name": str(raw_out.get("tool_name") or default_name),
            "input": raw_out.get("input"),
            "output": out_payload,
            "status": st,
            "latency_ms": float(lat if lat is not None else fallback_latency),
        }
    st = str(raw_out.get("status") or ("cache" if raw_out.get("from_cache") else "ok"))
    return {
        "tool_name": default_name,
        "input": fallback_input,
        "output": raw_out,
        "status": st,
        "latency_ms": fallback_latency,
    }


def detect_and_run_clinical_tools(
    query: str,
    mentions: list[dict],
    drug_ids: list[str],
) -> list[dict]:
    """
    Execute P4 `src/tools_clinical.py` tools when present; if P4 is not merged on `main`,
    honestly return `status: "unavailable"` with `module_unavailable` detail (no simulated results).
    """
    p4 = _try_import("src.tools_clinical")
    tools_used: list[dict] = []
    seen_canonical: set[str] = set()

    # Délégation directe au routeur unifié P4 (route_and_execute_tools) s'il est disponible
    if p4 is not None and hasattr(p4, "route_and_execute_tools"):
        mentions_l = [m.get("canonical_dci") or m.get("surface") for m in mentions if m]
        ctx: dict[str, Any] = {}
        if mentions_l:
            ctx["dci"] = str(mentions_l[0])
        raw_list = p4.route_and_execute_tools(query, ctx) or []
        for item in raw_list:
            if isinstance(item, dict):
                norm_item = _normalize_p4_item(item, str(item.get("tool_name") or ""), item.get("input"), 0.0)
                tools_used.append(norm_item)
                canon = _TOOL_CANONICAL_MAP.get(norm_item["tool_name"], norm_item["tool_name"])
                if canon:
                    seen_canonical.add(canon)

    tool_requests = _parse_clinical_tool_requests(query, mentions, drug_ids)
    for tool_name, tool_input in tool_requests:
        if _TOOL_CANONICAL_MAP.get(tool_name, tool_name) in seen_canonical:
            continue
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
            raw_out = _call_p4_tool(p4, tool_name, tool_input)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if isinstance(raw_out, dict):
                tools_used.append(_normalize_p4_item(raw_out, tool_name, tool_input, latency_ms))
            else:
                tools_used.append({
                    "tool_name": tool_name,
                    "input": tool_input,
                    "output": {"result": raw_out},
                    "status": "ok",
                    "latency_ms": latency_ms,
                })
        except AttributeError as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tools_used.append({
                "tool_name": tool_name,
                "input": tool_input,
                "output": {"status": "module_unavailable", "detail": str(exc)},
                "status": "unavailable",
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
    "pass": "success",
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
        "### Trace d'exécution Pharmeazor",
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
