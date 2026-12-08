"""ansm_review_policy.py
Central Phase A policy for ANSM interaction review, provenance verification,
applicability normalization/evaluation, and targeted RAG safety.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent

REVIEW_STATUSES = {
    "legacy_unreviewed",
    "needs_approval",
    "quarantined",
    "approved_active",
}

SCOPE_KINDS = {
    "class_with_exclusions",
    "substance_reference_text",
    "conditional_class_interaction",
}

ANSM_REVIEW_POLICY_VERSION = "ansm_review_policy_v2_phaseA"
GATED_INTERACTIONS_LOADED_FROM = "triples_ansm_interactions.jsonl"

TRUSTED_DIRECT_SOURCE_FILENAMES: Tuple[str, ...] = (
    "triples_ansm_interactions.jsonl",
    "triples_ansm.jsonl",
    "triples_llm_antalgiques.jsonl",
    "triples_llm_antalgiques_p5.jsonl",
    "triples_llm_antibiotiques_p2.jsonl",
    "triples_llm_antibiotiques_p4.jsonl",
    "triples_llm_antibiotiques_p5.jsonl",
    "triples_llm_antihypertenseurs_a.jsonl",
    "triples_nomenclature.jsonl",
)


def normalize_resolved_path(p: str | Path) -> str:
    """Return canonical resolved path string (case-normalized on Windows)."""
    return os.path.normcase(str(Path(p).resolve()))


TRUSTED_DIRECT_SOURCE_PATHS: Tuple[Path, ...] = tuple(
    (ROOT / "data" / "graph" / fname).resolve()
    for fname in TRUSTED_DIRECT_SOURCE_FILENAMES
)
_TRUSTED_DIRECT_SOURCE_KEYSET = frozenset(
    normalize_resolved_path(p) for p in TRUSTED_DIRECT_SOURCE_PATHS
)


def is_trusted_direct_source_path(
    path: str | Path,
    trusted_source_paths: Optional[Iterable[str | Path]] = None,
) -> bool:
    """Return True iff full resolved path matches the exact trusted allowlist."""
    key = normalize_resolved_path(path)
    if trusted_source_paths is None:
        return key in _TRUSTED_DIRECT_SOURCE_KEYSET
    allowed = {normalize_resolved_path(p) for p in trusted_source_paths}
    return key in allowed


@dataclass
class ApplicabilityEvaluation:
    """Result of evaluating applicability against a runtime context."""
    allowed: bool
    review_required: bool
    reason: str
    details: Dict[str, Any]


def _norm_label(s: Any) -> str:
    if s is None:
        return ""
    txt = unicodedata.normalize("NFKD", str(s))
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return " ".join(txt.strip().lower().split())


def _norm_str(s: Any) -> str:
    if s is None:
        return ""
    return " ".join(str(s).strip().split())


def policy_fingerprint() -> str:
    """Dynamic fingerprint incorporating policy constants and module bytes."""
    h = hashlib.sha256()
    meta = {
        "version": ANSM_REVIEW_POLICY_VERSION,
        "review_statuses": sorted(REVIEW_STATUSES),
        "scope_kinds": sorted(SCOPE_KINDS),
        "gated": GATED_INTERACTIONS_LOADED_FROM,
        "allowlist": list(TRUSTED_DIRECT_SOURCE_FILENAMES),
    }
    h.update(json.dumps(meta, sort_keys=True).encode("utf-8"))
    try:
        h.update(Path(__file__).read_bytes())
    except OSError:
        pass
    return f"{ANSM_REVIEW_POLICY_VERSION}:{h.hexdigest()[:16]}"


# --------------------------------------------------------------------------
# Provenance & Out-of-Band Manifest Verification
# --------------------------------------------------------------------------
def is_provenance_verified(ev: Dict[str, Any]) -> bool:
    return ev.get("provenance_verified") is True


def effective_origin_file(ev: Dict[str, Any]) -> str:
    orig = _norm_str(ev.get("origin_file"))
    if orig and orig != "unverified":
        return orig
    return _norm_str(ev.get("loaded_from"))


def is_gated_loaded_from(loaded_from: Any) -> bool:
    if loaded_from is None:
        return False
    return str(loaded_from).strip() == GATED_INTERACTIONS_LOADED_FROM


def is_from_gated_interactions_file(ev: Dict[str, Any]) -> bool:
    return (
        is_gated_loaded_from(ev.get("origin_file"))
        or is_gated_loaded_from(ev.get("loaded_from"))
    )


def canonical_row_digest(row: Dict[str, Any]) -> str:
    """Compute canonical SHA-256 digest binding triple content + provenance + review metadata."""
    payload = {
        "subject": _norm_str(row.get("subject")),
        "predicate": _norm_str(row.get("predicate")),
        "object": _norm_str(row.get("object")),
        "niveau": _norm_str(row.get("niveau")),
        "population": _norm_str(row.get("population")),
        "chunk_id": _norm_str(row.get("chunk_id")),
        "source": _norm_str(row.get("source")),
        "tier": int(row["tier"]) if row.get("tier") not in ("", None) else None,
        "version_date": _norm_str(row.get("version_date")),
        "citation": _norm_str(row.get("citation")),
        "origin_file": _norm_str(row.get("origin_file")),
        "source_file": _norm_str(row.get("source_file")),
        "review_status": _norm_str(row.get("review_status")),
        "approval_ref": _norm_str(row.get("approval_ref")),
        "applicability": row.get("applicability"),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_export_manifest(
    triples_bytes: bytes,
    graph_json_bytes: bytes,
    row_digests: List[str],
    *,
    hmac_key: Optional[str | bytes] = None,
) -> Dict[str, Any]:
    """Create export_manifest.json payload (and optional HMAC over canonical core)."""
    core = {
        "schema_version": "export_manifest_v1",
        "policy_fingerprint": policy_fingerprint(),
        "triples_sha256": hashlib.sha256(triples_bytes).hexdigest(),
        "graph_json_sha256": hashlib.sha256(graph_json_bytes).hexdigest(),
        "row_count": len(row_digests),
        "row_digests": list(row_digests),
    }
    manifest = dict(core)
    if hmac_key is not None:
        key_bytes = hmac_key.encode("utf-8") if isinstance(hmac_key, str) else bytes(hmac_key)
        core_bytes = json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest["hmac_sha256"] = hmac.new(key_bytes, core_bytes, hashlib.sha256).hexdigest()
    return manifest


def verify_export_manifest_bytes(
    manifest_bytes: bytes,
    *,
    trusted_manifest_digest: Optional[str] = None,
    hmac_key: Optional[str | bytes] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Verify export_manifest.json ONLY via out-of-band digest or HMAC.
    A sibling export_manifest.json without out-of-band proof is NEVER trusted.
    """
    if not trusted_manifest_digest and hmac_key is None:
        return False, None, "no_out_of_band_proof"

    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if not isinstance(manifest, dict):
            return False, None, "manifest_not_dict"
    except Exception:
        return False, None, "manifest_invalid_json"

    if trusted_manifest_digest:
        actual = hashlib.sha256(manifest_bytes).hexdigest()
        if not hmac.compare_digest(actual.lower(), str(trusted_manifest_digest).strip().lower()):
            return False, None, "manifest_digest_mismatch"

    if hmac_key is not None:
        sig = manifest.get("hmac_sha256")
        if not isinstance(sig, str) or not sig.strip():
            return False, None, "manifest_missing_hmac"
        core = {k: v for k, v in manifest.items() if k != "hmac_sha256"}
        key_bytes = hmac_key.encode("utf-8") if isinstance(hmac_key, str) else bytes(hmac_key)
        core_bytes = json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")
        expected = hmac.new(key_bytes, core_bytes, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig.strip().lower(), expected.lower()):
            return False, None, "manifest_hmac_mismatch"

    return True, manifest, "verified_manifest"


# --------------------------------------------------------------------------
# Review Status & Gating
# --------------------------------------------------------------------------
def normalize_review_status(raw: Any) -> str:
    if raw is None:
        return "legacy_unreviewed"
    s = str(raw).strip()
    if not s:
        return "legacy_unreviewed"
    if s in REVIEW_STATUSES:
        return s
    return "legacy_unreviewed"


def has_valid_approval_ref(triple: Dict[str, Any]) -> bool:
    ref = triple.get("approval_ref")
    return isinstance(ref, str) and bool(ref.strip())


def effective_review_status(triple: Dict[str, Any]) -> str:
    eff = normalize_review_status(triple.get("review_status"))
    if eff == "approved_active" and not has_valid_approval_ref(triple):
        return "legacy_unreviewed"
    return eff


def is_blocked_for_active_reasoning(triple: Dict[str, Any]) -> bool:
    return effective_review_status(triple) != "approved_active"


def is_approved_active_eligible(triple: Dict[str, Any]) -> bool:
    return effective_review_status(triple) == "approved_active"


# --------------------------------------------------------------------------
# Applicability Validation, Canonical Projection & Conflict Detection
# --------------------------------------------------------------------------
def validate_applicability_shape(app: Any) -> List[str]:
    errors: List[str] = []
    if app is None:
        return errors
    if not isinstance(app, dict):
        return ["applicability must be an object/dict"]

    sk = app.get("scope_kind")
    if sk is None or not isinstance(sk, str) or not sk.strip():
        errors.append("applicability.scope_kind is required and must be a non-empty string")
        return errors
    sk = sk.strip()
    if sk not in SCOPE_KINDS:
        errors.append(f"applicability.scope_kind invalid: {sk!r}")
        return errors

    cs = app.get("class_scope")
    if cs is not None:
        if not isinstance(cs, dict):
            errors.append("applicability.class_scope must be an object if present")
        else:
            for k in ("subject_role", "object_role", "note_fr"):
                if k in cs and cs[k] is not None and not isinstance(cs[k], str):
                    errors.append(f"applicability.class_scope.{k} must be a string if present")

    ex = app.get("exclusions")
    if ex is not None:
        if not isinstance(ex, list):
            errors.append("applicability.exclusions must be an array/list if present")
        else:
            for i, e in enumerate(ex):
                if not isinstance(e, dict):
                    errors.append(f"applicability.exclusions[{i}] must be an object")
                    continue
                if e.get("kind") != "substance_reference_text":
                    errors.append(f"applicability.exclusions[{i}].kind must be 'substance_reference_text'")
                lbl = e.get("label_fr")
                if not isinstance(lbl, str) or not lbl.strip():
                    errors.append(f"applicability.exclusions[{i}].label_fr must be a non-empty string")
                er = e.get("evidence_ref")
                if er is not None:
                    if not isinstance(er, dict) or not isinstance(er.get("chunk_id"), str) or not er.get("chunk_id", "").strip():
                        errors.append(f"applicability.exclusions[{i}].evidence_ref.chunk_id must be a non-empty string if present")
    if sk == "class_with_exclusions" and ex is not None and not isinstance(ex, list):
        pass  # already reported above

    if sk == "substance_reference_text":
        sr = app.get("substance_reference")
        if not isinstance(sr, dict):
            errors.append("applicability.substance_reference is required for substance_reference_text")
        else:
            if not isinstance(sr.get("label_fr"), str) or not sr.get("label_fr", "").strip():
                errors.append("applicability.substance_reference.label_fr must be a non-empty string")
            er = sr.get("evidence_ref")
            if er is not None and (not isinstance(er, dict) or not isinstance(er.get("chunk_id"), str) or not er.get("chunk_id", "").strip()):
                errors.append("applicability.substance_reference.evidence_ref.chunk_id must be a non-empty string if present")

    if sk == "conditional_class_interaction":
        ct = app.get("conditional_targets")
        if ct is None or not isinstance(ct, list) or len(ct) == 0:
            errors.append("applicability.conditional_targets must be a non-empty array for conditional_class_interaction")
        else:
            for i, t in enumerate(ct):
                if not isinstance(t, dict):
                    errors.append(f"applicability.conditional_targets[{i}] must be an object")
                    continue
                if not isinstance(t.get("substance_label_fr"), str) or not t.get("substance_label_fr", "").strip():
                    errors.append(f"applicability.conditional_targets[{i}].substance_label_fr must be a non-empty string")
                tsc = t.get("source_chunk_id")
                if tsc is not None and (not isinstance(tsc, str) or not tsc.strip()):
                    errors.append(f"applicability.conditional_targets[{i}].source_chunk_id must be a non-empty string if present")
                dr = t.get("dose_range")
                if dr is not None:
                    if not isinstance(dr, dict):
                        errors.append(f"applicability.conditional_targets[{i}].dose_range must be an object if present")
                    else:
                        if dr.get("unit") != "mg/day":
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.unit must be 'mg/day'")
                        mn, mx = dr.get("min"), dr.get("max")
                        if isinstance(mn, bool) or not isinstance(mn, (int, float)):
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.min must be a number")
                        elif mn < 0:
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.min must be >= 0")
                        if isinstance(mx, bool) or not isinstance(mx, (int, float)):
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.max must be a number")
                        if not isinstance(mn, bool) and not isinstance(mx, bool) and isinstance(mn, (int, float)) and isinstance(mx, (int, float)) and mn > mx:
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.min must be <= max")
                        sc = dr.get("source_chunk_id")
                        if sc is not None and (not isinstance(sc, str) or not sc.strip()):
                            errors.append(f"applicability.conditional_targets[{i}].dose_range.source_chunk_id must be non-empty string if present")
                cc = t.get("clinical_contexts")
                if cc is not None:
                    if not isinstance(cc, list):
                        errors.append(f"applicability.conditional_targets[{i}].clinical_contexts must be an array if present")
                    else:
                        for j, c in enumerate(cc):
                            if not isinstance(c, dict):
                                errors.append(f"applicability.conditional_targets[{i}].clinical_contexts[{j}] must be an object")
                                continue
                            if not isinstance(c.get("code"), str) or not c.get("code", "").strip():
                                errors.append(f"applicability.conditional_targets[{i}].clinical_contexts[{j}].code must be a non-empty string")
                            if not isinstance(c.get("label_fr"), str) or not c.get("label_fr", "").strip():
                                errors.append(f"applicability.conditional_targets[{i}].clinical_contexts[{j}].label_fr must be a non-empty string")
                            csc = c.get("source_chunk_id")
                            if csc is not None and (not isinstance(csc, str) or not csc.strip()):
                                errors.append(f"applicability.conditional_targets[{i}].clinical_contexts[{j}].source_chunk_id must be a non-empty string if present")

    mon = app.get("monitoring")
    if mon is not None:
        if not isinstance(mon, list):
            errors.append("applicability.monitoring must be an array if present")
        else:
            for i, m in enumerate(mon):
                if not isinstance(m, str) or not m.strip():
                    errors.append(f"applicability.monitoring[{i}] must be a non-empty string")

    return errors


def _applicability_projection(app: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(app, dict):
        return None
    if validate_applicability_shape(app):
        return None
    sk = app["scope_kind"].strip()
    proj: Dict[str, Any] = {"scope_kind": sk}

    cs = app.get("class_scope")
    if isinstance(cs, dict):
        proj["class_scope"] = {
            "subject_role": _norm_str(cs.get("subject_role")) if cs.get("subject_role") is not None else None,
            "object_role": _norm_str(cs.get("object_role")) if cs.get("object_role") is not None else None,
            "note_fr": _norm_str(cs.get("note_fr")) if cs.get("note_fr") is not None else None,
        }
    else:
        proj["class_scope"] = None

    ex = app.get("exclusions")
    if isinstance(ex, list):
        items = sorted({
            (
                _norm_str(e.get("kind")),
                _norm_label(e.get("label_fr")),
                _norm_str((e.get("evidence_ref") or {}).get("chunk_id")) if isinstance(e.get("evidence_ref"), dict) else "",
            )
            for e in ex
        })
        proj["exclusions"] = items
    else:
        proj["exclusions"] = None

    sr = app.get("substance_reference")
    if isinstance(sr, dict):
        er = sr.get("evidence_ref")
        cid = _norm_str(er.get("chunk_id")) if isinstance(er, dict) and er.get("chunk_id") else ""
        proj["substance_reference"] = (_norm_label(sr.get("label_fr")), cid)
    else:
        proj["substance_reference"] = None

    ct = app.get("conditional_targets")
    if isinstance(ct, list):
        tlist = []
        for t in ct:
            sl = _norm_label(t.get("substance_label_fr"))
            dr = t.get("dose_range")
            if dr is None:
                drk = None
            else:
                drk = ("mg/day", float(dr["min"]), float(dr["max"]))
            cc = t.get("clinical_contexts")
            if cc is None:
                cck: Tuple[Any, ...] = ()
            else:
                cl = sorted({
                    (
                        _norm_label(c.get("code")),
                        _norm_label(c.get("label_fr")),
                        _norm_str(c.get("source_chunk_id")) if c.get("source_chunk_id") else "",
                    )
                    for c in cc
                })
                cck = tuple(cl)
            tsc = _norm_str(t.get("source_chunk_id")) if t.get("source_chunk_id") else ""
            tlist.append((sl, drk, cck, tsc))
        tlist.sort()
        proj["conditional_targets"] = tlist
    else:
        proj["conditional_targets"] = None

    mon = app.get("monitoring")
    if mon is None:
        proj["monitoring"] = None
    else:
        proj["monitoring"] = tuple(sorted({_norm_label(m) for m in mon}))

    return proj


canonical_applicability_projection = _applicability_projection


def canonical_applicability_digest(app: Any) -> str:
    """Return deterministic digest for applicability (or 'INVALID' / 'NONE' marker)."""
    if app is None or app == "":
        return "NONE"
    proj = _applicability_projection(app)
    if proj is None:
        raw = json.dumps(app, ensure_ascii=False, sort_keys=True, default=str)
        return "INVALID:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    raw = json.dumps(proj, ensure_ascii=False, sort_keys=True)
    return "OK:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def evidence_active_approved_for_gated(ev: Dict[str, Any]) -> bool:
    """True iff evidence is from gated ANSM interactions file, provenance-verified,
    approved_active with approval_ref, and carries valid non-None applicability.
    """
    if not is_from_gated_interactions_file(ev):
        return False
    if not is_provenance_verified(ev):
        return False
    if effective_review_status(ev) != "approved_active":
        return False
    if not has_valid_approval_ref(ev):
        return False
    app = ev.get("applicability")
    if not isinstance(app, dict):
        return False
    if validate_applicability_shape(app):
        return False
    return True


def is_ansm_interaction_evidence_blocked(
    ev: Dict[str, Any],
    *,
    predicate: str = "INTERAGIT_AVEC",
    gated_conflict: bool = False,
) -> Tuple[bool, str]:
    """Evaluate Decisions 1-5 for a single evidence item on an INTERAGIT_AVEC edge.
    Returns (blocked, reason).
    - Non-ANSM verified origins remain unaffected.
    - ANSM INTERAGIT_AVEC with missing/blank/unverified loaded_from fails closed.
    - Gated triples_ansm_interactions.jsonl requires verified provenance,
      approved_active + approval_ref, valid applicability, and no gated scope conflict.
    """
    if predicate != "INTERAGIT_AVEC":
        return False, "not_interaction_predicate"

    src = _norm_str(ev.get("source")).upper()
    from_gated = is_from_gated_interactions_file(ev)
    loaded_from = _norm_str(ev.get("loaded_from"))
    verified = is_provenance_verified(ev)

    if from_gated:
        if not verified:
            return True, "gated_ansm_unverified_provenance"
        if gated_conflict:
            return True, "gated_ansm_scope_conflict"
        if not evidence_active_approved_for_gated(ev):
            return True, summarize_block_reason(ev)
        return False, "gated_ansm_approved_active"

    if src == "ANSM":
        if not loaded_from or not verified:
            return True, "ansm_interaction_missing_or_unverified_provenance"
        # Verified ANSM INTERAGIT_AVEC from a different file than triples_ansm_interactions.jsonl:
        # still require approved_active + valid applicability so unreviewed ANSM interactions never leak.
        if effective_review_status(ev) != "approved_active":
            return True, f"not_active_review_status:{effective_review_status(ev)}"
        app = ev.get("applicability")
        if not isinstance(app, dict) or validate_applicability_shape(app):
            return True, "not_active_missing_or_invalid_applicability"
        return False, "ansm_verified_non_gated_approved"

    # Other sources (e.g., DailyMed, EMA, OtherSource): unaffected
    return False, "non_ansm_source_unaffected"


def _is_gated_conflict_candidate(ev: Dict[str, Any]) -> bool:
    """Scope conflict checks ONLY to gated ANSM evidence; never include non-ANSM."""
    if is_from_gated_interactions_file(ev):
        return True
    src = _norm_str(ev.get("source")).upper()
    if src == "ANSM" and not is_provenance_verified(ev):
        return True
    return False


def applicability_scope_conflict(evidence_list: List[Dict[str, Any]]) -> Tuple[bool, str]:
    """Return (conflict, reason).
    Scoped STRICTLY to gated ANSM evidence; non-ANSM / non-gated evidence is ignored
    so ANSM conflicts never suppress non-ANSM evidence.
    Invalid or incomplete applicability among gated evidence fails closed (conflict=True).
    """
    gated = [ev for ev in evidence_list if _is_gated_conflict_candidate(ev)]
    if not gated:
        return False, "ok"
    if len(gated) == 1:
        app = gated[0].get("applicability")
        if app is not None and (not isinstance(app, dict) or validate_applicability_shape(app)):
            return True, "gated_applicability_invalid_shape"
        return False, "ok"

    projs = []
    for ev in gated:
        app = ev.get("applicability")
        if app is None or not isinstance(app, dict):
            return True, "gated_applicability_missing_or_not_dict"
        if validate_applicability_shape(app):
            return True, "gated_applicability_invalid_shape"
        p = _applicability_projection(app)
        if p is None:
            return True, "gated_applicability_not_comparable"
        projs.append(p)

    base = projs[0]
    for p in projs[1:]:
        if p["scope_kind"] != base["scope_kind"]:
            return True, f"scope_kind_mismatch:{base['scope_kind']}!={p['scope_kind']}"
        if p["class_scope"] != base["class_scope"]:
            return True, "class_scope_differs"
        if p["exclusions"] != base["exclusions"]:
            return True, "exclusions_differs"
        if p["substance_reference"] != base["substance_reference"]:
            return True, "substance_reference_differs"
        if p["conditional_targets"] != base["conditional_targets"]:
            return True, "conditional_targets_differs"
        if p["monitoring"] != base["monitoring"]:
            return True, "monitoring_differs"
    return False, "ok"


def _label_matches(candidate_label: str, target_label: str) -> bool:
    """Word/token-boundary match after normalization (avoids naive substring false positives)."""
    c = _norm_label(candidate_label)
    t = _norm_label(target_label)
    if not c or not t:
        return False
    if c == t:
        return True
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", c))


def evaluate_applicability_for_context(
    triple: Dict[str, Any],
    *,
    resolved_medicine_label: Optional[str] = None,
    resolved_medicine_labels: Optional[List[str]] = None,
    medicine_identity_confident: bool = False,
    substance_context_label: Optional[str] = None,
    dose_mg_per_day: Optional[float] = None,
    dose_known: bool = True,
    clinical_context_codes: Optional[List[str]] = None,
    clinical_context_known: bool = True,
) -> ApplicabilityEvaluation:
    eff = effective_review_status(triple)
    if eff != "approved_active":
        return ApplicabilityEvaluation(
            allowed=False,
            review_required=True,
            reason=f"review_status_not_approved:{eff}",
            details={"effective_review_status": eff},
        )
    app = triple.get("applicability")
    if app is None:
        return ApplicabilityEvaluation(
            allowed=False,
            review_required=True,
            reason="no_applicability_structured_review_required",
            details={},
        )
    errs = validate_applicability_shape(app)
    if errs:
        return ApplicabilityEvaluation(
            allowed=False,
            review_required=True,
            reason="invalid_applicability_shape_review_required",
            details={"errors": errs},
        )

    labels: List[str] = []
    if resolved_medicine_labels:
        labels.extend([x for x in resolved_medicine_labels if x and str(x).strip()])
    if resolved_medicine_label and str(resolved_medicine_label).strip():
        if resolved_medicine_label not in labels:
            labels.append(resolved_medicine_label)

    sk = app["scope_kind"].strip()
    if sk == "substance_reference_text":
        sr = app.get("substance_reference") or {}
        target = _norm_label(sr.get("label_fr"))
        if not medicine_identity_confident or not labels:
            return ApplicabilityEvaluation(
                allowed=False,
                review_required=True,
                reason="medicine_identity_ambiguous_or_unknown_review_required",
                details={"target_substance_label_fr": sr.get("label_fr")},
            )
        if not any(_label_matches(lbl, target) for lbl in labels):
            return ApplicabilityEvaluation(
                allowed=False,
                review_required=False,
                reason="does_not_match_substance_reference",
                details={"resolved": labels, "target": sr.get("label_fr")},
            )
        return ApplicabilityEvaluation(allowed=True, review_required=False, reason="substance_match", details={})

    if sk == "class_with_exclusions":
        if not medicine_identity_confident or not labels:
            return ApplicabilityEvaluation(
                allowed=False,
                review_required=True,
                reason="medicine_identity_ambiguous_or_unknown_review_required_for_exclusion_check",
                details={},
            )
        for ex in (app.get("exclusions") or []):
            ex_lbl = _norm_label(ex.get("label_fr"))
            if ex_lbl and any(_label_matches(lbl, ex_lbl) for lbl in labels):
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=False,
                    reason="excluded_by_applicability",
                    details={"excluded_label_fr": ex.get("label_fr")},
                )
        return ApplicabilityEvaluation(
            allowed=True,
            review_required=False,
            reason="class_scope_no_exclusion_match_assuming_eligible_context",
            details={"note": "Eligibility to the class is assumed by caller context; exclusion check applied."},
        )

    if sk == "conditional_class_interaction":
        if not medicine_identity_confident or not labels:
            return ApplicabilityEvaluation(
                allowed=False,
                review_required=True,
                reason="medicine_identity_ambiguous_or_unknown_review_required",
                details={},
            )
        targets = app.get("conditional_targets") or []
        matched = None
        for t in targets:
            tl = _norm_label(t.get("substance_label_fr"))
            if tl and any(_label_matches(lbl, tl) or _label_matches(tl, lbl) for lbl in labels):
                matched = t
                break
        if matched is None:
            return ApplicabilityEvaluation(
                allowed=False,
                review_required=False,
                reason="no_matching_conditional_target_for_resolved_substance",
                details={"resolved": labels},
            )
        dr = matched.get("dose_range")
        if dr is not None:
            if not dose_known or dose_mg_per_day is None:
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=True,
                    reason="dose_missing_review_required",
                    details={"substance": matched.get("substance_label_fr"), "required_unit": "mg/day", "range": dr},
                )
            try:
                dm = float(dose_mg_per_day)
            except Exception:
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=True,
                    reason="dose_invalid_review_required",
                    details={"dose_mg_per_day": dose_mg_per_day},
                )
            mn, mx = float(dr["min"]), float(dr["max"])
            if dm < mn or dm > mx:
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=False,
                    reason="dose_out_of_documented_range",
                    details={"dose_mg_per_day": dm, "range": dr},
                )
        cc_req = matched.get("clinical_contexts")
        if cc_req:
            if not clinical_context_known or clinical_context_codes is None:
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=True,
                    reason="clinical_context_missing_review_required",
                    details={"substance": matched.get("substance_label_fr"), "required_contexts": cc_req},
                )
            provided = {_norm_label(c) for c in (clinical_context_codes or [])}
            req_codes = {_norm_label(c.get("code")) for c in cc_req if isinstance(c, dict) and c.get("code")}
            if req_codes and not (provided & req_codes):
                return ApplicabilityEvaluation(
                    allowed=False,
                    review_required=False,
                    reason="clinical_context_not_documented_match",
                    details={"provided": list(provided), "required_codes": sorted(list(req_codes))},
                )
        return ApplicabilityEvaluation(allowed=True, review_required=False, reason="conditional_match_satisfied", details={})

    return ApplicabilityEvaluation(
        allowed=False,
        review_required=True,
        reason="unknown_scope_kind_review_required",
        details={"scope_kind": sk},
    )


def summarize_block_reason(triple: Dict[str, Any]) -> str:
    eff = effective_review_status(triple)
    if eff != "approved_active":
        return f"not_active_review_status:{eff}"
    app = triple.get("applicability")
    if app is None:
        return "not_active_missing_applicability"
    errs = validate_applicability_shape(app)
    if errs:
        return "not_active_invalid_applicability"
    return "active_candidate_if_context_satisfied"


# --------------------------------------------------------------------------
# Targeted RAG Safety Filter (ANSM Interaction Chunks Only)
# --------------------------------------------------------------------------
def is_unreviewed_ansm_interaction_rag_chunk(chunk: Dict[str, Any]) -> bool:
    """Return True iff chunk is an unreviewed ANSM interaction RAG chunk
    (e.g. ansm_thesaurus_* / section='Interactions' / thesaurus_ansm_2026.pdf).
    Does NOT blanket-block unrelated ANSM index content (ansm_index_*, section='Autre').
    """
    src = _norm_label(chunk.get("source_name") or chunk.get("source"))
    cid = str(chunk.get("chunk_id") or "").strip().lower()
    sec = _norm_label(chunk.get("section"))
    drug = _norm_label(chunk.get("drug"))
    fname = _norm_label(chunk.get("file"))

    is_ansm = (src == "ansm") or cid.startswith("ansm_")
    if not is_ansm:
        return False

    is_interaction_chunk = (
        cid.startswith("ansm_thesaurus")
        or sec == "interactions"
        or drug == "thesaurus_ansm"
        or fname == "thesaurus_ansm_2026.pdf"
    )
    if not is_interaction_chunk:
        return False

    # Only allow if explicitly carrying verified provenance + approved_active + valid applicability
    if (
        is_provenance_verified(chunk)
        and effective_review_status(chunk) == "approved_active"
        and isinstance(chunk.get("applicability"), dict)
        and not validate_applicability_shape(chunk.get("applicability"))
    ):
        return False

    return True


def filter_safe_rag_chunks(chunks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split RAG chunks into (safe_chunks, blocked_ansm_interaction_chunks)."""
    safe: List[Dict[str, Any]] = []
    blocked: List[Dict[str, Any]] = []
    for c in chunks or []:
        if is_unreviewed_ansm_interaction_rag_chunk(c):
            blocked.append(c)
        else:
            safe.append(c)
    return safe, blocked
