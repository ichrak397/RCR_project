"""
test_trace_completeness.py
Unit tests for trace completeness auditing (src/trace_exporter.py).
Uses synthetic fixtures only; never modifies protected ANSM datasets.
"""

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.trace_exporter import (
    STEP_STATUS_FAILED,
    STEP_STATUS_FALLBACK,
    STEP_STATUS_SKIPPED,
    STEP_STATUS_SUCCESS,
    audit_traces,
    build_trace,
    validate_trace_completeness,
)


def _valid_complete_trace() -> dict:
    return build_trace(
        entities_resolved=[
            {
                "canonical_id": "DRUG_03_diclofenac",
                "dci_fr": "Diclofénac",
                "surface": "voltarene",
                "match_type": "brand",
                "status": "exact",
            }
        ],
        documents_retrieved=[
            {
                "chunk_id": "diclofenac_dailymed_indications_001",
                "source": "FDA DailyMed",
                "version_date": "2026-01-15",
                "score": 0.041,
            }
        ],
        graph_paths=[
            {
                "rule": "regle_heritage_classe",
                "path": [
                    "BRAND_VOLTARENE",
                    "CONTIENT",
                    "DRUG_03_diclofenac",
                    "MEMBRE_DE",
                    "CLS_ains",
                    "INTERAGIT_AVEC",
                    "CLS_ara2",
                ],
                "relations": ["CONTIENT", "MEMBRE_DE", "INTERAGIT_AVEC"],
                "niveau_ansm": "precaution_emploi",
                "evidence_chunk_ids": ["ansm_classe_ains_0004"],
            }
        ],
        rules_triggered=[
            {
                "rule": "regle_heritage_classe",
                "conclusion": "Interaction héritée synthétique de test.",
                "niveau_ansm": "precaution_emploi",
                "evidence_chunk_ids": ["ansm_classe_ains_0004"],
            }
        ],
        tools_used=[
            {"tool": "graph_engine", "status": STEP_STATUS_SUCCESS, "count": 5},
            {"tool": "drug_resolver", "status": STEP_STATUS_SUCCESS, "count": 1},
            {"tool": "hybrid_search_v2", "status": STEP_STATUS_SUCCESS, "count": 1},
            {"tool": "symbolic_rules_adapter", "status": STEP_STATUS_SUCCESS, "count": 1},
            {"tool": "deterministic_synthesizer", "status": STEP_STATUS_SUCCESS, "count": 1},
        ],
        steps=[
            {"step": "graph_load", "order": 1, "status": STEP_STATUS_SUCCESS, "summary": "ok"},
            {"step": "entity_resolution", "order": 2, "status": STEP_STATUS_SUCCESS, "summary": "ok"},
            {"step": "retrieval", "order": 3, "status": STEP_STATUS_SUCCESS, "summary": "1 doc"},
            {"step": "graph_reasoning", "order": 4, "status": STEP_STATUS_SUCCESS, "summary": "1 path"},
            {"step": "answer_synthesis", "order": 5, "status": STEP_STATUS_SUCCESS, "summary": "ok"},
        ],
        conflicts=[],
        final_answer="Précaution d'emploi synthétique [FDA DailyMed | diclofenac_dailymed_indications_001].",
        status="answered",
        errors=[],
        fallbacks=[],
        metadata={"pipeline": "reasoning_pipeline", "query": "Voltarene et Cozaar ?"},
    )


class TestTraceCompleteness(unittest.TestCase):
    def test_1_complete_valid_trace_passes(self):
        trace = _valid_complete_trace()
        res = validate_trace_completeness(trace)
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual(res["classification"], "complete_trace")
        self.assertEqual(res["issues"], [])

    def test_2_missing_required_field_fails(self):
        for missing_key in (
            "entities_resolved",
            "documents_retrieved",
            "graph_paths",
            "rules_triggered",
            "tools_used",
            "steps",
        ):
            t = _valid_complete_trace()
            del t[missing_key]
            res = validate_trace_completeness(t)
            self.assertFalse(res["passed"], missing_key)
            self.assertEqual(res["verdict"], "FAIL")
            self.assertEqual(res["classification"], "missing_information")
            self.assertIn(missing_key, " ".join(res["issues"]))

    def test_3_unexpected_empty_required_collection_fails(self):
        # Empty steps -> FAIL
        t_empty_steps = _valid_complete_trace()
        t_empty_steps["steps"] = []
        res_steps = validate_trace_completeness(t_empty_steps)
        self.assertFalse(res_steps["passed"])
        self.assertEqual(res_steps["verdict"], "FAIL")

        # Answered run with empty documents, empty rules, empty paths -> FAIL
        t_empty_evidence = _valid_complete_trace()
        t_empty_evidence["documents_retrieved"] = []
        t_empty_evidence["rules_triggered"] = []
        t_empty_evidence["graph_paths"] = []
        t_empty_evidence["steps"][2]["status"] = STEP_STATUS_SKIPPED
        res_ev = validate_trace_completeness(t_empty_evidence)
        self.assertFalse(res_ev["passed"])
        self.assertEqual(res_ev["verdict"], "FAIL")
        self.assertEqual(res_ev["classification"], "unexpected_empty_result")

    def test_4_retrieved_doc_missing_chunk_id_or_source_fails(self):
        t_no_cid = _valid_complete_trace()
        t_no_cid["documents_retrieved"] = [{"chunk_id": "", "source": "FDA DailyMed"}]
        res1 = validate_trace_completeness(t_no_cid)
        self.assertFalse(res1["passed"])
        self.assertEqual(res1["classification"], "missing_information")

        t_no_src = _valid_complete_trace()
        t_no_src["documents_retrieved"] = [{"chunk_id": "abc_001", "source": None}]
        res2 = validate_trace_completeness(t_no_src)
        self.assertFalse(res2["passed"])
        self.assertEqual(res2["classification"], "missing_information")

    def test_5_truncated_or_inconsistent_trace_fails(self):
        # Explicit truncation marker in final_answer -> FAIL
        t_trunc = _valid_complete_trace()
        t_trunc["final_answer"] = "Réponse interrompue [TRUNCATED]"
        res_t = validate_trace_completeness(t_trunc)
        self.assertFalse(res_t["passed"])
        self.assertEqual(res_t["verdict"], "FAIL")
        self.assertEqual(res_t["classification"], "missing_information")

        # Truncated essential identifier (chunk_id ending with '...') -> FAIL
        t_id_trunc = _valid_complete_trace()
        t_id_trunc["documents_retrieved"][0]["chunk_id"] = "diclofenac_dailymed..."
        res_id = validate_trace_completeness(t_id_trunc)
        self.assertFalse(res_id["passed"])
        self.assertEqual(res_id["classification"], "missing_information")

        # Explicit metadata truncated=True -> FAIL
        t_meta_trunc = _valid_complete_trace()
        t_meta_trunc["metadata"]["truncated"] = True
        res_m = validate_trace_completeness(t_meta_trunc)
        self.assertFalse(res_m["passed"])
        self.assertEqual(res_m["classification"], "missing_information")

        # Path references rule not in rules_triggered + out-of-order steps -> FAIL
        t_inc = _valid_complete_trace()
        t_inc["rules_triggered"] = []
        t_inc["steps"][0]["order"] = 10
        res_i = validate_trace_completeness(t_inc)
        self.assertFalse(res_i["passed"])
        self.assertEqual(res_i["classification"], "inconsistent_trace")

    def test_6_legitimate_empty_graph_paths_or_tools_passes(self):
        # Legitimate RAG-only abstention / no graph paths found
        t_no_paths = build_trace(
            entities_resolved=[{"canonical_id": "DRUG_01_paracetamol"}],
            documents_retrieved=[],
            graph_paths=[],
            rules_triggered=[],
            tools_used=[
                {"tool": "graph_engine", "status": STEP_STATUS_SUCCESS, "count": 10},
                {"tool": "drug_resolver", "status": STEP_STATUS_SUCCESS, "count": 1},
                {"tool": "hybrid_search_v2", "status": STEP_STATUS_SUCCESS, "count": 0},
            ],
            steps=[
                {"step": "graph_load", "order": 1, "status": STEP_STATUS_SUCCESS},
                {"step": "entity_resolution", "order": 2, "status": STEP_STATUS_SUCCESS},
                {"step": "retrieval", "order": 3, "status": STEP_STATUS_SUCCESS},
                {"step": "abstention_check", "order": 4, "status": STEP_STATUS_SUCCESS},
            ],
            final_answer="Aucune relation trouvée dans le graphe.",
            status="no_conclusion",
            metadata={
                "empty_paths_expected": True,
                "empty_documents_expected": True,
                "retrieval_raw_count": 0,
            },
        )
        res1 = validate_trace_completeness(t_no_paths)
        self.assertTrue(res1["passed"], res1)
        self.assertEqual(res1["verdict"], "PASS")
        self.assertEqual(res1["classification"], "valid_empty_result")

        # Early out-of-scope guardrail before tools -> empty tools + empty paths PASS
        t_oos = build_trace(
            entities_resolved=[],
            documents_retrieved=[],
            graph_paths=[],
            rules_triggered=[],
            tools_used=[],
            steps=[{"step": "scope_guardrail", "order": 1, "status": STEP_STATUS_SUCCESS}],
            final_answer="Hors périmètre.",
            status="out_of_scope",
            metadata={"empty_paths_expected": True, "empty_tools_expected": True},
        )
        res2 = validate_trace_completeness(t_oos)
        self.assertTrue(res2["passed"], res2)
        self.assertEqual(res2["classification"], "valid_empty_result")

    def test_7_failed_execution_stage_explicitly_recorded_and_evaluated(self):
        t_fail = _valid_complete_trace()
        t_fail["documents_retrieved"] = []
        t_fail["errors"] = [{"stage": "retrieval", "error_type": "TimeoutError", "message": "BM25/Chroma timeout"}]
        t_fail["fallbacks"] = [{"stage": "retrieval", "reason": "timeout", "fallback_mode": "graph_only", "recovered": True}]
        t_fail["steps"][2] = {"step": "retrieval", "order": 3, "status": STEP_STATUS_FAILED, "error": "timeout"}
        t_fail["tools_used"][2] = {"tool": "hybrid_search_v2", "status": STEP_STATUS_FAILED, "error": "timeout"}

        res = validate_trace_completeness(t_fail)
        self.assertFalse(res["passed"])
        self.assertEqual(res["verdict"], "FAIL")
        self.assertEqual(res["classification"], "failed_execution_stage")
        self.assertTrue(res["honest_failure_recorded"])
        self.assertTrue(res["has_failed_stage"])
        self.assertTrue(res["fallback_activated"])

    def test_8_missing_evidence_disguised_as_success_fails(self):
        t_fake = _valid_complete_trace()
        t_fake["documents_retrieved"] = []
        # Step claims retrieval succeeded despite 0 documents and NO retrieval_raw_count=0
        t_fake["steps"][2] = {"step": "retrieval", "order": 3, "status": STEP_STATUS_SUCCESS}
        t_fake["errors"] = [{"stage": "retrieval", "error_type": "RuntimeError", "message": "silent failure"}]

        res = validate_trace_completeness(t_fake)
        self.assertFalse(res["passed"])
        self.assertEqual(res["verdict"], "FAIL")
        self.assertEqual(res["classification"], "inconsistent_trace")
        self.assertFalse(res["honest_failure_recorded"])

    def test_9_audit_traces_summary_k_over_n_and_percentage(self):
        t_pass_1 = _valid_complete_trace()
        t_pass_2 = copy.deepcopy(_valid_complete_trace())
        t_pass_2["graph_paths"] = []
        t_pass_2["rules_triggered"] = []
        t_pass_2["status"] = "no_conclusion"
        t_pass_2["metadata"]["empty_paths_expected"] = True

        t_fail_missing = _valid_complete_trace()
        del t_fail_missing["steps"]

        t_fail_stage = _valid_complete_trace()
        t_fail_stage["steps"][4]["status"] = STEP_STATUS_FAILED
        t_fail_stage["errors"] = [{"stage": "answer_synthesis", "error_type": "TimeoutError", "message": "LLM timeout"}]

        t_invalid_non_dict = None

        summary = audit_traces([t_pass_1, t_pass_2, t_fail_missing, t_fail_stage, t_invalid_non_dict])
        self.assertEqual(summary["total_traces"], 5)
        self.assertEqual(summary["pass_count"], 2)
        self.assertEqual(summary["fail_count"], 3)
        self.assertEqual(summary["summary"], "2/5")
        self.assertEqual(summary["completeness_percentage"], 40.0)

    def test_10_legitimate_ellipsis_prose_passes(self):
        t_quote = _valid_complete_trace()
        t_quote["final_answer"] = (
            "Selon le Thésaurus : « ...pour la spironolactone, ainsi qu'en cas d'hypokaliémie... »"
        )
        t_quote["rules_triggered"][0]["conclusion"] = "Extrait clinique complet…"
        res = validate_trace_completeness(t_quote)
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual(res["classification"], "complete_trace")

    def test_11_unexpected_vs_legitimate_empty_entities(self):
        # Answered trace with empty entities and no exemption -> FAIL
        t_bad = _valid_complete_trace()
        t_bad["entities_resolved"] = []
        t_bad["graph_paths"] = []
        t_bad["rules_triggered"] = []
        res_bad = validate_trace_completeness(t_bad)
        self.assertFalse(res_bad["passed"])
        self.assertEqual(res_bad["verdict"], "FAIL")
        self.assertEqual(res_bad["classification"], "unexpected_empty_result")

        # Answered class/meta query where entity resolution wasn't required -> PASS
        t_meta = _valid_complete_trace()
        t_meta["entities_resolved"] = []
        t_meta["graph_paths"] = []
        t_meta["rules_triggered"] = []
        t_meta["metadata"]["empty_entities_expected"] = True
        res_ok = validate_trace_completeness(t_meta)
        self.assertTrue(res_ok["passed"], res_ok)
        self.assertEqual(res_ok["verdict"], "PASS")

        # Legitimate out_of_scope / abstention without entities -> PASS
        t_nc = _valid_complete_trace()
        t_nc["entities_resolved"] = []
        t_nc["documents_retrieved"] = []
        t_nc["graph_paths"] = []
        t_nc["rules_triggered"] = []
        t_nc["status"] = "no_conclusion"
        t_nc["metadata"]["empty_paths_expected"] = True
        t_nc["metadata"]["empty_documents_expected"] = True
        res_nc = validate_trace_completeness(t_nc)
        self.assertTrue(res_nc["passed"], res_nc)
        self.assertEqual(res_nc["classification"], "valid_empty_result")


if __name__ == "__main__":
    unittest.main()
