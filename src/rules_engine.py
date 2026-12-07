#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rules_engine.py - P3 deterministic symbolic rules engine for Pharmeazor.

Implements four rule families (explicit IF-THEN), returning explainable results:
  - Rule ID + rule family
  - IF condition evaluated
  - THEN decision
  - Entities concerned
  - Evidence/source IDs
  - Explanation
  - Status: PASS | FAIL | REVIEW

No LLM decisions. Deterministic only.

This module is intentionally conservative: when evidence is missing or conflicting,
results are REVIEW (or FAIL where the rule states invalid/substitution not allowed),
never inferred.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple
import re


STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_REVIEW = "REVIEW"


@dataclass
class RuleResult:
    rule_id: str
    rule_family: str
    if_condition: str
    then_decision: str
    entities: List[str]
    evidence_source_ids: List[str]
    explanation: str
    status: str

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # normalize lists
        d["entities"] = list(d.get("entities") or [])
        d["evidence_source_ids"] = list(d.get("evidence_source_ids") or [])
        # Required public contract: expose `family` (keep `rule_family` for backward compatibility)
        d["family"] = d.get("rule_family")
        return d


def _norm(s: Any) -> str:
    if s is None:
        return ""
    return " ".join(str(s).strip().split())


def _norm_lower(s: Any) -> str:
    s2 = _norm(s)
    # Strip accents for robust matching (e.g. paracétamol vs paracetamol)
    try:
        import unicodedata

        s2 = unicodedata.normalize("NFKD", s2)
        s2 = "".join(c for c in s2 if not unicodedata.combining(c))
    except Exception:
        pass
    return s2.lower()


def _evidence_ids_from_sources(sources: Optional[List[Dict[str, Any]]]) -> List[str]:
    """Build evidence/source IDs from provided source dicts.
    Accepts keys like: chunk_id, source_name/source, url, version_date, citation, provenance_id.
    """
    ids: List[str] = []
    for i, src in enumerate(sources or []):
        if not isinstance(src, dict):
            continue
        cid = src.get("chunk_id") or src.get("chunkId")
        pname = src.get("provenance_id") or src.get("provenanceId")
        sname = src.get("source_name") or src.get("source") or src.get("sourceName")
        url = src.get("url")
        vdate = src.get("version_date") or src.get("versionDate")
        if cid:
            ids.append(f"chunk_id:{cid}")
        if pname:
            ids.append(f"provenance:{pname}")
        if sname and url:
            ids.append(f"source:{sname}|{url}")
        elif sname:
            ids.append(f"source:{sname}")
        if vdate:
            ids.append(f"version_date:{vdate}")
        if not any([cid, pname, sname, url]):
            # fallback stable id
            ids.append(f"source_ref[{i}]")
    # de-dup preserve order
    seen = set()
    out = []
    for x in ids:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ----------------------------
# Rule family 1: Inheritance
# ----------------------------

def check_inheritance_rule(
    *,
    child_id: str,
    parent_id: str,
    child_type: str,
    parent_type: str,
    allowed_child_types_for_parent: Optional[List[str]] = None,
    permitted_properties: Optional[List[str]] = None,
    child_properties: Optional[List[str]] = None,
    ontology_constraints: Optional[Dict[str, Any]] = None,
    evidence_sources: Optional[List[Dict[str, Any]]] = None,
) -> RuleResult:
    """Inheritance (documented ontology rules), deterministic.

    IF: a child entity declares/appears under a parent relation AND the ontology permits
        inheritance for (parent_type -> child_type) and only permitted properties are passed down.
    THEN:
      - PASS if inheritance is permitted and no forbidden/unlisted properties are inherited.
      - FAIL if inheritance is attempted outside permitted types/properties (forbidden inheritance).
      - REVIEW if required ontology/evidence info is missing or ambiguous.
    """
    rule_id = "P3-INH-001"
    family = "Inheritance"
    child_id_n = _norm(child_id)
    parent_id_n = _norm(parent_id)
    child_type_n = _norm(child_type)
    parent_type_n = _norm(parent_type)

    allowed_child_types_for_parent = allowed_child_types_for_parent or []
    permitted_properties = set(permitted_properties or [])
    child_properties = list(child_properties or [])
    evidence_ids = _evidence_ids_from_sources(evidence_sources)

    if not child_id_n or not parent_id_n or not child_type_n or not parent_type_n:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=(
                "Child/parent identifiers and types are provided and ontology permission rules "
                "(allowed child types for parent type; permitted inherited properties) are available."
            ),
            then_decision="Inheritance decision requires complete inputs; otherwise REVIEW.",
            entities=[e for e in [child_id_n, parent_id_n, f"type:{child_type_n}", f"type:{parent_type_n}"] if e],
            evidence_source_ids=evidence_ids,
            explanation="Missing required inputs (child_id/parent_id/child_type/parent_type). Cannot evaluate inheritance deterministically.",
            status=STATUS_REVIEW,
        )

    if_condition = (
        f"parent_type='{parent_type_n}' may have child_type='{child_type_n}' "
        f"(allowed={allowed_child_types_for_parent if allowed_child_types_for_parent else 'NOT_SPECIFIED'}); "
        f"child_properties={child_properties}; permitted_inherited_properties={sorted(list(permitted_properties)) if permitted_properties else 'NOT_SPECIFIED'}."
    )

    if not allowed_child_types_for_parent:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (no ontology allowlist provided).",
            entities=[child_id_n, parent_id_n],
            evidence_source_ids=evidence_ids,
            explanation="Ontology does not specify allowed child types for this parent type in the provided context; cannot confirm permitted inheritance. Flagged for review.",
            status=STATUS_REVIEW,
        )

    if child_type_n not in allowed_child_types_for_parent:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (forbidden inheritance type).",
            entities=[child_id_n, parent_id_n],
            evidence_source_ids=evidence_ids,
            explanation=(
                f"Child type '{child_type_n}' is not permitted under parent type '{parent_type_n}' "
                f"per provided ontology constraints ({allowed_child_types_for_parent})."
            ),
            status=STATUS_FAIL,
        )

    # If permitted_properties not specified, we cannot validate property allowlist -> REVIEW
    if not permitted_properties and child_properties:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (permitted property list not specified).",
            entities=[child_id_n, parent_id_n],
            evidence_source_ids=evidence_ids,
            explanation="Child lists/proposes inherited properties but no permitted-property allowlist was provided; cannot verify 'only permitted properties' rule. Flagged for review.",
            status=STATUS_REVIEW,
        )

    forbidden = [p for p in child_properties if p not in permitted_properties]
    if forbidden:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (non-permitted properties would be inherited).",
            entities=[child_id_n, parent_id_n],
            evidence_source_ids=evidence_ids,
            explanation=(
                f"Properties not permitted for inheritance: {forbidden}. "
                f"Only these are permitted: {sorted(list(permitted_properties))}."
            ),
            status=STATUS_FAIL,
        )

    return RuleResult(
        rule_id=rule_id,
        rule_family=family,
        if_condition=if_condition,
        then_decision="PASS (inheritance permitted; only permitted properties).",
        entities=[child_id_n, parent_id_n],
        evidence_source_ids=evidence_ids,
        explanation="Inheritance is allowed for the given parent/child types and all listed properties are within the permitted set.",
        status=STATUS_PASS,
    )


# ----------------------------
# Rule family 2: Duplicate DCI
# ----------------------------

def check_duplicate_dci_rule(
    *,
    records: List[Dict[str, Any]],
    evidence_sources: Optional[List[Dict[str, Any]]] = None,
) -> List[RuleResult]:
    """Duplicate DCI detection.

    Input records (each dict) may include: entity_id, entity_type (e.g. 'DRUG','BRAND','PRODUCT'),
    dci (or dci_fr/dci), name, registration_number (optional), dosage/form optional context.

    IF: two or more records share the same normalized DCI.
    THEN:
      - For active-substance entities (entity_type == 'DRUG'): FAIL if multiple distinct DRUG-like substance entities
        claim the same DCI without a documented merge rule in evidence -> indicates potential duplicate substance entity (REVIEW/FAIL by policy).
        Here: if >=2 records of entity_type=='DRUG' share same DCI -> FAIL (duplicate active-substance entities).
      - For BRAND/PRODUCT records sharing DCI: PASS (expected), but we emit an informational PASS result describing grouping
        (distinct brands/registrations preserved). If records appear to be incorrectly typed as DRUG duplicates, handled above.
      - If DCI missing/empty for any record involved -> REVIEW.
    """
    family = "Duplicate DCI"
    evidence_ids = _evidence_ids_from_sources(evidence_sources)
    results: List[RuleResult] = []

    # group by normalized DCI
    groups: Dict[str, List[Dict[str, Any]]] = {}
    missing_dci_records: List[Dict[str, Any]] = []

    for r in records or []:
        dci = _norm_lower(r.get("dci") or r.get("dci_fr") or r.get("DCI"))
        if not dci:
            missing_dci_records.append(r)
            continue
        groups.setdefault(dci, []).append(r)

    if missing_dci_records:
        results.append(RuleResult(
            rule_id="P3-DDCI-001",
            rule_family=family,
            if_condition="Each record must provide a non-empty DCI (dci/dci_fr) to evaluate duplicate-DCI rules.",
            then_decision="REVIEW (missing DCI on one or more records).",
            entities=[_norm(r.get("entity_id")) for r in missing_dci_records if _norm(r.get("entity_id"))],
            evidence_source_ids=evidence_ids,
            explanation=(
                f"{len(missing_dci_records)} record(s) have missing/empty DCI; cannot conclusively check duplicates for them. "
                "Marking REVIEW per conservative policy."
            ),
            status=STATUS_REVIEW,
        ))

    for dci, recs in groups.items():
        entity_ids = [_norm(r.get("entity_id")) or "(no-id)" for r in recs]
        ent_types = [_norm(r.get("entity_type") or r.get("type") or "UNKNOWN") for r in recs]
        reg_numbers = [_norm(r.get("registration_number") or r.get("n_enregistrement") or "") for r in recs]

        # Count DRUG-type substance entities
        drug_recs = [r for r in recs if _norm_lower(r.get("entity_type") or r.get("type")) == "drug"]
        if len(drug_recs) >= 2:
            results.append(RuleResult(
                rule_id="P3-DDCI-002",
                rule_family=family,
                if_condition=(
                    f"Multiple records share normalized DCI='{dci}'. "
                    "Policy: there must be no duplicate active-substance (DRUG) entities for the same DCI."
                ),
                then_decision="FAIL (duplicate active-substance entities detected).",
                entities=entity_ids,
                evidence_source_ids=evidence_ids,
                explanation=(
                    f"Found {len(drug_recs)} DRUG-typed entities for the same DCI '{dci}': {entity_ids}. "
                    "This indicates duplicate active-substance entities; avoid creating/keeping duplicates."
                ),
                status=STATUS_FAIL,
            ))
            continue

        # If there are brands/products (non-DRUG) sharing same DCI, that's expected (preserve distinct registrations/brands)
        non_drug = [r for r in recs if _norm_lower(r.get("entity_type") or r.get("type")) != "drug"]
        if len(recs) >= 2 and len(non_drug) >= 2:
            results.append(RuleResult(
                rule_id="P3-DDCI-003",
                rule_family=family,
                if_condition=(
                    f"Multiple records share normalized DCI='{dci}' and include non-DRUG (brand/product/registration) entities."
                ),
                then_decision="PASS (same DCI across distinct brand/registration records; preserve them).",
                entities=entity_ids,
                evidence_source_ids=evidence_ids,
                explanation=(
                    f"Shared DCI '{dci}' across {len(recs)} record(s) (types={ent_types}, reg_nos={[rn or 'N/A' for rn in reg_numbers]}). "
                    "This is expected (same active substance, different brands/registrations); preserve distinct brand/registration records and do not merge into duplicate substance entities."
                ),
                status=STATUS_PASS,
            ))
            continue

        # Single record or mixed but only one drug and others? still OK
        if len(recs) == 1:
            results.append(RuleResult(
                rule_id="P3-DDCI-004",
                rule_family=family,
                if_condition=f"Exactly one record found for normalized DCI='{dci}'.",
                then_decision="PASS (no duplicate DCI group detected).",
                entities=entity_ids,
                evidence_source_ids=evidence_ids,
                explanation=f"Only one record ({entity_ids[0]}) for DCI '{dci}'; no duplicate group.",
                status=STATUS_PASS,
            ))
        else:
            results.append(RuleResult(
                rule_id="P3-DDCI-005",
                rule_family=family,
                if_condition=f"Records share normalized DCI='{dci}' (types={ent_types}).",
                then_decision="REVIEW (grouping present but composition not clearly drug-vs-brand; verify manually).",
                entities=entity_ids,
                evidence_source_ids=evidence_ids,
                explanation=(
                    "Group shares the same DCI but entity typing is mixed/unclear. Verify whether duplicates are substance entities or distinct registrations."
                ),
                status=STATUS_REVIEW,
            ))

    if not records:
        results.append(RuleResult(
            rule_id="P3-DDCI-000",
            rule_family=family,
            if_condition="A non-empty set of records is provided.",
            then_decision="REVIEW (no records provided).",
            entities=[],
            evidence_source_ids=evidence_ids,
            explanation="No records supplied to duplicate-DCI check.",
            status=STATUS_REVIEW,
        ))

    return results


# ----------------------------
# Rule family 3: Class/Pregnancy
# ----------------------------

def check_class_pregnancy_rule(
    *,
    substance_id: str,
    substance_label: Optional[str] = None,
    drug_class: Optional[str] = None,
    pregnancy_status: Optional[str] = None,  # e.g. 'contraindicated','caution','allowed','unknown'
    pregnancy_evidence: Optional[List[Dict[str, Any]]] = None,  # must be explicit documentary evidence items
    conflicting_evidence: bool = False,
    evidence_sources: Optional[List[Dict[str, Any]]] = None,
) -> RuleResult:
    """Class/Pregnancy rules (documented, explicit evidence only).

    Rules (deterministic):
      - IF no explicit documentary pregnancy_evidence is provided OR evidence is empty -> REVIEW (do not infer).
      - IF conflicting_evidence is True OR sources disagree -> REVIEW.
      - IF explicit evidence indicates contraindication for the class/substance in pregnancy -> FAIL (decision: contraindicated) but only when evidence supports it.
      - IF explicit evidence indicates allowed/compatible with stated conditions -> PASS with explicit caveats in explanation.
      - Never infer safety from missing data.
    """
    rule_id = "P3-CPREG-001"
    family = "Class/Pregnancy"
    sid = _norm(substance_id) or _norm(substance_label) or "(unknown-substance)"
    cls = _norm(drug_class) or "UNKNOWN_CLASS"
    pe = _norm_lower(pregnancy_status)

    ev_ids = _evidence_ids_from_sources(evidence_sources)
    # also include ids embedded in pregnancy_evidence entries
    for ev in pregnancy_evidence or []:
        if isinstance(ev, dict):
            ev_ids.extend(_evidence_ids_from_sources([ev]))
    # de-dup
    seen = set()
    ev_ids = [x for x in ev_ids if not (x in seen or seen.add(x))]

    if_condition = (
        f"substance='{sid}', class='{cls}', pregnancy_status_from_evidence='{pe or 'NOT_PROVIDED'}', "
        f"explicit_pregnancy_evidence_count={len(pregnancy_evidence or [])}, conflicting_evidence={bool(conflicting_evidence)}."
    )

    if not pregnancy_evidence or len(pregnancy_evidence) == 0:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (no explicit documentary pregnancy evidence).",
            entities=[sid, f"class:{cls}"],
            evidence_source_ids=ev_ids,
            explanation=(
                "No explicit documentary pregnancy evidence provided. Safety must not be inferred from missing data; "
                "result is flagged for review."
            ),
            status=STATUS_REVIEW,
        )

    if conflicting_evidence:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (conflicting pregnancy evidence).",
            entities=[sid, f"class:{cls}"],
            evidence_source_ids=ev_ids,
            explanation=(
                "Conflicting documentary evidence detected for pregnancy/class rule. "
                "No deterministic safety inference allowed; flagged for review."
            ),
            status=STATUS_REVIEW,
        )

    # Interpret explicit status only if evidence exists
    if pe in ("contraindicated", "contraindication", "ci", "contre_indique", "contre-indique"):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (pregnancy contraindication indicated by explicit evidence).",
            entities=[sid, f"class:{cls}"],
            evidence_source_ids=ev_ids,
            explanation=(
                "Explicit documentary evidence indicates pregnancy contraindication for this substance/class context. "
                "Decision recorded as contraindicated per evidence (not inferred)."
            ),
            status=STATUS_FAIL,
        )

    if pe in ("allowed", "compatible", "no_contraindication", "permitted"):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="PASS (explicit evidence indicates allowed/permitted in documented context).",
            entities=[sid, f"class:{cls}"],
            evidence_source_ids=ev_ids,
            explanation=(
                "Explicit documentary evidence indicates allowed/compatible status in the documented context. "
                "Always apply source conditions/trimester notes as written in evidence."
            ),
            status=STATUS_PASS,
        )

    if pe in ("caution", "precaution", "warning"):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (explicit evidence indicates caution/precaution).",
            entities=[sid, f"class:{cls}"],
            evidence_source_ids=ev_ids,
            explanation=(
                "Explicit documentary evidence indicates caution/precaution (not a clear allow/contraindication). "
                "Flagged for review/clinical validation."
            ),
            status=STATUS_REVIEW,
        )

    # Unknown/unspecified status despite having evidence entries -> REVIEW
    return RuleResult(
        rule_id=rule_id,
        rule_family=family,
        if_condition=if_condition,
        then_decision="REVIEW (pregnancy status not determinable from provided explicit evidence fields).",
        entities=[sid, f"class:{cls}"],
        evidence_source_ids=ev_ids,
        explanation=(
            "Explicit evidence entries exist but pregnancy_status is missing/unknown or not mappable. "
            "No inference made; flagged for review."
        ),
        status=STATUS_REVIEW,
    )


# ----------------------------
# Rule family 4: Substitution
# ----------------------------

def check_substitution_rule(
    *,
    product_a: Dict[str, Any],
    product_b: Dict[str, Any],
    evidence_sources: Optional[List[Dict[str, Any]]] = None,
) -> RuleResult:
    """Substitution/equivalence check (conservative).

    Product dict fields (use what is available): product_id, dci (or dci_fr), dosage, form (pharmaceutical form),
    registration_number (or n_enregistrement), registration_valid (bool or None), registration_evidence_ids (list).

    IF conditions (all required to declare interchangeability/equivalence under this rule):
      - same normalized DCI
      - same normalized dosage
      - same normalized pharmaceutical form
      - valid Algerian registration evidence exists for BOTH products (registration_valid True AND evidence present)
    THEN:
      - PASS only if all true.
      - FAIL if any required condition is false (do not declare interchangeable).
      - REVIEW if any required field is missing/unknown.
    """
    rule_id = "P3-SUB-001"
    family = "Substitution"

    def extract(p: Dict[str, Any], *keys: str) -> Any:
        for k in keys:
            if k in p and p[k] not in (None, ""):
                return p[k]
        return None

    a_id = _norm(extract(product_a or {}, "product_id", "id", "brand_id", "entity_id") or "PRODUCT_A")
    b_id = _norm(extract(product_b or {}, "product_id", "id", "brand_id", "entity_id") or "PRODUCT_B")

    a_dci = _norm_lower(extract(product_a or {}, "dci", "dci_fr", "DCI"))
    b_dci = _norm_lower(extract(product_b or {}, "dci", "dci_fr", "DCI"))
    a_dose = _norm_lower(extract(product_a or {}, "dosage", "dose"))
    b_dose = _norm_lower(extract(product_b or {}, "dosage", "dose"))
    a_form = _norm_lower(extract(product_a or {}, "form", "pharmaceutical_form", "forme"))
    b_form = _norm_lower(extract(product_b or {}, "form", "pharmaceutical_form", "forme"))

    a_reg_no = _norm(extract(product_a or {}, "registration_number", "n_enregistrement", "enregistrement"))
    b_reg_no = _norm(extract(product_b or {}, "registration_number", "n_enregistrement", "enregistrement"))
    a_reg_valid = extract(product_a or {}, "registration_valid", "registrationValid")
    b_reg_valid = extract(product_b or {}, "registration_valid", "registrationValid")
    a_reg_ev = extract(product_a or {}, "registration_evidence_ids", "registrationEvidenceIds") or []
    b_reg_ev = extract(product_b or {}, "registration_evidence_ids", "registrationEvidenceIds") or []
    if not isinstance(a_reg_ev, list):
        a_reg_ev = [str(a_reg_ev)] if a_reg_ev else []
    if not isinstance(b_reg_ev, list):
        b_reg_ev = [str(b_reg_ev)] if b_reg_ev else []

    ev_ids = _evidence_ids_from_sources(evidence_sources)

    missing = []
    if not a_dci or not b_dci:
        missing.append("DCI")
    if not a_dose or not b_dose:
        missing.append("dosage")
    if not a_form or not b_form:
        missing.append("pharmaceutical_form")
    if a_reg_valid is None or b_reg_valid is None:
        missing.append("registration_valid")
    if (a_reg_valid is True and len(a_reg_ev) == 0 and not a_reg_no) or (b_reg_valid is True and len(b_reg_ev) == 0 and not b_reg_no):
        # if marked valid but no evidence pointers/number, treat as weak evidence -> REVIEW later; note here
        pass

    if_condition = (
        "Substitution allowed only if: (same DCI) AND (same dosage) AND (same pharmaceutical form) AND "
        "(valid Algerian registration evidence for both products). "
        f"Observed: dci_match={a_dci==b_dci and bool(a_dci)}, dosage_match={a_dose==b_dose and bool(a_dose)}, "
        f"form_match={a_form==b_form and bool(a_form)}, "
        f"A(reg_valid={a_reg_valid}, reg_no={'set' if a_reg_no else 'missing'}, reg_ev_count={len(a_reg_ev)}), "
        f"B(reg_valid={b_reg_valid}, reg_no={'set' if b_reg_no else 'missing'}, reg_ev_count={len(b_reg_ev)})."
    )

    if missing:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="REVIEW (missing required fields).",
            entities=[a_id, b_id],
            evidence_source_ids=ev_ids,
            explanation=(
                f"Missing or unknown required fields for substitution check: {missing}. "
                "Cannot establish interchangeability; flagged for review."
            ),
            status=STATUS_REVIEW,
        )

    # check equality
    if not (a_dci == b_dci):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (different DCI).",
            entities=[a_id, b_id],
            evidence_source_ids=ev_ids,
            explanation=f"DCI differs: '{a_dci}' vs '{b_dci}'. Substitution/interchangeability not allowed.",
            status=STATUS_FAIL,
        )
    if not (a_dose == b_dose):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (different dosage).",
            entities=[a_id, b_id],
            evidence_source_ids=ev_ids,
            explanation=f"Dosage differs: '{a_dose}' vs '{b_dose}'. Substitution not allowed by rule.",
            status=STATUS_FAIL,
        )
    if not (a_form == b_form):
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL (different pharmaceutical form).",
            entities=[a_id, b_id],
            evidence_source_ids=ev_ids,
            explanation=f"Pharmaceutical form differs: '{a_form}' vs '{b_form}'. Substitution not allowed by rule.",
            status=STATUS_FAIL,
        )

    # registration evidence checks
    a_ok = (a_reg_valid is True) and (bool(a_reg_no) or len(a_reg_ev) > 0)
    b_ok = (b_reg_valid is True) and (bool(b_reg_no) or len(b_reg_ev) > 0)
    if not a_ok or not b_ok:
        return RuleResult(
            rule_id=rule_id,
            rule_family=family,
            if_condition=if_condition,
            then_decision="FAIL or REVIEW (insufficient valid Algerian registration evidence).",
            entities=[a_id, b_id],
            evidence_source_ids=ev_ids,
            explanation=(
                "Valid Algerian registration evidence is not established for both products "
                f"(A_ok={a_ok}, B_ok={b_ok}). Do not declare interchangeability."
            ),
            status=STATUS_REVIEW if (a_reg_valid is None or b_reg_valid is None) else STATUS_FAIL,
        )

    return RuleResult(
        rule_id=rule_id,
        rule_family=family,
        if_condition=if_condition,
        then_decision="PASS (same DCI, same dosage, same form, valid Algerian registration evidence for both).",
        entities=[a_id, b_id],
        evidence_source_ids=ev_ids + [f"reg_A:{a_reg_no or 'ev:'+','.join(a_reg_ev)}", f"reg_B:{b_reg_no or 'ev:'+','.join(b_reg_ev)}"],
        explanation=(
            "All substitution conditions satisfied by provided evidence: same DCI, same dosage, same pharmaceutical form (normalized) and "
            "valid Algerian registration evidence present for both products."
        ),
        status=STATUS_PASS,
    )