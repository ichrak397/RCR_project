"""agent_orchestrator.py
Week 6 (P3) Agent Orchestrator for Pharmeazor.

The agent coordinates the existing neuro-symbolic reasoning pipeline
(``src/reasoning_pipeline.py``) and its Phase A ANSM gating policy. It does not
replace the RAG, graph, rules or trace components: it plans a small number of
deterministic operations, executes them in order, records real execution
facts, and returns the S5 compatible contract plus an explicit ``agent_plan``.

Public entry point::

    run_agent(question: str, no_llm: bool = False) -> dict

``no_llm=False`` is the historical default (guided LLM synthesis when a Groq
key is available). ``no_llm=True`` uses only local deterministic components.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

try:
    from src import reasoning_pipeline as reasoning_pipeline
    from src.drug_resolver import (
        detect_section_targets,
        detect_source_filter,
        norm_latin,
    )
    from src.trace_exporter import (
        STEP_STATUS_FAILED,
        STEP_STATUS_SKIPPED,
        STEP_STATUS_SUCCESS,
        build_trace,
    )
except ImportError:  # pragma: no cover - direct src/ execution fallback
    import reasoning_pipeline as reasoning_pipeline  # type: ignore
    from drug_resolver import (  # type: ignore
        detect_section_targets,
        detect_source_filter,
        norm_latin,
    )
    from trace_exporter import (  # type: ignore
        STEP_STATUS_FAILED,
        STEP_STATUS_SKIPPED,
        STEP_STATUS_SUCCESS,
        build_trace,
    )

# ---------------------------------------------------------------------------
# Controlled vocabulary (never introduce alternative names)
# ---------------------------------------------------------------------------
STATUS_ANSWERED = "answered"
STATUS_OUT_OF_SCOPE = "out_of_scope"
STATUS_AMBIGUOUS = "ambiguous"
STATUS_NO_CONCLUSION = "no_conclusion"
STATUS_TOOL_ERROR = "tool_error"

VALID_STATUSES = {
    STATUS_ANSWERED,
    STATUS_OUT_OF_SCOPE,
    STATUS_AMBIGUOUS,
    STATUS_NO_CONCLUSION,
    STATUS_TOOL_ERROR,
}

STOP_REASON_COMPLETED = "completed"
STOP_REASON_REFUSED_OUT_OF_SCOPE = "refused_out_of_scope"
STOP_REASON_AMBIGUOUS = "ambiguous"
STOP_REASON_NO_SOURCE = "no_source"
STOP_REASON_TOOL_ERROR = "tool_error"
STOP_REASON_MAX_STEPS = "max_steps"

VALID_STOP_REASONS = {
    STOP_REASON_COMPLETED,
    STOP_REASON_REFUSED_OUT_OF_SCOPE,
    STOP_REASON_AMBIGUOUS,
    STOP_REASON_NO_SOURCE,
    STOP_REASON_TOOL_ERROR,
    STOP_REASON_MAX_STEPS,
}

STATUS_TO_STOP_REASON = {
    STATUS_OUT_OF_SCOPE: STOP_REASON_REFUSED_OUT_OF_SCOPE,
    STATUS_AMBIGUOUS: STOP_REASON_AMBIGUOUS,
    STATUS_NO_CONCLUSION: STOP_REASON_NO_SOURCE,
    STATUS_TOOL_ERROR: STOP_REASON_TOOL_ERROR,
    STATUS_ANSWERED: STOP_REASON_COMPLETED,
}

STEP_STATUS_PLANNED = "planned"
STEP_STATUS_COMPLETED = "completed"
STEP_STATUS_FAILED = "failed"
STEP_STATUS_STEP_SKIPPED = "skipped"

AGENT_VERSION = "week6_p3_agent_v1"
DEFAULT_MAX_STEPS = 6
MIN_MAX_STEPS = 2

# Actions exposed in agent_plan (stable names for P4/P5).
ACTION_VALIDATE = "validate_question"
ACTION_RUN_CORE = "run_reasoning_pipeline"
ACTION_REFUSE = "refuse_out_of_scope"
ACTION_ANALYZE_CROSS_SOURCE = "analyze_cross_source_evidence"
ACTION_CHECK_EQUIVALENTS = "check_recorded_equivalents"
ACTION_ANALYZE_CONFLICTS = "analyze_source_conflicts"
ACTION_CHECK_PATIENT_CONTEXT = "check_patient_context"
ACTION_FILTER_POPULATION = "filter_patient_population"

SAFETY_NOTICE = getattr(
    reasoning_pipeline,
    "SAFETY_NOTICE",
    (
        "L'absence d'une relation dans le graphe de connaissances Pharmeazor "
        "ne signifie jamais une absence de risque clinique."
    ),
)

SOURCE_HIERARCHY = (
    "Tier 1 ANPP (RCP/notices officiels algériens) > "
    "Tier 2 Nomenclature MIPH (identification) > "
    "Tier 3 EMA/ANSM/DailyMed (références institutionnelles) > "
    "Tier 4 Portails"
)

# ---------------------------------------------------------------------------
# Deterministic intent patterns
# ---------------------------------------------------------------------------
_PRESCRIPTION_OR_ADVICE_PATTERNS = (
    r"\bordonnance\b",
    r"\bprescri",
    r"\bprescription\b",
    r"\bque (?:dois|devrais)[- ]je (?:prendre|donner|prescrire)\b",
    r"\bque me conseillez[- ]vous\b",
    r"\bconseillez[- ]moi\b",
    r"\bdonnez[- ]moi\b",
    r"\bje veux (?:un|une) (?:m[ée]dicament|traitement|ordonnance)\b",
    r"\bquel (?:m[ée]dicament|traitement) (?:me )?conseill",
)

_PRICING_OR_ADMIN_PATTERNS = (
    r"\bprix\b",
    r"\btarif\b",
    r"\bremboursement\b",
    r"\btaux de remboursement\b",
    r"\bstock\b",
    r"\bdisponibilit[ée]\b",
    r"\bcode[- ]barre\b",
)

_CONFLICT_PATTERNS = (
    r"\bconflit",
    r"\bcontradiction",
    r"\bdivergence",
    r"\bhi[ée]rarchie\b",
    r"\bsource[s]? (?:officielle|prioritaire|fiable)",
)

_PATIENT_CONTEXT_PATTERNS: dict[str, tuple[str, ...]] = {
    "pregnancy": (
        r"\bgrossesse\b",
        r"\benceinte\b",
        r"\ballait",
        r"\btrimester?\b",
        r"\btrimestre\b",
        r"\bpregnan",
    ),
    "pediatric": (
        r"\benfant",
        r"\bp[ée]diatric",
        r"\bnourrisson",
        r"\bnouveau[- ]n[ée]",
        r"\baqumeldi\b",
        r"\bchild\b",
        r"\bchildren\b",
    ),
    "elderly": (
        r"\bpersonne [âa]g[ée]e\b",
        r"\b[ée]lderly\b",
        r"\bsujet [âa]g[ée]\b",
        r"\bplus de 65 ans\b",
        r"\bplus de 75 ans\b",
    ),
    "renal_impairment": (
        r"\binsuffisance r[ée]nale\b",
        r"\brenal impairment\b",
        r"\bclairance r[ée]nale\b",
        r"\bfonction r[ée]nale\b",
    ),
    "hepatic_impairment": (
        r"\binsuffisance h[ée]patique\b",
        r"\bhepatic impairment\b",
        r"\bfonction h[ée]patique\b",
    ),
}

_POPULATION_PEDIATRIC = (
    r"\benfant",
    r"\bp[ée]diatric",
    r"\bnourrisson",
    r"\bnouveau[- ]n[ée]",
    r"\baqumeldi\b",
    r"\bchild\b",
    r"\bchildren\b",
)

_POPULATION_ADULT = (
    r"\badulte",
    r"\bchez l'adulte\b",
    r"\badult\b",
)


def _norm(question: str) -> str:
    return norm_latin(question)


def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)


def _extract_patient_context(question: str) -> dict[str, Any]:
    """Extract only context explicitly present in the question (never inferred)."""
    q = _norm(question)
    found: dict[str, list[str]] = {}
    for code, patterns in _PATIENT_CONTEXT_PATTERNS.items():
        hits = sorted({m.group(0) for p in patterns for m in re.finditer(p, q, flags=re.I)})
        if hits:
            found[code] = hits

    # Explicit age: only flag elderly when the age is written in the question.
    for m in re.finditer(r"\b(\d{1,3})\s*ans\b", q):
        try:
            age = int(m.group(1))
        except ValueError:
            continue
        if age >= 65:
            found.setdefault("elderly", [])
            if m.group(0) not in found["elderly"]:
                found["elderly"].append(m.group(0))
        if age < 18:
            found.setdefault("pediatric", [])
            if m.group(0) not in found["pediatric"]:
                found["pediatric"].append(m.group(0))
    return found


def _extract_population(question: str) -> str | None:
    q = _norm(question)
    pediatric = _matches_any(q, _POPULATION_PEDIATRIC)
    adult = _matches_any(q, _POPULATION_ADULT)
    if pediatric and adult:
        return "mixed"
    if pediatric:
        return "pediatric"
    if adult:
        return "adult"
    return None


def _extract_intents(question: str, classification: dict[str, Any]) -> list[str]:
    q = _norm(question)
    intents: list[str] = []
    drug_ids = classification.get("drug_ids") or []

    interaction_kw = getattr(reasoning_pipeline, "INTERACTION_KEYWORDS", set())
    substitution_kw = getattr(reasoning_pipeline, "SUBSTITUTION_KEYWORDS", set())
    if len(drug_ids) >= 2 or any(term in q for term in interaction_kw):
        intents.append("interaction")
    if any(term in q for term in substitution_kw) or "equivalent" in q or "équivalent" in q:
        intents.append("equivalence")
    if (
        classification.get("source_filter") == "ansm"
        or _matches_any(q, _CONFLICT_PATTERNS)
    ):
        intents.append("conflict")
    if classification.get("patient_context"):
        intents.append("patient_context")
    if classification.get("population"):
        intents.append("population")
    return intents


def classify_question(question: Any) -> dict[str, Any]:
    """Deterministic scope / ambiguity / context classification.

    Uses only local project data (drug resolver, Phase A constants). It never
    calls an LLM and never invents entities.
    """
    result: dict[str, Any] = {
        "question": question,
        "valid": False,
        "validation_reason": None,
        "mentions": [],
        "drug_ids": [],
        "ambiguous": None,
        "source_filter": None,
        "section_targets": [],
        "is_clinical": False,
        "is_class_meta": False,
        "scope": "ambiguous",
        "scope_reason": "invalid_question",
        "patient_context": {},
        "population": None,
        "intents": [],
    }

    if not isinstance(question, str) or not question.strip():
        result["validation_reason"] = (
            "not_a_string" if not isinstance(question, str) else "empty_question"
        )
        return result

    result["valid"] = True
    q = question.strip()
    q_lat = _norm(q)

    try:
        parsed = reasoning_pipeline._extract_mentions_and_ambiguities(q)
    except Exception as exc:  # pragma: no cover - defensive
        result["scope"] = "tool_error"
        result["scope_reason"] = f"classification_error:{type(exc).__name__}"
        return result

    result["mentions"] = parsed.get("mentions") or []
    result["drug_ids"] = parsed.get("drug_ids") or []
    result["ambiguous"] = parsed.get("ambiguous")

    try:
        src_filter = detect_source_filter(q)
        targets, is_clinical = detect_section_targets(q)
    except Exception:  # pragma: no cover - defensive
        src_filter, targets, is_clinical = None, [], False
    result["source_filter"] = src_filter
    result["section_targets"] = targets
    result["is_clinical"] = is_clinical

    class_terms = getattr(reasoning_pipeline, "CLASS_OR_META_TERMS", set())
    result["is_class_meta"] = src_filter == "ansm" or any(t in q_lat for t in class_terms)

    context = _extract_patient_context(q)
    population = _extract_population(q)
    result["patient_context"] = context
    result["population"] = population

    if parsed.get("ambiguous") is not None:
        result["scope"] = "ambiguous"
        result["scope_reason"] = "ambiguous_name"
        return result

    no_rcp = getattr(reasoning_pipeline, "NO_CLINICAL_RCP_DRUGS", set())
    drug_ids = result["drug_ids"]
    clinical_words = ("notice", "rcp", "posologie", "effets", "contre", "indications")
    if drug_ids and set(drug_ids).issubset(no_rcp) and (
        is_clinical or any(w in q_lat for w in clinical_words)
    ):
        result["scope"] = "out_of_scope"
        result["scope_reason"] = "no_clinical_rcp"
        return result

    if _matches_any(q_lat, _PRESCRIPTION_OR_ADVICE_PATTERNS):
        result["scope"] = "out_of_scope"
        result["scope_reason"] = "prescription_or_advice_request"
        return result

    if _matches_any(q_lat, _PRICING_OR_ADMIN_PATTERNS):
        result["scope"] = "out_of_scope"
        result["scope_reason"] = "pricing_or_admin_request"
        return result

    if not drug_ids and not result["is_class_meta"]:
        result["scope"] = "out_of_scope"
        result["scope_reason"] = "no_catalogue_entity"
        return result

    result["scope"] = "in_scope"
    result["scope_reason"] = "catalogue_entity_or_class"
    result["intents"] = _extract_intents(q, result)
    return result


def _goal_for(classification: dict[str, Any]) -> str:
    scope = classification.get("scope")
    if scope == "ambiguous":
        return "Demander une clarification sans choisir arbitrairement une molécule."
    if scope == "out_of_scope":
        return "Refuser explicitement une demande hors du périmètre du corpus Pharmeazor."
    if scope == "tool_error":
        return "Signaler une erreur d'exécution sans produire de conclusion clinique."
    intents = classification.get("intents") or []
    if "interaction" in intents:
        return (
            "Rechercher une interaction réellement documentée et son niveau, "
            "sans contourner le verrouillage ANSM Phase A."
        )
    if "equivalence" in intents:
        return "Identifier uniquement les équivalences réellement enregistrées et documentées."
    if "conflict" in intents:
        return "Préserver et expliciter les conflits de sources ainsi que leur provenance."
    if "patient_context" in intents:
        return "Répondre en tenant compte du contexte patient explicitement fourni, sans extrapolation."
    if "population" in intents:
        return "Répondre pour la population demandée sans inférer d'équivalence entre populations."
    return "Répondre à la question en utilisant uniquement les sources vérifiées du corpus Pharmeazor."


def plan_question(
    question: str,
    *,
    classification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic planner. Returns goal + ordered planned operations."""
    c = classification if classification is not None else classify_question(question)

    steps: list[dict[str, Any]] = []

    def add(action: str) -> None:
        steps.append({"id": len(steps) + 1, "action": action})

    add(ACTION_VALIDATE)

    scope = c.get("scope")
    if scope == "ambiguous":
        add(ACTION_RUN_CORE)
    elif scope == "out_of_scope" and c.get("scope_reason") in {
        "prescription_or_advice_request",
        "pricing_or_admin_request",
    }:
        add(ACTION_REFUSE)
    elif scope == "tool_error":
        # No follow-up operation: execution will surface a tool_error.
        pass
    else:
        add(ACTION_RUN_CORE)
        intents = c.get("intents") or []
        if "interaction" in intents:
            add(ACTION_ANALYZE_CROSS_SOURCE)
        if "equivalence" in intents:
            add(ACTION_CHECK_EQUIVALENTS)
        if "conflict" in intents:
            add(ACTION_ANALYZE_CONFLICTS)
        if "patient_context" in intents:
            add(ACTION_CHECK_PATIENT_CONTEXT)
        if "population" in intents:
            add(ACTION_FILTER_POPULATION)

    return {
        "goal": _goal_for(c),
        "steps": steps,
        "classification": c,
    }


# ---------------------------------------------------------------------------
# Executor
# ---------------------------------------------------------------------------
class AgentExecutionError(RuntimeError):
    """Raised when an executed agent operation cannot complete safely."""


def _default_core_runner(
    question: str,
    *,
    no_llm: bool,
    clinical_context_codes: list[str] | None,
) -> dict[str, Any]:
    return reasoning_pipeline.reason_and_answer(
        question,
        k=5,
        use_llm=not no_llm,
        include_trace=True,
        fallback_on_error=True,
        clinical_context_codes=clinical_context_codes,
    )


def _trace_step_status(agent_status: str) -> str:
    if agent_status == STEP_STATUS_COMPLETED:
        return STEP_STATUS_SUCCESS
    if agent_status == STEP_STATUS_FAILED:
        return STEP_STATUS_FAILED
    return STEP_STATUS_SKIPPED


def _build_agent_trace(
    *,
    question: str,
    status: str,
    final_answer: str | None,
    classification: dict[str, Any],
    executed_steps: list[dict[str, Any]],
    tools_used: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    fallbacks: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
    documents: list[dict[str, Any]] | None = None,
    entities: list[dict[str, Any]] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    trace_steps = []
    for s in executed_steps:
        trace_steps.append({
            "step": s.get("action"),
            "order": s.get("id"),
            "status": _trace_step_status(str(s.get("status"))),
            "summary": s.get("summary", ""),
            "outputs_count": int(s.get("outputs_count", 0) or 0),
            **({"error": s["error"]} if s.get("error") else {}),
        })

    entity_entries = []
    for m in classification.get("mentions") or []:
        entity_entries.append({
            "canonical_id": m.get("canonical_id"),
            "dci_fr": m.get("dci_fr"),
            "canonical_dci": m.get("canonical_dci"),
            "surface": m.get("surface"),
            "match_type": m.get("match_type"),
            "status": m.get("status"),
        })
    if entities:
        entity_entries = entities

    meta = {
        "pipeline": "agent_orchestrator",
        "query": question,
        "safety_notice": SAFETY_NOTICE,
        "agent_version": AGENT_VERSION,
        "agent_status": status,
        **({"agent_scope": classification.get("scope")} if classification else {}),
        **({"agent_scope_reason": classification.get("scope_reason")} if classification else {}),
        **(extra_meta or {}),
    }
    return build_trace(
        entities_resolved=entity_entries,
        documents_retrieved=documents or [],
        graph_paths=[],
        rules_triggered=[],
        tools_used=tools_used,
        steps=trace_steps,
        conflicts=conflicts,
        final_answer=final_answer,
        status=status,
        errors=errors,
        fallbacks=fallbacks,
        metadata=meta,
    )


def _copy_trace_with_agent_meta(
    core_trace: dict[str, Any] | None,
    *,
    question: str,
    status: str,
    no_llm: bool,
    max_steps: int,
    stop_reason: str,
    plan_goal: str,
) -> dict[str, Any]:
    if not isinstance(core_trace, dict):
        return _build_agent_trace(
            question=question,
            status=status,
            final_answer=None,
            classification={},
            executed_steps=[],
            tools_used=[],
            errors=[],
            fallbacks=[],
            conflicts=[],
        )
    trace = dict(core_trace)
    meta = dict(trace.get("metadata") or {})
    meta["agent_orchestrator"] = {
        "version": AGENT_VERSION,
        "no_llm": no_llm,
        "max_steps": max_steps,
        "stop_reason": stop_reason,
        "goal": plan_goal,
    }
    trace["metadata"] = meta
    # Keep trace status/final_answer consistent with the agent contract.
    trace["status"] = status
    return trace


def _population_for_citation(chunk_id: str, cache: dict[str, str]) -> str:
    if chunk_id in cache:
        return cache[chunk_id]
    return "unspecified"


def _load_chunk_populations(chunk_ids: set[str]) -> dict[str, str]:
    """Read-only lookup of real population labels from data/chunks.jsonl."""
    wanted = {str(c) for c in chunk_ids if c}
    out: dict[str, str] = {}
    if not wanted:
        return out
    path = ROOT / "data" / "chunks.jsonl"
    if not path.exists():
        return out
    try:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                # Cheap pre-filter before JSON parsing.
                if not any(cid in line for cid in wanted):
                    continue
                import json as _json
                chunk = _json.loads(line)
                cid = str(chunk.get("chunk_id") or "")
                if cid in wanted:
                    out[cid] = str(chunk.get("population") or "unspecified")
    except (OSError, ValueError):
        return out
    return out


class AgentExecutor:
    def __init__(
        self,
        question: str,
        *,
        no_llm: bool,
        max_steps: int,
        plan: dict[str, Any],
        core_runner: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.question = question
        self.no_llm = no_llm
        self.max_steps = max_steps
        self.plan = plan
        self.classification: dict[str, Any] = plan.get("classification") or {}
        self.core_runner = core_runner or _default_core_runner

        self.core_result: dict[str, Any] | None = None
        self.core_trace: dict[str, Any] | None = None
        self.refusal_answer: str | None = None
        self.errors: list[dict[str, Any]] = []
        self.fallbacks: list[dict[str, Any]] = []
        self.executed_steps: list[dict[str, Any]] = []
        self.tool_entries: list[dict[str, Any]] = []
        self.executed_count = 0
        self.limit_reached = False
        self.step_failed = False

    # -- action implementations --------------------------------------------
    def _action_validate(self) -> dict[str, Any]:
        c = self.classification
        if c.get("valid"):
            summary = (
                f"Question validée. Portée={c.get('scope')} "
                f"({c.get('scope_reason')}); {len(c.get('drug_ids') or [])} entité(s) "
                f"résolue(s), {len(c.get('mentions') or [])} mention(s)."
            )
        else:
            summary = (
                "Question invalide ou vide: clarification demandée sans sélection "
                "arbitraire d'entité."
            )
        return {"summary": summary, "outputs_count": len(c.get("drug_ids") or [])}

    def _ambiguity_answer(self) -> str:
        amb = self.classification.get("ambiguous") or {}
        candidates = ", ".join(
            str(c.get("dci")) for c in (amb.get("candidates") or []) if c.get("dci")
        )
        warning = amb.get("warning") or "Plusieurs interprétations sont possibles."
        if candidates:
            return (
                f"{warning} Candidats possibles : {candidates}. "
                f"Veuillez préciser la molécule exacte.\n{SAFETY_NOTICE}"
            )
        return (
            "La question est ambiguë ou insuffisamment précise. "
            f"Veuillez préciser la molécule et la population concernées.\n{SAFETY_NOTICE}"
        )

    def _refusal_answer(self) -> str:
        reason = self.classification.get("scope_reason")
        if reason == "prescription_or_advice_request":
            return (
                "Cette demande relève d'une prescription, d'un conseil thérapeutique "
                "personnalisé ou d'une décision médicale. Pharmeazor ne prescrit pas et "
                "ne choisit pas de traitement. La question est hors du périmètre de "
                f"l'agent.\n{SAFETY_NOTICE}"
            )
        if reason == "pricing_or_admin_request":
            return (
                "Les informations de prix, tarif, remboursement, stock ou disponibilité "
                "commerciale ne figurent pas dans le périmètre documentaire de cet agent. "
                f"La question est hors du périmètre.\n{SAFETY_NOTICE}"
            )
        return (
            "La demande est hors du périmètre documentaire de Pharmeazor. "
            f"Aucune réponse n'a été inventée.\n{SAFETY_NOTICE}"
        )

    def _action_refuse(self) -> dict[str, Any]:
        self.refusal_answer = self._refusal_answer()
        self.tool_entries.append({
            "tool": "drug_resolver",
            "status": "success",
            "details": "classification déterministe de la portée",
            "count": len(self.classification.get("drug_ids") or []),
        })
        return {
            "summary": (
                f"Refus explicite ({self.classification.get('scope_reason')}); "
                "aucune recommandation improvisée."
            ),
            "outputs_count": 0,
        }

    def _action_run_core(self) -> dict[str, Any]:
        # Ambiguous questions are answered by the existing pipeline guardrail,
        # which records the real execution trace.
        codes = list(self.classification.get("patient_context") or {}) or None
        try:
            result = self.core_runner(
                self.question,
                no_llm=self.no_llm,
                clinical_context_codes=codes,
            )
        except Exception as exc:
            raise AgentExecutionError(
                f"reasoning_pipeline failure: {type(exc).__name__}: {exc}"
            ) from exc

        if not isinstance(result, dict):
            raise AgentExecutionError("reasoning_pipeline returned a non-dict result")

        self.core_result = result
        trace = result.get("trace")
        self.core_trace = trace if isinstance(trace, dict) else None
        status = result.get("status", "unknown")
        citations = result.get("citations") or []
        tools = (self.core_trace or {}).get("tools_used") or []
        self.tool_entries = list(tools)
        summary = (
            f"Pipeline existant exécuté: statut={status}, "
            f"{len(citations)} citation(s), {len(tools)} outil(s) réellement utilisé(s)."
        )
        return {"summary": summary, "outputs_count": len(citations)}

    def _action_analyze_cross_source(self) -> dict[str, Any]:
        core = self.core_result or {}
        findings = core.get("symbolic_findings") or []
        interaction_findings = [
            f for f in findings
            if f.get("rule") in (
                "traversee_interaction_directe",
                "regle_heritage_classe",
                "regle_doublon_dci",
            )
        ]
        conflicts = (self.core_trace or {}).get("conflicts") or []
        if interaction_findings:
            levels = sorted({
                str(f.get("niveau_ansm"))
                for f in interaction_findings
                if f.get("niveau_ansm")
            })
            summary = (
                f"{len(interaction_findings)} interaction(s) réellement documentée(s); "
                f"niveau(x) explicite(s)={levels or 'non renseigné'}. "
                "Aucun niveau n'a été inventé."
            )
        else:
            summary = (
                "Aucune interaction validée dans les preuves actives. "
                f"{len(conflicts)} conflit(s)/blocage(s) de provenance conservé(s), "
                "sans conclusion clinique inventée."
            )
        return {"summary": summary, "outputs_count": len(interaction_findings)}

    def _action_check_equivalents(self) -> dict[str, Any]:
        core = self.core_result or {}
        findings = [
            f for f in (core.get("symbolic_findings") or [])
            if f.get("rule") == "regle_substitution_equivalent"
        ]
        if findings:
            summary = (
                f"{len(findings)} groupe(s)/enregistrement(s) d'équivalents réellement "
                "documenté(s). Aucune équivalence non enregistrée n'a été inférée."
            )
        else:
            summary = (
                "Aucune équivalence enregistrée trouvée dans les preuves disponibles. "
                "Aucune équivalence n'a été inférée."
            )
        return {"summary": summary, "outputs_count": len(findings)}

    def _action_analyze_conflicts(self) -> dict[str, Any]:
        conflicts = (self.core_trace or {}).get("conflicts") or []
        provenance_preserved = all(
            isinstance(c, dict) for c in conflicts
        )
        summary = (
            f"{len(conflicts)} conflit(s)/blocage(s) conservé(s). "
            f"Hiérarchie documentée appliquée ({SOURCE_HIERARCHY}); "
            f"provenance préservée={provenance_preserved}."
        )
        return {"summary": summary, "outputs_count": len(conflicts)}

    def _action_check_patient_context(self) -> dict[str, Any]:
        ctx = self.classification.get("patient_context") or {}
        if ctx:
            summary = (
                "Contexte patient explicitement présent dans la question: "
                f"{', '.join(sorted(ctx))}. Aucun champ patient n'a été inventé."
            )
        else:
            summary = "Aucun contexte patient explicite détecté; aucune information ajoutée."
        return {"summary": summary, "outputs_count": len(ctx)}

    def _action_filter_population(self) -> dict[str, Any]:
        requested = self.classification.get("population")
        core = self.core_result or {}
        citations = core.get("citations") or []
        ids = {str(c.get("chunk_id")) for c in citations if c.get("chunk_id")}
        populations = _load_chunk_populations(ids)
        matching = []
        nonmatching = []
        for cid in sorted(ids):
            pop = populations.get(cid, "unspecified")
            if requested in (None, "mixed"):
                matching.append(cid)
            elif pop == requested:
                matching.append(cid)
            else:
                nonmatching.append(cid)
        summary = (
            f"Population demandée={requested or 'non spécifiée'}; "
            f"{len(matching)} citation(s) explicitement étiquetée(s) pour cette population, "
            f"{len(nonmatching)} citation(s) non étiquetée(s)/autre population. "
            "Aucune équivalence ni substitution entre populations n'a été inférée."
        )
        return {"summary": summary, "outputs_count": len(matching)}

    # -- orchestration ------------------------------------------------------
    def _dispatch(self, action: str) -> dict[str, Any]:
        if action == ACTION_VALIDATE:
            return self._action_validate()
        if action == ACTION_RUN_CORE:
            return self._action_run_core()
        if action == ACTION_REFUSE:
            return self._action_refuse()
        if action == ACTION_ANALYZE_CROSS_SOURCE:
            return self._action_analyze_cross_source()
        if action == ACTION_CHECK_EQUIVALENTS:
            return self._action_check_equivalents()
        if action == ACTION_ANALYZE_CONFLICTS:
            return self._action_analyze_conflicts()
        if action == ACTION_CHECK_PATIENT_CONTEXT:
            return self._action_check_patient_context()
        if action == ACTION_FILTER_POPULATION:
            return self._action_filter_population()
        raise AgentExecutionError(f"Unknown planned action: {action}")

    def execute(self) -> dict[str, Any]:
        planned = list(self.plan.get("steps") or [])
        terminal_status: str | None = None

        for index, step in enumerate(planned):
            if self.executed_count >= self.max_steps:
                self.limit_reached = True
                for rest in planned[index:]:
                    self.executed_steps.append({
                        **rest,
                        "status": STEP_STATUS_STEP_SKIPPED,
                        "summary": (
                            "Non exécutée: limite max_steps="
                            f"{self.max_steps} atteinte."
                        ),
                        "outputs_count": 0,
                    })
                break

            action = step.get("action")

            if terminal_status in (STATUS_OUT_OF_SCOPE, STATUS_AMBIGUOUS) and action not in {
                ACTION_VALIDATE,
                ACTION_REFUSE,
            }:
                self.executed_steps.append({
                    **step,
                    "status": STEP_STATUS_STEP_SKIPPED,
                    "summary": (
                        f"Non exécutée: arrêt terminal déjà atteint ({terminal_status})."
                    ),
                    "outputs_count": 0,
                })
                continue

            try:
                outcome = self._dispatch(str(action))
                self.executed_steps.append({
                    **step,
                    "status": STEP_STATUS_COMPLETED,
                    "summary": outcome.get("summary", ""),
                    "outputs_count": outcome.get("outputs_count", 0),
                })
                self.executed_count += 1
            except Exception as exc:
                self.executed_count += 1
                self.step_failed = True
                error = {
                    "stage": str(action),
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                }
                self.errors.append(error)
                self.executed_steps.append({
                    **step,
                    "status": STEP_STATUS_FAILED,
                    "summary": f"Échec de l'étape {action}: {type(exc).__name__}.",
                    "outputs_count": 0,
                    "error": f"{type(exc).__name__}: {exc}",
                })
                terminal_status = STATUS_TOOL_ERROR
                # Remaining steps are explicitly skipped.
                for rest in planned[index + 1:]:
                    self.executed_steps.append({
                        **rest,
                        "status": STEP_STATUS_STEP_SKIPPED,
                        "summary": "Non exécutée: échec d'exécution précédent.",
                        "outputs_count": 0,
                    })
                # If the failure consumed the last allowed step while planned
                # work remains, the execution limit was also reached. The
                # underlying tool_error is still preserved in status/errors.
                if self.executed_count >= self.max_steps and planned[index + 1:]:
                    self.limit_reached = True
                break

            if action == ACTION_RUN_CORE and self.core_result is not None:
                core_status = str(self.core_result.get("status") or "")
                if core_status in (STATUS_OUT_OF_SCOPE, STATUS_AMBIGUOUS):
                    terminal_status = core_status

        return self._assemble(terminal_status=terminal_status)

    def _assemble(self, *, terminal_status: str | None) -> dict[str, Any]:
        core = self.core_result or {}
        core_trace = self.core_trace or {}

        # Status priority: execution failure > core/classification status.
        if self.step_failed or terminal_status == STATUS_TOOL_ERROR:
            status = STATUS_TOOL_ERROR
        elif self.core_result is not None:
            raw_status = str(core.get("status") or "")
            status = raw_status if raw_status in VALID_STATUSES else STATUS_TOOL_ERROR
        elif self.refusal_answer is not None:
            status = STATUS_OUT_OF_SCOPE
        elif self.classification.get("scope") == "ambiguous":
            status = STATUS_AMBIGUOUS
        elif self.classification.get("scope") == "out_of_scope":
            status = STATUS_OUT_OF_SCOPE
        elif self.classification.get("scope") == "tool_error":
            status = STATUS_TOOL_ERROR
        else:
            status = STATUS_NO_CONCLUSION

        # Exact historical mapping first, then the execution limit overrides the
        # terminal reason whenever planned work remains unexecuted because the
        # limit was reached. The underlying status (answered, no_conclusion,
        # tool_error, ...) is preserved; only stop_reason reports the limit.
        if status in STATUS_TO_STOP_REASON:
            stop_reason = STATUS_TO_STOP_REASON[status]
        else:
            stop_reason = STOP_REASON_TOOL_ERROR
        if self.limit_reached:
            stop_reason = STOP_REASON_MAX_STEPS

        # Answer selection (never invent evidence).
        if status == STATUS_TOOL_ERROR:
            detail = self.errors[-1]["message"] if self.errors else "erreur inconnue"
            answer = (
                "Une erreur d'exécution a empêché de produire une réponse fiable. "
                f"Aucune conclusion clinique n'est fournie. Détail : {detail}\n"
                f"{SAFETY_NOTICE}"
            )
            if core.get("answer"):
                answer += (
                    "\n\nRéponse partielle du pipeline principal (non validée par "
                    f"l'agent) :\n{core['answer']}"
                )
        elif self.refusal_answer is not None:
            answer = self.refusal_answer
        elif status == STATUS_AMBIGUOUS:
            answer = core.get("answer") or self._ambiguity_answer()
        elif core.get("answer"):
            answer = str(core["answer"])
        elif status == STATUS_OUT_OF_SCOPE:
            answer = (
                "Aucun médicament du catalogue des 40 substances Pharmeazor n'a été "
                "reconnu dans cette question. Impossible de conclure sans source du "
                f"périmètre.\n{SAFETY_NOTICE}"
            )
        else:
            answer = (
                "Aucune relation n'a été trouvée dans les sources disponibles pour "
                f"répondre avec certitude.\n{SAFETY_NOTICE}"
            )

        if self.limit_reached:
            remaining = [
                s.get("action") for s in self.executed_steps
                if s.get("status") == STEP_STATUS_STEP_SKIPPED
            ]
            answer += (
                "\n\n[Limite d'exécution atteinte : "
                f"max_steps={self.max_steps}. Les étapes restantes "
                f"({', '.join(str(a) for a in remaining) or 'aucune'}) n'ont pas été "
                "exécutées. La réponse ci-dessus ne repose que sur les étapes "
                "réellement exécutées.]"
            )

        citations = list(core.get("citations") or [])
        conflicts = list(core_trace.get("conflicts") or [])
        tools_used = list(core_trace.get("tools_used") or [])
        if not tools_used:
            tools_used = list(self.tool_entries)

        # Trace selection.
        if self.core_trace is not None:
            trace = _copy_trace_with_agent_meta(
                self.core_trace,
                question=self.question,
                status=status,
                no_llm=self.no_llm,
                max_steps=self.max_steps,
                stop_reason=stop_reason,
                plan_goal=str(self.plan.get("goal") or ""),
            )
            trace["final_answer"] = answer
            trace["status"] = status
            if self.errors:
                trace["errors"] = list(trace.get("errors") or []) + self.errors
            if stop_reason == STOP_REASON_MAX_STEPS:
                meta = dict(trace.get("metadata") or {})
                meta["agent_orchestrator"] = {
                    **(meta.get("agent_orchestrator") or {}),
                    "max_steps_reached": True,
                    "executed_steps": self.executed_count,
                }
                trace["metadata"] = meta
        else:
            trace = _build_agent_trace(
                question=self.question,
                status=status,
                final_answer=answer,
                classification=self.classification,
                executed_steps=self.executed_steps,
                tools_used=tools_used,
                errors=self.errors,
                fallbacks=self.fallbacks,
                conflicts=conflicts,
            )
            # Keep the nested orchestrator metadata identical across normal and
            # early-refusal/agent-built traces (S6 and invalid questions). Only
            # real executed steps are reported; nothing is fabricated.
            meta = dict(trace.get("metadata") or {})
            orchestrator_meta = {
                "version": AGENT_VERSION,
                "no_llm": self.no_llm,
                "max_steps": self.max_steps,
                "stop_reason": stop_reason,
                "goal": self.plan.get("goal"),
            }
            if stop_reason == STOP_REASON_MAX_STEPS:
                orchestrator_meta["max_steps_reached"] = True
                orchestrator_meta["executed_steps"] = self.executed_count
            meta["agent_orchestrator"] = orchestrator_meta
            trace["metadata"] = meta

        # Agent plan: planned steps are immutable; executed steps reflect reality.
        steps_planned = [
            {"id": int(s["id"]), "action": str(s["action"]), "status": STEP_STATUS_PLANNED}
            for s in (self.plan.get("steps") or [])
        ]
        steps_executed = []
        for s in self.executed_steps:
            entry = {
                "id": int(s["id"]),
                "action": str(s["action"]),
                "status": str(s["status"]),
                "summary": str(s.get("summary") or ""),
            }
            steps_executed.append(entry)

        result: dict[str, Any] = {
            "answer": answer,
            "status": status,
            "citations": citations,
            "conflicts": conflicts,
            "tools_used": tools_used,
            "trace": trace,
            "agent_plan": {
                "goal": str(self.plan.get("goal") or ""),
                "steps_planned": steps_planned,
                "steps_executed": steps_executed,
                "stop_reason": stop_reason,
            },
            # Backward-compatible / useful context for P4 and P5.
            "query": self.question,
            "resolved_drugs": list(core.get("resolved_drugs") or self.classification.get("drug_ids") or []),
            "symbolic_findings": list(core.get("symbolic_findings") or []),
            "safety_notice": SAFETY_NOTICE,
            "errors": list(self.errors),
            "max_steps": self.max_steps,
            "no_llm": self.no_llm,
            "patient_context": dict(self.classification.get("patient_context") or {}),
            "population": self.classification.get("population"),
        }
        if self.core_result is not None and "population_check" in (self.core_result or {}):
            result["population_check"] = self.core_result["population_check"]
        return result


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def run_agent(
    question: str,
    no_llm: bool = False,
    *,
    max_steps: int = DEFAULT_MAX_STEPS,
    planner: Any | None = None,
    core_runner: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run the Pharmeazor agent and return the stable S5-compatible contract.

    Parameters
    ----------
    question:
        User question. Validated before any execution.
    no_llm:
        Historical default is ``False``. When ``True``, no LLM or network call
        is made by the agent; the deterministic planner and local components
        are used exclusively.
    max_steps:
        Hard execution limit (minimum 2). Unexecuted planned steps are marked
        ``skipped``. When the limit is reached, ``stop_reason`` becomes
        ``max_steps`` regardless of the underlying status (``answered``,
        ``no_conclusion``, ``tool_error``), which is preserved, and an explicit
        execution-limit message is appended to ``answer``.
    planner / core_runner:
        Optional dependency injection for deterministic unit tests. Production
        callers should omit them.

    Returns
    -------
    dict with mandatory keys: answer, status, citations, conflicts,
    tools_used, trace, agent_plan.
    """
    if isinstance(max_steps, bool) or not isinstance(max_steps, int):
        raise ValueError("max_steps must be an integer.")
    if max_steps < MIN_MAX_STEPS:
        raise ValueError(
            f"max_steps must be >= {MIN_MAX_STEPS} (validation + execution minimum)."
        )

    # Invalid questions still produce a controlled contract (no exception).
    if not isinstance(question, str) or not question.strip():
        classification = classify_question(question)
        plan = {
            "goal": _goal_for(classification),
            "steps": [
                {"id": 1, "action": ACTION_VALIDATE},
                {"id": 2, "action": ACTION_RUN_CORE},
            ],
            "classification": classification,
        }
        executor = AgentExecutor(
            question if isinstance(question, str) else "",
            no_llm=no_llm,
            max_steps=max_steps,
            plan=plan,
            core_runner=core_runner or _default_core_runner,
        )
        # Execute validation only; the core operation is explicitly skipped.
        executor.executed_steps.append({
            "id": 1,
            "action": ACTION_VALIDATE,
            "status": STEP_STATUS_COMPLETED,
            "summary": (
                "Question vide ou non textuelle: clarification demandée, "
                "aucune exécution du pipeline."
            ),
            "outputs_count": 0,
        })
        executor.executed_count = 1
        executor.executed_steps.append({
            "id": 2,
            "action": ACTION_RUN_CORE,
            "status": STEP_STATUS_STEP_SKIPPED,
            "summary": "Non exécutée: question invalide.",
            "outputs_count": 0,
        })
        classification["scope"] = "ambiguous"
        classification["scope_reason"] = "invalid_question"
        executor.classification = classification
        result = executor._assemble(terminal_status=STATUS_AMBIGUOUS)
        result["status"] = STATUS_AMBIGUOUS
        result["agent_plan"]["stop_reason"] = STOP_REASON_AMBIGUOUS
        result["answer"] = (
            "La question est vide ou n'est pas une chaîne de caractères valide. "
            f"Veuillez préciser votre question.\n{SAFETY_NOTICE}"
        )
        # Rebuild trace status/answer consistently for the invalid input case.
        if isinstance(result.get("trace"), dict):
            result["trace"]["status"] = STATUS_AMBIGUOUS
            result["trace"]["final_answer"] = result["answer"]
            meta = dict(result["trace"].get("metadata") or {})
            meta["agent_orchestrator"] = {
                **(meta.get("agent_orchestrator") or {}),
                "stop_reason": STOP_REASON_AMBIGUOUS,
            }
            result["trace"]["metadata"] = meta
        return result

    # Deterministic planning (the planner may be swapped in tests).
    classification = classify_question(question)
    if planner is not None:
        plan = planner.plan(question)
        if not isinstance(plan, dict) or "steps" not in plan:
            raise ValueError("planner.plan(question) must return a dict with 'steps'.")
        plan.setdefault("goal", _goal_for(classification))
        plan.setdefault("classification", classification)
    else:
        plan = plan_question(question, classification=classification)

    executor = AgentExecutor(
        question,
        no_llm=no_llm,
        max_steps=max_steps,
        plan=plan,
        core_runner=core_runner,
    )
    return executor.execute()


__all__ = [
    "run_agent",
    "classify_question",
    "plan_question",
    "AgentExecutor",
    "AgentExecutionError",
    "VALID_STATUSES",
    "VALID_STOP_REASONS",
    "STATUS_TO_STOP_REASON",
    "DEFAULT_MAX_STEPS",
]
