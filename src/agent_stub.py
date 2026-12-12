"""agent_stub.py
Week 6 (P3) early Agent stub for P4/P5 integration.

The stub implements the exact public contract of ``src/agent_orchestrator.run_agent``
so that Streamlit (P4) and evaluation (P5) can start integration before the final
agent is merged. It is intentionally deterministic and never fabricates evidence:
it always returns ``status="no_conclusion"`` and ``stop_reason="no_source"`` with
empty citations/conflicts/tools, and labels itself explicitly as a stub.

The final agent lives in ``src/agent_orchestrator.py`` and uses the same contract.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

try:
    from src.trace_exporter import (
        STEP_STATUS_SUCCESS,
        build_trace,
    )
except ImportError:  # pragma: no cover
    from trace_exporter import (  # type: ignore
        STEP_STATUS_SUCCESS,
        build_trace,
    )

STUB_VERSION = "week6_p3_stub_v1"
STUB_ANSWER = (
    "[STUB] L'Agent Orchestrator Pharmeazor est en cours d'intégration. "
    "Aucune preuve clinique n'est fournie par ce stub. Utilisez le pipeline existant "
    "ou attendez le Agent final."
)


def run_agent(question: str, no_llm: bool = False) -> dict[str, Any]:
    """Return a contract-valid stub response (never fabricates evidence)."""
    valid_question = isinstance(question, str) and bool(question.strip())

    planned = [
        {"id": 1, "action": "stub_validate_question", "status": "planned"},
        {"id": 2, "action": "stub_return_contract", "status": "planned"},
    ]
    executed = [
        {
            "id": 1,
            "action": "stub_validate_question",
            "status": "completed",
            "summary": "Question reçue par le stub (aucune exécution clinique).",
        },
        {
            "id": 2,
            "action": "stub_return_contract",
            "status": "completed",
            "summary": "Contrat structurel retourné sans preuve inventée.",
        },
    ]

    trace = build_trace(
        entities_resolved=[],
        documents_retrieved=[],
        graph_paths=[],
        rules_triggered=[],
        tools_used=[],
        steps=[
            {
                "step": "stub_validate_question",
                "order": 1,
                "status": STEP_STATUS_SUCCESS,
                "summary": "Stub: validation structurelle uniquement.",
                "outputs_count": 0,
            },
            {
                "step": "stub_return_contract",
                "order": 2,
                "status": STEP_STATUS_SUCCESS,
                "summary": "Stub: réponse contractuelle sans preuve clinique.",
                "outputs_count": 0,
            },
        ],
        conflicts=[],
        final_answer=STUB_ANSWER,
        status="no_conclusion",
        errors=[],
        fallbacks=[
            {
                "stage": "agent",
                "reason": "early_stub_delivery",
                "fallback_mode": "stub_no_evidence",
                "recovered": False,
            }
        ],
        metadata={
            "pipeline": "agent_stub",
            "query": question if valid_question else "",
            "stub_version": STUB_VERSION,
            "synthetic_test_condition": True,
            "empty_entities_expected": True,
            "empty_documents_expected": True,
            "empty_paths_expected": True,
            "no_llm": no_llm,
            "agent_orchestrator": {
                "version": STUB_VERSION,
                "stub": True,
                "no_llm": no_llm,
                "max_steps": 2,
                "stop_reason": "no_source",
                "goal": "Exposer le contrat Agent sans preuve clinique inventée.",
            },
        },
    )

    return {
        "answer": STUB_ANSWER,
        "status": "no_conclusion",
        "citations": [],
        "conflicts": [],
        "tools_used": [],
        "trace": trace,
        "agent_plan": {
            "goal": "Exposer le contrat Agent sans preuve clinique inventée.",
            "steps_planned": planned,
            "steps_executed": executed,
            "stop_reason": "no_source",
        },
        "query": question if valid_question else "",
        "resolved_drugs": [],
        "symbolic_findings": [],
        # Same optional context fields as the final agent (empty by design).
        "patient_context": {},
        "population": None,
        "safety_notice": (
            "L'absence d'une relation dans le graphe de connaissances Pharmeazor "
            "ne signifie jamais une absence de risque clinique."
        ),
        "errors": [],
        "max_steps": 2,
        "no_llm": no_llm,
        "stub": True,
        "stub_version": STUB_VERSION,
    }


__all__ = ["run_agent", "STUB_VERSION"]
