"""
test_trace_integration.py
End-to-end integration tests exercising real pipeline trace generation,
JSON/Markdown export parity, completeness auditing, and CLI --show-trace.
"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import rag_pipeline, reasoning_pipeline
from src.trace_exporter import (
    audit_traces,
    export_trace_json,
    export_trace_markdown,
    validate_trace_completeness,
)


def _synthetic_integration_graph() -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    G.add_node("DRUG_03_diclofenac", type="Substance", label="diclofenac")
    G.add_node("DRUG_32_losartan", type="Substance", label="losartan")
    G.add_node("CLS_anti_inflammatoires_non_steroidiens", type="Classe", label="AINS")
    G.add_node("CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii", type="Classe", label="ARA2")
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
            "triple_id": "syn_int_ara2_ains",
            "chunk_id": "ansm_classe_ains_0004",
            "source": "ANSM", "tier": 3, "version_date": "2024-06-07",
            "citation": "Précaution d'emploi",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "provenance_status": "verified_direct",
            "review_status": "approved_active",
            "approval_ref": "TEST-INT-TRACE",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "class_scope": {"subject_role": "ARA2", "object_role": "AINS"},
                "exclusions": [],
            },
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    return G


class TestTraceIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real_graph = reasoning_pipeline.load_reasoning_graph()

    def test_1_integration_normal_query_real_retrieval_deterministic_json_md_parity(self):
        # Exercises real graph + real hybrid_search retrieval on a safe DailyMed-backed query
        res = reasoning_pipeline.reason_and_answer(
            "Quelles sont les indications de l'ibuprofène ?",
            k=4,
            use_llm=False,
            graph=self.real_graph,
            include_trace=True,
        )
        self.assertEqual(res["status"], "answered")
        trace = res["trace"]

        json_out = export_trace_json(trace)
        md_out = export_trace_markdown(trace)
        loaded = json.loads(json_out)

        # JSON & Markdown reflect identical underlying trace
        self.assertEqual(loaded["final_answer"], res["answer"])
        self.assertEqual(loaded["status"], "answered")
        self.assertIn(res["resolved_drugs"][0], md_out)
        self.assertIn(loaded["documents_retrieved"][0]["chunk_id"], md_out)

        audit = validate_trace_completeness(trace)
        self.assertTrue(audit["passed"], audit)

    def test_2_integration_empty_graph_paths_ansm_fail_closed_real_graph(self):
        # NOTE: On `main`, ANSM interactions in triples_ansm_interactions.jsonl are active
        # (no branch-local p3-foreign Phase A review gating; test_reasoning_w4.py & test_week5_integration.py
        # require Voltarene+Cozaar -> status="answered", niveau_ansm="precaution_emploi").
        # Preserve the contract check here for a real graph pair with empty graph_paths & no_conclusion:
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=[]):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer paracétamol et amoxicilline ? Quel est le niveau d'interaction ANSM ?",
                k=3,
                use_llm=False,
                graph=self.real_graph,
                include_trace=True,
            )
        self.assertEqual(res["status"], "no_conclusion")
        trace = res["trace"]
        self.assertEqual(trace["graph_paths"], [])
        self.assertEqual(len(trace["documents_retrieved"]), 0)
        audit = validate_trace_completeness(trace)
        self.assertTrue(audit["passed"], audit)
        self.assertEqual(audit["classification"], "valid_empty_result")

    def test_3_integration_missing_optional_fields_and_multiple_docs(self):
        multi_docs = [
            {
                "chunk_id": "ibuprofene_dailymed_indications_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "section": "1 INDICATIONS AND USAGE",
                "text": "Ibuprofen tablets are indicated for relief of mild pain.",
                # version_date & score intentionally absent
            },
            {
                "chunk_id": "ibuprofene_ema_indications_001",
                "source_name": "EMA",
                "tier": 3,
                "version_date": "2026-03-01",
                "section": "4.1 Therapeutic indications",
                "text": "Symptomatic treatment of fever and pain.",
                "score": 0.031,
            },
        ]
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=multi_docs):
            res = reasoning_pipeline.reason_and_answer(
                "Quelles sont les indications de l'ibuprofène ?",
                use_llm=False,
                graph=self.real_graph,
                include_trace=True,
            )

        trace = res["trace"]
        self.assertEqual(len(trace["documents_retrieved"]), 2)
        self.assertIsNone(trace["documents_retrieved"][0]["version_date"])
        self.assertIsNone(trace["documents_retrieved"][0]["score"])
        self.assertEqual(trace["documents_retrieved"][1]["score"], 0.031)
        md_out = export_trace_markdown(trace)
        self.assertIn("ibuprofene_dailymed_indications_001", md_out)
        self.assertIn("ibuprofene_ema_indications_001", md_out)
        self.assertTrue(validate_trace_completeness(trace)["passed"])

    def test_4_integration_failed_stage_and_fallback_audit(self):
        G = _synthetic_integration_graph()
        with mock.patch.object(reasoning_pipeline, "hybrid_search", side_effect=RuntimeError("search crashed")):
            res_fb = reasoning_pipeline.reason_and_answer(
                "Peut-on associer Voltarene et Cozaar ?",
                use_llm=False,
                graph=G,
                include_trace=True,
                fallback_on_error=True,
            )
        audit_fb = validate_trace_completeness(res_fb["trace"])
        self.assertFalse(audit_fb["passed"])
        self.assertEqual(audit_fb["classification"], "failed_execution_stage")
        self.assertTrue(audit_fb["honest_failure_recorded"])
        self.assertTrue(audit_fb["fallback_activated"])

    def test_5_integration_batch_audit_and_abstention_query(self):
        # Out-of-scope query + legitimate duplicate DCI query
        res_oos = reasoning_pipeline.reason_and_answer(
            "Posologie de la warfarine svp",
            use_llm=False,
            graph=self.real_graph,
            include_trace=True,
        )
        res_dup = reasoning_pipeline.reason_and_answer(
            "Peut-on prendre Doliprane et Paralgan en même temps ?",
            use_llm=False,
            graph=self.real_graph,
            include_trace=True,
        )
        self.assertEqual(res_oos["status"], "out_of_scope")
        self.assertEqual(res_dup["status"], "answered")

        batch = audit_traces([res_oos["trace"], res_dup["trace"]])
        self.assertEqual(batch["summary"], "2/2")
        self.assertEqual(batch["completeness_percentage"], 100.0)

    def test_6_cli_show_trace_single_execution_and_backward_compat(self):
        G = _synthetic_integration_graph()
        fake_chunks = [
            {
                "chunk_id": "diclofenac_dailymed_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "version_date": "2026-01-10",
                "text": "Interaction text.",
                "score": 0.04,
            }
        ]
        # 1. With --show-trace on reasoning_pipeline CLI: hybrid_search runs ONCE, outputs MD + JSON
        with mock.patch.object(reasoning_pipeline, "load_reasoning_graph", return_value=G):
            with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_chunks) as m_hs:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = reasoning_pipeline.main([
                        "--query", "Peut-on associer Voltarene et Cozaar ?",
                        "--no-llm",
                        "--show-trace",
                        "--trace-format", "both",
                    ])
                self.assertEqual(rc, 0)
                self.assertEqual(m_hs.call_count, 1)
                out_txt = buf.getvalue()
                self.assertIn("# Trace d'exécution Pharmeazor", out_txt)
                self.assertIn('"documents_retrieved"', out_txt)

        # 2. Without --show-trace: backward-compatible concise output without trace dump
        with mock.patch.object(reasoning_pipeline, "load_reasoning_graph", return_value=G):
            with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_chunks):
                buf_no_trace = io.StringIO()
                with redirect_stdout(buf_no_trace):
                    rc2 = reasoning_pipeline.main([
                        "--query", "Peut-on associer Voltarene et Cozaar ?",
                        "--no-llm",
                    ])
                self.assertEqual(rc2, 0)
                self.assertNotIn("# Trace d'exécution Pharmeazor", buf_no_trace.getvalue())

        # 3. With --show-trace on rag_pipeline CLI: hybrid_search runs ONCE
        with mock.patch.object(rag_pipeline, "hybrid_search", return_value=fake_chunks) as m_rag_hs:
            buf_rag = io.StringIO()
            with redirect_stdout(buf_rag):
                rc3 = rag_pipeline.main([
                    "--query", "Quelles sont les indications du néfopam selon la notice ?",
                    "--no-cache",
                    "--show-trace",
                    "--trace-format", "json",
                ])
            self.assertEqual(rc3, 0)
            self.assertEqual(m_rag_hs.call_count, 1)
            self.assertIn('"entities_resolved"', buf_rag.getvalue())


if __name__ == "__main__":
    unittest.main()
