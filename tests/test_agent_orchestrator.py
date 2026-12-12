"""
test_agent_orchestrator.py
Week 6 (P3) tests for the Agent Orchestrator contract.

The suite covers:
  * public contract and controlled enums;
  * the exact status -> stop_reason mapping;
  * direct / out-of-scope / ambiguous / no-conclusion / tool-error paths;
  * max_steps semantics (real and mocked planner);
  * no_llm determinism with no LLM/network access;
  * backward compatibility of the omitted `no_llm` argument;
  * trace consistency and Phase A provenance/gating preservation;
  * the 10 JSON fixtures and the early stub.

Run from the repository root:
    python -m unittest discover -s tests -p "test_agent_orchestrator.py" -v
"""

import inspect
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import agent_orchestrator as agent
from src import agent_stub
from src import reasoning_pipeline

FIXTURES_DIR = ROOT / "tests" / "fixtures"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ANSM_RECORDS_PATH = ROOT / "data" / "records" / "ansm_entries.jsonl"
MANDATORY_KEYS = {
    "answer",
    "status",
    "citations",
    "conflicts",
    "tools_used",
    "trace",
    "agent_plan",
}
TRACE_KEYS = {
    "entities_resolved",
    "documents_retrieved",
    "graph_paths",
    "rules_triggered",
    "tools_used",
    "steps",
    "conflicts",
    "final_answer",
    "status",
    "errors",
    "fallbacks",
    "metadata",
}
STEP_STATUSES = {"planned", "completed", "failed", "skipped"}


def _fake_trace(status="answered", answer="Réponse factice", conflicts=None):
    return {
        "entities_resolved": [],
        "documents_retrieved": [],
        "graph_paths": [],
        "rules_triggered": [],
        "tools_used": [],
        "steps": [],
        "conflicts": list(conflicts or []),
        "final_answer": answer,
        "status": status,
        "errors": [],
        "fallbacks": [],
        "metadata": {},
    }


def _fake_core(status="answered", answer="Réponse factice", citations=None, findings=None):
    citations = list(citations or [])
    return {
        "answer": answer,
        "status": status,
        "citations": citations,
        "resolved_drugs": [],
        "symbolic_findings": list(findings or []),
        "safety_notice": reasoning_pipeline.SAFETY_NOTICE,
        "trace": _fake_trace(status=status, answer=answer),
    }


def _load_fixture(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _load_source_records() -> dict:
    """Load real project evidence records keyed by chunk_id (read-only)."""
    records: dict = {}
    for path in (CHUNKS_PATH, ANSM_RECORDS_PATH):
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                chunk_id = str(record.get("chunk_id") or "")
                if chunk_id:
                    records[chunk_id] = record
    return records


def _executed_count(result: dict) -> int:
    """Number of steps that actually ran (completed or failed)."""
    return sum(
        1 for step in result["agent_plan"]["steps_executed"]
        if step["status"] in {"completed", "failed"}
    )


class _FixedPlanner:
    """Deterministic planner used to force a longer plan in max_steps tests."""

    def __init__(self, actions):
        self.actions = list(actions)

    def plan(self, question):
        return {
            "goal": "Tester la limite d'exécution.",
            "steps": [
                {"id": index + 1, "action": action}
                for index, action in enumerate(self.actions)
            ],
        }


class TestContractAndEnums(unittest.TestCase):
    def test_mandatory_fields_present_and_enums_valid(self):
        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            core_runner=lambda *a, **k: _fake_core(),
        )
        self.assertTrue(MANDATORY_KEYS.issubset(result.keys()))
        self.assertIn(result["status"], agent.VALID_STATUSES)
        self.assertIn(result["agent_plan"]["stop_reason"], agent.VALID_STOP_REASONS)
        self.assertEqual(result["trace"]["status"], result["status"])
        self.assertEqual(result["trace"]["final_answer"], result["answer"])
        self.assertEqual(result["trace"]["tools_used"], result["tools_used"])
        self.assertEqual(result["conflicts"], result["trace"]["conflicts"])
        self.assertTrue(TRACE_KEYS.issubset(result["trace"].keys()))

    def test_status_to_stop_reason_mapping_is_exact(self):
        expected = {
            "out_of_scope": "refused_out_of_scope",
            "ambiguous": "ambiguous",
            "no_conclusion": "no_source",
            "tool_error": "tool_error",
            "answered": "completed",
        }
        self.assertEqual(agent.STATUS_TO_STOP_REASON, expected)

    def test_steps_have_int_id_action_and_valid_status(self):
        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            core_runner=lambda *a, **k: _fake_core(),
        )
        plan = result["agent_plan"]
        self.assertIsInstance(plan["goal"], str)
        self.assertTrue(plan["steps_planned"])
        self.assertTrue(plan["steps_executed"])
        for step in plan["steps_planned"]:
            self.assertIsInstance(step["id"], int)
            self.assertIsInstance(step["action"], str)
            self.assertEqual(step["status"], "planned")
        for step in plan["steps_executed"]:
            self.assertIsInstance(step["id"], int)
            self.assertIsInstance(step["action"], str)
            self.assertIn(step["status"], STEP_STATUSES)
            self.assertIsInstance(step["summary"], str)

    def test_invalid_question_returns_controlled_contract(self):
        for bad in ("", "   ", None, 42):
            result = agent.run_agent(bad, no_llm=True)
            self.assertTrue(MANDATORY_KEYS.issubset(result.keys()))
            self.assertEqual(result["status"], "ambiguous")
            self.assertEqual(result["agent_plan"]["stop_reason"], "ambiguous")
            self.assertEqual(result["agent_plan"]["steps_executed"][-1]["status"], "skipped")
            # The nested orchestrator metadata is now consistent on this path too.
            meta = result["trace"]["metadata"]["agent_orchestrator"]
            self.assertEqual(meta["stop_reason"], "ambiguous")
            self.assertIs(meta["no_llm"], True)
            self.assertIn("max_steps", meta)
            self.assertTrue(meta["goal"])
            self.assertEqual(result["trace"]["status"], "ambiguous")
            self.assertEqual(result["trace"]["final_answer"], result["answer"])

    def test_max_steps_validation(self):
        for bad in (0, 1, -3, 2.5, "3", True):
            with self.assertRaises(ValueError):
                agent.run_agent("test", no_llm=True, max_steps=bad)


class TestExecutionPaths(unittest.TestCase):
    def test_tool_error_is_reported_without_clinical_conclusion(self):
        def broken(*args, **kwargs):
            raise RuntimeError("boom")

        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            core_runner=broken,
        )
        self.assertEqual(result["status"], "tool_error")
        self.assertEqual(result["agent_plan"]["stop_reason"], "tool_error")
        self.assertIn("Aucune conclusion clinique", result["answer"])
        self.assertTrue(result["errors"])
        self.assertTrue(result["trace"]["errors"])
        self.assertEqual(result["trace"]["status"], "tool_error")
        failed = [s for s in result["agent_plan"]["steps_executed"] if s["status"] == "failed"]
        self.assertEqual(len(failed), 1)
        self.assertTrue(
            all(s["status"] in {"completed", "failed", "skipped"}
                for s in result["agent_plan"]["steps_executed"])
        )

    def test_core_out_of_scope_maps_to_refused(self):
        result = agent.run_agent(
            "Peut-on associer Voltarene et Cozaar ?",
            no_llm=True,
            core_runner=lambda *a, **k: _fake_core(status="out_of_scope", answer="Refus"),
        )
        self.assertEqual(result["status"], "out_of_scope")
        self.assertEqual(result["agent_plan"]["stop_reason"], "refused_out_of_scope")

    def test_core_no_conclusion_maps_to_no_source(self):
        result = agent.run_agent(
            "Peut-on associer Voltarene et Cozaar ?",
            no_llm=True,
            core_runner=lambda *a, **k: _fake_core(status="no_conclusion"),
        )
        self.assertEqual(result["status"], "no_conclusion")
        self.assertEqual(result["agent_plan"]["stop_reason"], "no_source")

    def test_classification_refusals(self):
        pricing = agent.classify_question("Quel est le prix du Doliprane ?")
        self.assertEqual(pricing["scope"], "out_of_scope")
        self.assertEqual(pricing["scope_reason"], "pricing_or_admin_request")

        prescription = agent.classify_question("Dois-je prescrire du Doliprane ?")
        self.assertEqual(prescription["scope"], "out_of_scope")
        self.assertEqual(prescription["scope_reason"], "prescription_or_advice_request")

        ambiguity = agent.classify_question("Quelle est la posologie de l'amox ?")
        self.assertEqual(ambiguity["scope"], "ambiguous")
        self.assertEqual(ambiguity["scope_reason"], "ambiguous_name")

        unknown = agent.classify_question("Quelle est la posologie du remdesivir ?")
        self.assertEqual(unknown["scope"], "out_of_scope")
        self.assertEqual(unknown["scope_reason"], "no_catalogue_entity")


class TestMaxSteps(unittest.TestCase):
    def test_mocked_planner_marks_unexecuted_steps_skipped(self):
        class Planner:
            def plan(self, question):
                return {
                    "goal": "Tester la limite d'exécution.",
                    "steps": [
                        {"id": 1, "action": "validate_question"},
                        {"id": 2, "action": "run_reasoning_pipeline"},
                        {"id": 3, "action": "analyze_cross_source_evidence"},
                        {"id": 4, "action": "check_recorded_equivalents"},
                        {"id": 5, "action": "analyze_source_conflicts"},
                    ],
                }

        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            max_steps=2,
            planner=Planner(),
            core_runner=lambda *a, **k: _fake_core(),
        )
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["agent_plan"]["stop_reason"], "max_steps")
        self.assertIn("Limite d'exécution atteinte", result["answer"])
        self.assertLessEqual(_executed_count(result), 2)
        statuses = {s["id"]: s["status"] for s in result["agent_plan"]["steps_executed"]}
        self.assertEqual(statuses, {
            1: "completed",
            2: "completed",
            3: "skipped",
            4: "skipped",
            5: "skipped",
        })
        self.assertEqual(
            result["trace"]["metadata"]["agent_orchestrator"]["stop_reason"],
            "max_steps",
        )
        self.assertTrue(
            result["trace"]["metadata"]["agent_orchestrator"]["max_steps_reached"]
        )
        self.assertEqual(
            result["trace"]["metadata"]["agent_orchestrator"]["executed_steps"],
            _executed_count(result),
        )

    def test_max_steps_reached_with_no_conclusion_result(self):
        result = agent.run_agent(
            "Peut-on associer Voltarene et Cozaar ?",
            no_llm=True,
            max_steps=2,
            planner=_FixedPlanner([
                "validate_question",
                "run_reasoning_pipeline",
                "analyze_cross_source_evidence",
                "analyze_source_conflicts",
            ]),
            core_runner=lambda *a, **k: _fake_core(
                status="no_conclusion", answer="Aucune source validée."
            ),
        )
        self.assertEqual(result["status"], "no_conclusion")
        self.assertEqual(result["agent_plan"]["stop_reason"], "max_steps")
        self.assertIn("Limite d'exécution atteinte", result["answer"])
        # Underlying no-source answer must not be discarded.
        self.assertIn("Aucune source validée.", result["answer"])
        self.assertLessEqual(_executed_count(result), 2)
        statuses = {s["id"]: s["status"] for s in result["agent_plan"]["steps_executed"]}
        self.assertEqual(statuses, {
            1: "completed",
            2: "completed",
            3: "skipped",
            4: "skipped",
        })
        meta = result["trace"]["metadata"]["agent_orchestrator"]
        self.assertEqual(meta["stop_reason"], "max_steps")
        self.assertTrue(meta["max_steps_reached"])
        self.assertEqual(meta["executed_steps"], _executed_count(result))

    def test_max_steps_reached_with_tool_error_result(self):
        def broken(*args, **kwargs):
            raise RuntimeError("boom")

        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            max_steps=2,
            planner=_FixedPlanner([
                "validate_question",
                "run_reasoning_pipeline",
                "analyze_cross_source_evidence",
                "analyze_source_conflicts",
            ]),
            core_runner=broken,
        )
        self.assertEqual(result["status"], "tool_error")
        self.assertEqual(result["agent_plan"]["stop_reason"], "max_steps")
        self.assertIn("Limite d'exécution atteinte", result["answer"])
        # The underlying tool-error information is preserved.
        self.assertIn("Aucune conclusion clinique", result["answer"])
        self.assertTrue(result["errors"])
        self.assertLessEqual(_executed_count(result), 2)
        statuses = {s["id"]: s["status"] for s in result["agent_plan"]["steps_executed"]}
        self.assertEqual(statuses, {
            1: "completed",
            2: "failed",
            3: "skipped",
            4: "skipped",
        })
        meta = result["trace"]["metadata"]["agent_orchestrator"]
        self.assertEqual(meta["stop_reason"], "max_steps")
        self.assertTrue(meta["max_steps_reached"])
        self.assertEqual(meta["executed_steps"], _executed_count(result))

    def test_s2_no_conclusion_low_max_steps_reports_limit(self):
        fixture = _load_fixture(
            FIXTURES_DIR / "scenario_02_cross_source_interaction.json"
        )
        result = agent.run_agent(fixture["question"], no_llm=True, max_steps=2)
        self.assertEqual(result["status"], "no_conclusion")
        self.assertEqual(result["agent_plan"]["stop_reason"], "max_steps")
        self.assertIn("Limite d'exécution atteinte", result["answer"])
        self.assertLessEqual(_executed_count(result), 2)
        statuses = {s["id"]: s["status"] for s in result["agent_plan"]["steps_executed"]}
        self.assertEqual(statuses, {
            1: "completed",
            2: "completed",
            3: "skipped",
            4: "skipped",
        })
        # Underlying no-source / provenance information is preserved.
        self.assertEqual(result["citations"], [])
        conflict_types = {c.get("type") for c in result["conflicts"]}
        self.assertIn("unreviewed_ansm_interactions_gated", conflict_types)
        meta = result["trace"]["metadata"]["agent_orchestrator"]
        self.assertEqual(meta["stop_reason"], "max_steps")
        self.assertTrue(meta["max_steps_reached"])

    def test_no_message_when_plan_fits_in_limit(self):
        result = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            max_steps=6,
            core_runner=lambda *a, **k: _fake_core(),
        )
        self.assertEqual(result["agent_plan"]["stop_reason"], "completed")
        self.assertNotIn("Limite d'exécution atteinte", result["answer"])
        self.assertTrue(all(
            s["status"] != "skipped" for s in result["agent_plan"]["steps_executed"]
        ))


class TestNoLlmContract(unittest.TestCase):
    def test_omitted_no_llm_keeps_historical_default(self):
        default = inspect.signature(agent.run_agent).parameters["no_llm"].default
        self.assertIs(default, False)

        captured = {}

        def runner(question, *, no_llm, clinical_context_codes):
            captured["no_llm"] = no_llm
            captured["codes"] = clinical_context_codes
            return _fake_core()

        agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            core_runner=runner,
        )
        self.assertIs(captured["no_llm"], False)

        agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            core_runner=runner,
        )
        self.assertIs(captured["no_llm"], True)
        self.assertEqual(captured["codes"], [] if captured["codes"] is not None else None)

    def test_no_llm_is_deterministic_and_never_calls_llm_or_network(self):
        question = "Quelles sont les indications de l'ibuprofène ?"

        with mock.patch.object(
            reasoning_pipeline,
            "_synthesize_with_llm",
            side_effect=AssertionError("LLM synthesis must not be called with no_llm=True"),
        ), mock.patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("network access is forbidden with no_llm=True"),
        ):
            first = agent.run_agent(question, no_llm=True)
            second = agent.run_agent(question, no_llm=True)

        def stable_view(result):
            return {
                "answer": result["answer"],
                "status": result["status"],
                "citations": result["citations"],
                "conflicts": result["conflicts"],
                "tools_used": result["tools_used"],
                "agent_plan": result["agent_plan"],
                "resolved_drugs": result["resolved_drugs"],
                "symbolic_findings": result["symbolic_findings"],
            }

        self.assertEqual(stable_view(first), stable_view(second))
        self.assertEqual(first["trace"]["steps"], second["trace"]["steps"])

    def test_default_core_runner_maps_use_llm(self):
        question = "Quelles sont les indications de l'ibuprofène ?"
        with mock.patch.object(
            reasoning_pipeline, "reason_and_answer", return_value=_fake_core()
        ) as patched:
            agent._default_core_runner(
                question, no_llm=False, clinical_context_codes=None
            )
            kwargs = patched.call_args.kwargs
            self.assertIs(kwargs["use_llm"], True)
            self.assertIs(kwargs["include_trace"], True)
            self.assertIs(kwargs["fallback_on_error"], True)
            self.assertIsNone(kwargs["clinical_context_codes"])

            patched.reset_mock()
            agent._default_core_runner(
                question, no_llm=True, clinical_context_codes=["pregnancy"]
            )
            kwargs = patched.call_args.kwargs
            self.assertIs(kwargs["use_llm"], False)
            self.assertEqual(kwargs["clinical_context_codes"], ["pregnancy"])


class TestFixturesAndGating(unittest.TestCase):
    def test_fixture_files_are_complete_and_valid(self):
        files = sorted(FIXTURES_DIR.glob("scenario_*.json"))
        self.assertEqual(len(files), 10)
        seen_cases = set()
        for path in files:
            fixture = _load_fixture(path)
            self.assertEqual(fixture["scenario_id"], path.stem)
            self.assertTrue(fixture["question"].strip())
            self.assertIsInstance(fixture["max_steps"], int)
            self.assertGreaterEqual(fixture["max_steps"], 2)
            self.assertIs(fixture["no_llm"], True)
            # Scenario 09 intentionally reuses the scenario 03 question with a
            # lower max_steps, so uniqueness is (question, max_steps).
            case_key = (fixture["question"], fixture["max_steps"])
            self.assertNotIn(case_key, seen_cases)
            seen_cases.add(case_key)
            expected = fixture["expected"]
            self.assertIn(expected["status"], agent.VALID_STATUSES)
            self.assertIn(expected["stop_reason"], agent.VALID_STOP_REASONS)
            self.assertTrue(expected["required_actions"])

    def test_all_fixtures_match_real_agent_behaviour(self):
        files = sorted(FIXTURES_DIR.glob("scenario_*.json"))
        for path in files:
            fixture = _load_fixture(path)
            with self.subTest(scenario=fixture["scenario_id"]):
                result = agent.run_agent(
                    fixture["question"],
                    no_llm=fixture["no_llm"],
                    max_steps=fixture["max_steps"],
                )
                expected = fixture["expected"]

                self.assertTrue(MANDATORY_KEYS.issubset(result.keys()))
                self.assertEqual(result["status"], expected["status"])
                self.assertEqual(result["agent_plan"]["stop_reason"], expected["stop_reason"])
                self.assertGreaterEqual(len(result["citations"]), expected["min_citations"])
                if expected.get("max_citations") is not None:
                    self.assertLessEqual(
                        len(result["citations"]), expected["max_citations"]
                    )
                self.assertGreaterEqual(len(result["conflicts"]), expected["min_conflicts"])

                executed_actions = [
                    s["action"] for s in result["agent_plan"]["steps_executed"]
                ]
                for action in expected["required_actions"]:
                    self.assertIn(action, executed_actions)
                for action in expected["forbidden_actions"]:
                    self.assertNotIn(action, executed_actions)

                for action, status in (expected.get("skipped_statuses") or {}).items():
                    match = [
                        s for s in result["agent_plan"]["steps_executed"]
                        if s["action"] == action
                    ]
                    self.assertTrue(match, f"{action} absent from executed steps")
                    self.assertEqual(match[0]["status"], status)

                if expected.get("expected_rule"):
                    rules = {f.get("rule") for f in result["symbolic_findings"]}
                    self.assertIn(expected["expected_rule"], rules)
                if expected.get("expected_population"):
                    self.assertEqual(
                        result["population"], expected["expected_population"]
                    )

                for fragment in expected.get("answer_contains") or []:
                    self.assertIn(fragment, result["answer"])

                # Trace reflects the real execution, never an invented one.
                self.assertEqual(result["trace"]["status"], result["status"])
                self.assertEqual(result["trace"]["final_answer"], result["answer"])
                self.assertEqual(result["trace"]["conflicts"], result["conflicts"])
                self.assertEqual(result["trace"]["tools_used"], result["tools_used"])
                for citation in result["citations"]:
                    self.assertTrue(citation.get("chunk_id"))
                    self.assertTrue(citation.get("source"))

                # Phase A provenance/gating must be preserved verbatim.
                for conflict in result["conflicts"]:
                    self.assertIsInstance(conflict, dict)
                    if conflict.get("type", "").startswith("unreviewed_ansm"):
                        self.assertEqual(
                            conflict.get("resolution_status"), "blocked_phaseA"
                        )


class TestEvidenceGrounding(unittest.TestCase):
    """Resolve citations and rule evidence against real project records."""

    @classmethod
    def setUpClass(cls):
        cls.records = _load_source_records()

    def _assert_citations_grounded(self, citations):
        self.assertTrue(citations, "aucune citation à vérifier")
        for citation in citations:
            chunk_id = citation.get("chunk_id")
            self.assertIn(
                chunk_id, self.records,
                f"citation {chunk_id} absente des enregistrements réels",
            )
            record = self.records[chunk_id]
            self.assertEqual(citation.get("source"), record.get("source_name"))
            citation_version = citation.get("version_date")
            record_version = record.get("version_date")
            if citation_version and record_version:
                self.assertEqual(citation_version, record_version)
            self.assertTrue(
                (record.get("text") or "").strip(),
                f"enregistrement {chunk_id} vide",
            )

    def test_scenario_01_citations_resolve_to_real_records(self):
        fixture = _load_fixture(FIXTURES_DIR / "scenario_01_direct_question.json")
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self.assertEqual(result["status"], "answered")
        self.assertGreaterEqual(len(result["citations"]), 1)
        self._assert_citations_grounded(result["citations"])

    def test_scenario_10_population_filter_matches_real_records(self):
        fixture = _load_fixture(FIXTURES_DIR / "scenario_10_population.json")
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["population"], "pediatric")
        self.assertTrue(result["citations"])
        self._assert_citations_grounded(result["citations"])

        unique_ids = {c["chunk_id"] for c in result["citations"]}
        for chunk_id in unique_ids:
            population = self.records[chunk_id].get("population")
            self.assertEqual(
                population, "pediatric",
                f"{chunk_id} n'est pas étiqueté pediatric",
            )
            self.assertNotEqual(
                population, "adult", f"{chunk_id} ne doit pas être adult"
            )

        # The filter summary must report the real matching / nonmatching counts.
        matching = len(unique_ids)
        nonmatching = sum(
            1 for chunk_id in unique_ids
            if self.records[chunk_id].get("population") != "pediatric"
        )
        summaries = [
            step["summary"]
            for step in result["agent_plan"]["steps_executed"]
            if step["action"] == "filter_patient_population"
        ]
        self.assertEqual(len(summaries), 1)
        self.assertIn(f"{matching} citation(s) explicitement", summaries[0])
        self.assertIn(f"{nonmatching} citation(s) non", summaries[0])
        self.assertEqual(nonmatching, 0)

    def _assert_phase_a_blocked(self, result, expected_types):
        self.assertEqual(result["status"], "no_conclusion")
        self.assertEqual(result["citations"], [])
        conflict_types = {c.get("type") for c in result["conflicts"]}
        self.assertEqual(conflict_types, set(expected_types))
        for conflict in result["conflicts"]:
            self.assertEqual(conflict.get("resolution_status"), "blocked_phaseA")
            self.assertNotIn("niveau", conflict)
            self.assertNotIn("level", conflict)
        # Gated evidence must never become an active clinical conclusion.
        interaction_rules = {
            "traversee_interaction_directe",
            "regle_heritage_classe",
            "regle_doublon_dci",
        }
        for finding in result.get("symbolic_findings") or []:
            self.assertFalse(finding.get("niveau_ansm"))
            self.assertNotIn(finding.get("rule"), interaction_rules)

    def test_scenario_02_phase_a_exact_types(self):
        fixture = _load_fixture(
            FIXTURES_DIR / "scenario_02_cross_source_interaction.json"
        )
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self._assert_phase_a_blocked(result, {
            "unreviewed_ansm_interactions_gated",
            "unreviewed_ansm_rag_blocked",
        })

    def test_scenario_05_phase_a_exact_types(self):
        fixture = _load_fixture(
            FIXTURES_DIR / "scenario_05_source_conflict.json"
        )
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self._assert_phase_a_blocked(result, {
            "unreviewed_ansm_interactions_gated",
            "unreviewed_ansm_rag_blocked",
        })

    def test_scenario_08_phase_a_gated(self):
        fixture = _load_fixture(
            FIXTURES_DIR / "scenario_08_missing_source.json"
        )
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self._assert_phase_a_blocked(result, {
            "unreviewed_ansm_interactions_gated",
        })
        self.assertIn("Aucune relation", result["answer"])

    def test_scenario_06_refusal_has_consistent_orchestrator_metadata(self):
        fixture = _load_fixture(FIXTURES_DIR / "scenario_06_out_of_scope.json")
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self.assertEqual(result["status"], "out_of_scope")
        self.assertEqual(result["agent_plan"]["stop_reason"], "refused_out_of_scope")
        self.assertEqual(result["citations"], [])
        self.assertEqual(result["conflicts"], [])

        meta = result["trace"]["metadata"]["agent_orchestrator"]
        self.assertEqual(
            set(meta),
            {"version", "no_llm", "max_steps", "stop_reason", "goal"},
        )
        self.assertTrue(meta["version"])
        self.assertIs(meta["no_llm"], True)
        self.assertEqual(meta["max_steps"], fixture["max_steps"])
        self.assertEqual(meta["stop_reason"], "refused_out_of_scope")
        self.assertIn("Refuser", meta["goal"])
        # A completed refusal must not pretend the limit was reached.
        self.assertNotIn("max_steps_reached", meta)
        self.assertNotIn("executed_steps", meta)

        self.assertEqual(result["trace"]["status"], result["status"])
        self.assertEqual(result["trace"]["final_answer"], result["answer"])
        executed = result["agent_plan"]["steps_executed"]
        self.assertEqual(
            [(s["id"], s["action"], s["status"]) for s in executed],
            [
                (1, "validate_question", "completed"),
                (2, "refuse_out_of_scope", "completed"),
            ],
        )

    def test_scenario_04_patient_context_and_evidence(self):
        fixture = _load_fixture(
            FIXTURES_DIR / "scenario_04_patient_context.json"
        )
        result = agent.run_agent(
            fixture["question"], no_llm=True, max_steps=fixture["max_steps"]
        )
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["patient_context"], {"pregnancy": ["enceinte"]})
        self.assertIsNone(result["population"])

        context_steps = [
            step for step in result["agent_plan"]["steps_executed"]
            if step["action"] == "check_patient_context"
        ]
        self.assertEqual(len(context_steps), 1)
        self.assertIn("pregnancy", context_steps[0]["summary"])

        findings = [
            finding for finding in result["symbolic_findings"]
            if finding.get("rule") == "regle_classe_grossesse"
        ]
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertIn("24 semaines", finding["conclusion"])
        evidence = finding.get("evidence") or []
        evidence_ids = {entry.get("chunk_id") for entry in evidence}
        self.assertIn(
            "ansm_classe_anti_inflammatoires_non_steroidiens_0001", evidence_ids
        )
        self.assertIn(
            "ibuprofene_anpp_4_6_fertilite_grossesse_et_allaitement_001_p03",
            evidence_ids,
        )
        self._assert_citations_grounded(evidence)

        citation_ids = {c.get("chunk_id") for c in result["citations"]}
        for evidence_id in evidence_ids:
            self.assertIn(evidence_id, citation_ids)


class TestStub(unittest.TestCase):
    def test_stub_matches_contract_and_never_fabricates(self):
        for no_llm in (False, True):
            result = agent_stub.run_agent("Test stub", no_llm=no_llm)
            self.assertTrue(MANDATORY_KEYS.issubset(result.keys()))
            self.assertEqual(result["status"], "no_conclusion")
            self.assertEqual(result["agent_plan"]["stop_reason"], "no_source")
            self.assertEqual(result["citations"], [])
            self.assertEqual(result["conflicts"], [])
            self.assertEqual(result["tools_used"], [])
            self.assertTrue(result["stub"])
            self.assertIn("[STUB]", result["answer"])
            self.assertEqual(result["trace"]["status"], "no_conclusion")
            self.assertEqual(result["trace"]["final_answer"], result["answer"])
            self.assertEqual(result["trace"]["citations"] if "citations" in result["trace"] else [], [])

    def test_stub_and_final_agent_share_public_contract_fields(self):
        final = agent.run_agent(
            "Quelles sont les indications de l'ibuprofène ?",
            no_llm=True,
            core_runner=lambda *a, **k: _fake_core(),
        )
        stub = agent_stub.run_agent("Test stub", no_llm=True)
        self.assertTrue(MANDATORY_KEYS.issubset(final.keys()))
        self.assertTrue(MANDATORY_KEYS.issubset(stub.keys()))
        self.assertEqual(final["agent_plan"].keys(), stub["agent_plan"].keys())
        self.assertEqual(
            {key: type(value) for key, value in final["agent_plan"].items()},
            {key: type(value) for key, value in stub["agent_plan"].items()},
        )

        for result in (final, stub):
            self.assertIsInstance(result["answer"], str)
            self.assertIsInstance(result["status"], str)
            for field in ("citations", "conflicts", "tools_used"):
                self.assertIsInstance(result[field], list)
            self.assertIsInstance(result["trace"], dict)
            self.assertIn(result["status"], agent.VALID_STATUSES)

            plan = result["agent_plan"]
            self.assertIn(plan["stop_reason"], agent.VALID_STOP_REASONS)
            self.assertTrue(plan["goal"])
            self.assertTrue(plan["steps_planned"])
            self.assertTrue(plan["steps_executed"])
            self.assertEqual(
                {frozenset(step.keys()) for step in plan["steps_planned"]},
                {frozenset({"id", "action", "status"})},
            )
            self.assertEqual(
                {frozenset(step.keys()) for step in plan["steps_executed"]},
                {frozenset({"id", "action", "status", "summary"})},
            )
            self.assertEqual(result["trace"]["status"], result["status"])
            self.assertEqual(result["trace"]["final_answer"], result["answer"])

        # Optional context fields are aligned for a real drop-in integration.
        for key in (
            "query",
            "resolved_drugs",
            "symbolic_findings",
            "errors",
            "max_steps",
            "no_llm",
            "patient_context",
            "population",
        ):
            self.assertIn(key, final)
            self.assertIn(key, stub)
            self.assertEqual(type(final[key]), type(stub[key]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
