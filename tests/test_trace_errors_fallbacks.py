"""
test_trace_errors_fallbacks.py
Error, timeout, missing-field, serialization fault, and fallback tests
confirming strict distinction between success / failed / skipped / fallback.
"""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import rag_pipeline, reasoning_pipeline
from src.trace_exporter import (
    STEP_STATUS_FAILED,
    STEP_STATUS_FALLBACK,
    STEP_STATUS_SKIPPED,
    STEP_STATUS_SUCCESS,
    build_trace,
    export_trace_json,
    export_trace_markdown,
    normalize_retrieved_document,
    validate_trace_completeness,
)


def _synthetic_error_test_graph() -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    G.add_node("DRUG_03_diclofenac", type="Substance", label="diclofenac")
    G.add_node("DRUG_32_losartan", type="Substance", label="losartan")
    G.add_node("BRAND_VOLTARENE_TEST", type="Brand", label="Voltarene 50mg")
    G.add_node("CLS_anti_inflammatoires_non_steroidiens", type="Classe", label="AINS")
    G.add_node("CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii", type="Classe", label="ARA2")
    G.add_edge(
        "BRAND_VOLTARENE_TEST", "DRUG_03_diclofenac", key="CONTIENT||",
        predicate="CONTIENT", niveau="", population="", symmetric=False,
        evidence=[{"chunk_id": "miph_voltarene_001", "source": "MIPH Nomenclature", "tier": 2, "version_date": "2026-08-01", "citation": "VOLTARENE"}],
        n_evidence=1, best_tier=2, sources=["MIPH Nomenclature"],
    )
    G.add_edge(
        "DRUG_03_diclofenac", "CLS_anti_inflammatoires_non_steroidiens", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{"chunk_id": "ansm_classe_ains_0001", "source": "ANSM", "tier": 3, "version_date": "2024-06-07", "citation": "diclofenac"}],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    G.add_edge(
        "DRUG_32_losartan", "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{"chunk_id": "ansm_classe_ara2_0001", "source": "ANSM", "tier": 3, "version_date": "2024-06-07", "citation": "losartan"}],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    G.add_edge(
        "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii",
        "CLS_anti_inflammatoires_non_steroidiens",
        key="INTERAGIT_AVEC|precaution_emploi|",
        predicate="INTERAGIT_AVEC", niveau="precaution_emploi", population="", symmetric=True,
        evidence=[{
            "triple_id": "syn_err_ara2_ains",
            "chunk_id": "ansm_classe_ains_0004",
            "source": "ANSM", "tier": 3, "version_date": "2024-06-07",
            "citation": "Précaution d'emploi",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "provenance_status": "verified_direct",
            "review_status": "approved_active",
            "approval_ref": "TEST-ERR-FB",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "class_scope": {"subject_role": "ARA2", "object_role": "AINS"},
                "exclusions": [],
            },
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    return G


class _BrokenStrObject:
    def __str__(self):
        raise RuntimeError("broken __str__")


class TestTraceErrorsAndFallbacks(unittest.TestCase):
    def test_1_retrieval_fails_in_reasoning_records_failed_and_fallback(self):
        G = _synthetic_error_test_graph()
        with mock.patch.object(reasoning_pipeline, "hybrid_search", side_effect=TimeoutError("Chroma timeout")):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer Voltarene et Cozaar ?",
                use_llm=False,
                graph=G,
                include_trace=True,
                fallback_on_error=True,
            )

        trace = res["trace"]
        self.assertEqual(res["status"], "answered")
        step_map = {s["step"]: s["status"] for s in trace["steps"]}
        tool_map = {t["tool"]: t["status"] for t in trace["tools_used"]}
        self.assertEqual(step_map["retrieval"], STEP_STATUS_FAILED)
        self.assertEqual(tool_map["hybrid_search_v2"], STEP_STATUS_FAILED)
        self.assertTrue(any(e["stage"] == "retrieval" and "timeout" in e["message"].lower() for e in trace["errors"]))
        self.assertTrue(any(fb["stage"] == "retrieval" and fb["fallback_mode"] == "symbolic_graph_only" for fb in trace["fallbacks"]))

        audit = validate_trace_completeness(trace)
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["classification"], "failed_execution_stage")
        self.assertTrue(audit["honest_failure_recorded"])
        self.assertTrue(audit["fallback_activated"])

    def test_2_retrieval_fails_in_rag_with_fallback_on_error(self):
        with mock.patch.object(rag_pipeline, "hybrid_search", side_effect=OSError("index offline")):
            res = rag_pipeline.answer_question(
                "Quels sont les effets indésirables de l'ibuprofène ?",
                use_cache=False,
                include_trace=True,
                fallback_on_error=True,
            )

        trace = res["trace"]
        self.assertTrue(res["refused"])
        self.assertEqual(res["refusal_reason"], "retrieval_failed")
        self.assertEqual(trace["status"], "error")
        step_map = {s["step"]: s["status"] for s in trace["steps"]}
        self.assertEqual(step_map["retrieval"], STEP_STATUS_FAILED)
        self.assertEqual(step_map["deterministic_refusal_fallback"], STEP_STATUS_FALLBACK)
        audit = validate_trace_completeness(trace)
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["classification"], "failed_execution_stage")
        self.assertTrue(audit["honest_failure_recorded"])

    def test_3_graph_load_fails_skips_graph_reasoning_and_preserves_rag(self):
        fake_docs = [
            {
                "chunk_id": "ibuprofene_dailymed_ind_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "version_date": "2026-01-15",
                "section": "INDICATIONS",
                "drug": "ibuprofene",
                "text": "Pain relief.",
                "score": 0.039,
            }
        ]
        with mock.patch.object(reasoning_pipeline, "load_reasoning_graph", side_effect=RuntimeError("corrupt graph JSONL")):
            with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_docs):
                res = reasoning_pipeline.reason_and_answer(
                    "Quelles sont les indications de l'ibuprofène ?",
                    use_llm=False,
                    include_trace=True,
                    fallback_on_error=True,
                )

        trace = res["trace"]
        step_map = {s["step"]: s["status"] for s in trace["steps"]}
        self.assertEqual(step_map["graph_load"], STEP_STATUS_FAILED)
        self.assertEqual(step_map["graph_reasoning"], STEP_STATUS_SKIPPED)
        self.assertEqual(step_map["retrieval"], STEP_STATUS_SUCCESS)
        self.assertEqual(len(trace["documents_retrieved"]), 1)
        self.assertEqual(trace["fallbacks"][0]["stage"], "graph_load")
        self.assertEqual(trace["fallbacks"][0]["fallback_mode"], "empty_graph_rag_only")

    def test_4_llm_timeout_triggers_explicit_deterministic_fallback(self):
        G = _synthetic_error_test_graph()
        fake_docs = [
            {
                "chunk_id": "diclofenac_dailymed_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "version_date": "2026-01-10",
                "text": "Monitor renal function.",
                "score": 0.04,
            }
        ]
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_docs):
            with mock.patch.dict("os.environ", {"GROQ_API_KEY": "fake-key"}):
                with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("Groq API timed out")):
                    res = reasoning_pipeline.reason_and_answer(
                        "Peut-on associer Voltarene et Cozaar ?",
                        use_llm=True,
                        use_cache=False,
                        graph=G,
                        include_trace=True,
                        fallback_on_error=True,
                    )

        trace = res["trace"]
        self.assertEqual(res["status"], "answered")
        step_map = {s["step"]: s["status"] for s in trace["steps"]}
        tool_map = {t["tool"]: t["status"] for t in trace["tools_used"]}

        # LLM must be marked FAILED, deterministic fallback marked FALLBACK (never LLM success)
        self.assertEqual(step_map["answer_synthesis"], STEP_STATUS_FAILED)
        self.assertEqual(step_map["deterministic_fallback"], STEP_STATUS_FALLBACK)
        self.assertEqual(tool_map[f"groq_llm:{reasoning_pipeline.MODEL_NAME}"], STEP_STATUS_FAILED)
        self.assertEqual(tool_map["deterministic_synthesizer"], STEP_STATUS_FALLBACK)
        self.assertTrue(any(fb["fallback_mode"] == "deterministic_synthesis" for fb in trace["fallbacks"]))
        self.assertIn("regle_heritage_classe", res["answer"])

    def test_5_missing_required_doc_field_not_fabricated(self):
        norm = normalize_retrieved_document({"source_name": "ANPP"})
        self.assertIsNone(norm["chunk_id"])
        self.assertEqual(norm["source"], "ANPP")
        self.assertIsNone(norm["version_date"])
        self.assertIsNone(norm["score"])

        trace = build_trace(
            entities_resolved=[{"canonical_id": "DRUG_01_paracetamol"}],
            documents_retrieved=[norm],
            graph_paths=[],
            rules_triggered=[],
            tools_used=[{"tool": "hybrid_search_v2", "status": STEP_STATUS_SUCCESS}],
            steps=[{"step": "retrieval", "order": 1, "status": STEP_STATUS_SUCCESS}],
            final_answer="Réponse test.",
            status="answered",
            metadata={"empty_paths_expected": True},
        )
        audit = validate_trace_completeness(trace)
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["classification"], "missing_information")

    def test_6_json_and_markdown_serialization_survive_corrupt_or_circular_data(self):
        circular: dict = {"a": 1}
        circular["self"] = circular

        weird_trace = build_trace(
            entities_resolved=[{"canonical_id": "DRUG_01", "path_obj": Path("data/chunks.jsonl")}],
            documents_retrieved=[{"chunk_id": "c1", "source": "ANPP", "tags": {"z", "a"}}],
            graph_paths=[],
            rules_triggered=[],
            tools_used=[{"tool": "x", "status": STEP_STATUS_SUCCESS, "details": _BrokenStrObject(), "broken": _BrokenStrObject()}],
            steps=[{"step": "s1", "order": 1, "status": STEP_STATUS_SUCCESS}],
            errors=[{"stage": "test", "error_type": "Custom", "exc": ValueError("bad value")}],
            final_answer="OK",
            status="answered",
            metadata={"circular": circular, "empty_paths_expected": True},
        )

        json_txt = export_trace_json(weird_trace)
        parsed = json.loads(json_txt)
        self.assertEqual(parsed["metadata"]["circular"]["self"], "[CIRCULAR_REFERENCE]")
        self.assertIn("chunks.jsonl", parsed["entities_resolved"][0]["path_obj"])
        self.assertEqual(parsed["documents_retrieved"][0]["tags"], ["a", "z"])
        self.assertIn("UNRENDERABLE", parsed["tools_used"][0]["broken"])

        md_txt = export_trace_markdown(weird_trace)
        self.assertIn("## 1. Entités résolues", md_txt)
        self.assertIn("## 9. Réponse finale ancrée", md_txt)
        self.assertIn("UNRENDERABLE", md_txt)

    def test_7_default_reason_and_answer_propagates_exceptions_without_fallback(self):
        G = _synthetic_error_test_graph()
        with mock.patch.object(reasoning_pipeline, "hybrid_search", side_effect=TimeoutError("search down")):
            with self.assertRaises(TimeoutError):
                reasoning_pipeline.reason_and_answer(
                    "Peut-on associer Voltarene et Cozaar ?",
                    use_llm=False,
                    graph=G,
                    include_trace=True,
                )

        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=[]):
            with mock.patch.dict("os.environ", {"GROQ_API_KEY": ""}, clear=False):
                with mock.patch.object(reasoning_pipeline, "_load_dotenv"):
                    with self.assertRaises(EnvironmentError):
                        reasoning_pipeline.reason_and_answer(
                            "Peut-on associer Voltarene et Cozaar ?",
                            use_llm=True,
                            use_cache=False,
                            graph=G,
                        )

    def test_8_explicit_cli_fallback_flag_enables_recovery(self):
        import io
        from contextlib import redirect_stdout

        G = _synthetic_error_test_graph()
        with mock.patch.object(reasoning_pipeline, "load_reasoning_graph", return_value=G):
            with mock.patch.object(reasoning_pipeline, "hybrid_search", side_effect=TimeoutError("CLI search timeout")):
                # Without --fallback-on-error: exception must propagate
                with self.assertRaises(TimeoutError):
                    reasoning_pipeline.main([
                        "--query", "Peut-on associer Voltarene et Cozaar ?",
                        "--no-llm",
                        "--show-trace",
                    ])

                # With --fallback-on-error: CLI recovers with symbolic graph fallback & exit 0
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = reasoning_pipeline.main([
                        "--query", "Peut-on associer Voltarene et Cozaar ?",
                        "--no-llm",
                        "--fallback-on-error",
                        "--show-trace",
                        "--trace-format", "json",
                    ])
                self.assertEqual(rc, 0)
                out_s = buf.getvalue()
                json_part = out_s[out_s.index("{"):]
                parsed = json.loads(json_part)
                self.assertEqual(parsed["status"], "answered")
                self.assertEqual(parsed["fallbacks"][0]["fallback_mode"], "symbolic_graph_only")
                step_map = {s["step"]: s["status"] for s in parsed["steps"]}
                self.assertEqual(step_map["retrieval"], STEP_STATUS_FAILED)


if __name__ == "__main__":
    unittest.main()
