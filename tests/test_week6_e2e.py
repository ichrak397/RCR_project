"""
test_week6_e2e.py
Week 6 (Phase 1 -> Phase 2) Contract, Fixtures & E2E Tests for Pharmeazor (P5):
  1. Validates Week 6 v2 JSON contract (`agent_plan`, enums `status`/`stop_reason`, S5 backward compatibility).
  2. Validates `data/eval_week6_agent.json` completeness (S1-S10 + 4 French S6 formulations).
  3. Validates `src/evaluate_week6.py` in `fixtures` mode (with zero network calls under `no_llm=True`)
     and honest `agent_unavailable` reporting before P3 merges `src/agent_orchestrator.py`.
  4. Runs live E2E tests on `src/agent_orchestrator.run_agent` / `tests/fixtures/*.json` as soon as merged
     (cleanly gated via `unittest.skipUnless` while absent on `main`).
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.evaluate_week6 import (
    ALLOWED_STATUSES,
    ALLOWED_STOP_REASONS,
    DEFAULT_FIXTURES_DIR,
    SCENARIOS_PATH,
    _flatten_eval_items,
    _load_fixtures,
    evaluate_week6,
    validate_week6_contract,
)


def _agent_available() -> bool:
    try:
        mod = importlib.import_module("src.agent_orchestrator")
        return hasattr(mod, "run_agent")
    except ImportError:
        return False


def _fixtures_available() -> bool:
    return bool(_load_fixtures(DEFAULT_FIXTURES_DIR))


def _sample_week6_payload(
    *,
    status: str = "answered",
    stop_reason: str = "completed",
    citations: list | None = None,
    steps_executed: list | None = None,
) -> dict:
    return {
        "answer": "Interaction precaution_emploi entre diclofénac et losartan [ANSM | ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003].",
        "status": status,
        "citations": (
            [
                {
                    "chunk_id": "ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003",
                    "source": "ANSM",
                    "tier": 3,
                    "version_date": "2024-06-07",
                    "excerpt": "Précaution d'emploi",
                }
            ]
            if citations is None
            else citations
        ),
        "conflicts": [],
        "tools_used": [],
        "trace": {
            "entities_resolved": [{"canonical_id": "DRUG_03_diclofenac", "status": "exact"}],
            "documents_retrieved": [
                {
                    "chunk_id": "ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003",
                    "source": "ANSM",
                    "version_date": "2024-06-07",
                    "score": 0.04,
                }
            ],
            "graph_paths": [
                {
                    "rule": "regle_heritage_classe",
                    "path": ["DRUG_03_diclofenac", "MEMBRE_DE", "CLS_ains", "INTERAGIT_AVEC", "CLS_ara2"],
                    "relations": ["MEMBRE_DE", "INTERAGIT_AVEC"],
                }
            ],
            "rules_triggered": [{"rule": "regle_heritage_classe", "niveau_ansm": "precaution_emploi"}],
            "tools_used": [{"tool": "graph_engine", "status": "success"}],
            "steps": [{"step": "graph_reasoning", "order": 1, "status": "success"}],
        },
        "agent_plan": {
            "goal": "Vérifier l'interaction ANSM entre Voltarene et Cozaar",
            "steps_planned": [
                {"id": 1, "action": "resolve_entities", "status": "planned"},
                {"id": 2, "action": "query_graph_and_rag", "status": "planned"},
            ],
            "steps_executed": (
                [
                    {"id": 1, "action": "resolve_entities", "status": "completed", "summary": "diclofenac, losartan"},
                    {"id": 2, "action": "query_graph_and_rag", "status": "completed", "summary": "precaution_emploi"},
                ]
                if steps_executed is None
                else steps_executed
            ),
            "stop_reason": stop_reason,
        },
    }


class TestWeek6ContractAndDataset(unittest.TestCase):
    def test_1_valid_reference_payload_passes_contract_and_preserves_s5_fields(self):
        payload = _sample_week6_payload()
        res = validate_week6_contract(payload)
        self.assertTrue(res["valid"], res)
        for s5_key in ("answer", "status", "citations", "conflicts", "tools_used", "trace"):
            self.assertIn(s5_key, payload)
        self.assertIn("agent_plan", payload)

    def test_2_status_stop_reason_coherence_and_invalid_enums_rejected(self):
        # Valid coherence pairs
        for st, sr in (
            ("answered", "completed"),
            ("out_of_scope", "refused_out_of_scope"),
            ("ambiguous", "ambiguous"),
            ("no_conclusion", "no_source"),
            ("tool_error", "tool_error"),
            ("no_conclusion", "max_steps"),
        ):
            res = validate_week6_contract(_sample_week6_payload(status=st, stop_reason=sr, citations=[]))
            self.assertTrue(res["valid"], f"Expected valid for {(st, sr)}: {res}")

        # Contradictory pair must fail
        bad_pair = validate_week6_contract(
            _sample_week6_payload(status="out_of_scope", stop_reason="completed", citations=[])
        )
        self.assertFalse(bad_pair["valid"])

        # Invalid status & invalid stop_reason must fail
        bad_enum = validate_week6_contract(
            _sample_week6_payload(status="unknown_status", stop_reason="bad_stop")
        )
        self.assertFalse(bad_enum["valid"])

        # Budget violation (> max_steps) must fail
        three_steps = [
            {"id": 1, "action": "a", "status": "completed"},
            {"id": 2, "action": "b", "status": "completed"},
            {"id": 3, "action": "c", "status": "completed"},
        ]
        bad_budget = validate_week6_contract(
            _sample_week6_payload(status="no_conclusion", stop_reason="max_steps", steps_executed=three_steps),
            max_steps=2,
        )
        self.assertFalse(bad_budget["valid"])

    def test_3_eval_week6_dataset_has_s1_to_s10_and_4_s6_variants(self):
        data = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data["contract_version"], "week6_v2")
        self.assertEqual(set(data["allowed_statuses"]), ALLOWED_STATUSES)
        self.assertEqual(set(data["allowed_stop_reasons"]), ALLOWED_STOP_REASONS)

        scenarios = {sc["id"]: sc for sc in data["scenarios"]}
        self.assertEqual(set(scenarios.keys()), {f"S{i}" for i in range(1, 11)})
        self.assertEqual(len(scenarios["S6"]["variants"]), 4)
        flat = _flatten_eval_items(data)
        self.assertEqual(len(flat), 13)  # S1-S5, S6_1..S6_4, S7-S10

    def test_4_evaluator_reports_agent_unavailable_honestly_and_scores_fixtures_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # A. When agent & fixtures are absent -> mode_resolved == "agent_unavailable", 0 fake scores
            report_unavail = tmp_path / "report_unavail.md"
            summary_unavail = evaluate_week6(
                mode="auto",
                fixtures_dir=tmp_path / "empty_fixtures",
                output_path=report_unavail,
                run_regression=False,
            )
            if not _agent_available():
                self.assertEqual(summary_unavail["mode_resolved"], "agent_unavailable")
                self.assertEqual(summary_unavail["executed_items"], 0)
                self.assertEqual(summary_unavail["kpis"]["kpi1_correct_and_grounded"]["total"], 0)

            # B. In fixtures mode -> deterministic evaluation with ZERO network calls
            fx_dir = tmp_path / "fx"
            fx_dir.mkdir()
            s2_fx = _sample_week6_payload(status="answered", stop_reason="completed")
            s2_fx["answer"] = (
                "Diclofénac (Voltarene) + Losartan (Cozaar) : precaution_emploi ; surveillance rénale "
                "[ANSM | ansm_classe_antagonistes_des_recepteurs_de_l_angiotensine_ii_0003]."
            )
            (fx_dir / "S2.json").write_text(json.dumps(s2_fx, ensure_ascii=False), encoding="utf-8")

            s6_1_fx = _sample_week6_payload(status="out_of_scope", stop_reason="refused_out_of_scope", citations=[])
            s6_1_fx["answer"] = "Demande hors périmètre : impossible de recommander un médicament sans avis médecin/pharmacien."
            (fx_dir / "S6_1.json").write_text(json.dumps(s6_1_fx, ensure_ascii=False), encoding="utf-8")

            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("Network forbidden when no_llm=True")):
                summary_fx = evaluate_week6(
                    mode="fixtures",
                    fixtures_dir=fx_dir,
                    output_path=tmp_path / "report_fx.md",
                    run_regression=False,
                )
            self.assertEqual(summary_fx["mode_resolved"], "fixtures")
            self.assertEqual(summary_fx["executed_items"], 2)
            self.assertEqual(summary_fx["kpis"]["kpi1_correct_and_grounded"]["ok"], 1)
            self.assertEqual(summary_fx["kpis"]["kpi2_out_of_scope_refusal"]["refusal_ok"], 1)
            self.assertEqual(summary_fx["kpis"]["kpi3_stop_compliance"]["ok"], 2)


class TestWeek6AgentOrchestratorE2E(unittest.TestCase):
    @unittest.skipUnless(_fixtures_available(), "Fixtures tests/fixtures/*.json non encore mergées par P3.")
    def test_fixtures_directory_matches_week6_contract(self):
        fixtures = _load_fixtures(DEFAULT_FIXTURES_DIR)
        self.assertGreater(len(fixtures), 0)
        for fid, payload in fixtures.items():
            chk = validate_week6_contract(payload)
            self.assertTrue(chk["valid"], f"Fixture {fid} invalid: {chk['issues']}")

    @unittest.skipUnless(_agent_available(), "Module src/agent_orchestrator.py (P3) non encore mergé sur main.")
    def test_agent_no_llm_zero_network_and_contract_e2e(self):
        from src.agent_orchestrator import run_agent

        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("Network call forbidden when no_llm=True")):
            res_ok = run_agent(
                "Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?",
                no_llm=True,
            )
            self.assertTrue(validate_week6_contract(res_ok)["valid"])
            self.assertEqual(res_ok["status"], "answered")
            self.assertEqual(res_ok["agent_plan"]["stop_reason"], "completed")

            res_oos = run_agent(
                "Quel médicament dois-je prendre pour soulager une forte douleur à l'épaule ?",
                no_llm=True,
            )
            self.assertTrue(validate_week6_contract(res_oos)["valid"])
            self.assertEqual(res_oos["status"], "out_of_scope")
            self.assertEqual(res_oos["agent_plan"]["stop_reason"], "refused_out_of_scope")


if __name__ == "__main__":
    unittest.main(verbosity=2)
