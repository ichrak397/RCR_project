"""
test_trace_consistency.py
Verifies that exported trace elements correspond strictly to actual pipeline
execution (entities, retrieved documents, graph paths, triggered rules, tools,
step order, and final answers — with zero fabricated artifacts).
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import rag_pipeline, reasoning_pipeline
from src.trace_exporter import KNOWN_GRAPH_RELATIONS, validate_trace_completeness


def _build_synthetic_multi_hop_graph() -> nx.MultiDiGraph:
    """In-memory synthetic graph covering CONTIENT, MEMBRE_DE, INTERAGIT_AVEC, EQUIVALENT_DE."""
    G = nx.MultiDiGraph()
    G.add_node("DRUG_03_diclofenac", type="Substance", label="diclofenac")
    G.add_node("DRUG_32_losartan", type="Substance", label="losartan")
    G.add_node("BRAND_VOLTARENE_TEST", type="Brand", label="Voltarene 50mg")
    G.add_node("BRAND_VOLT_EQ_TEST", type="Brand", label="Volfene 50mg")
    G.add_node("CLS_anti_inflammatoires_non_steroidiens", type="Classe", label="AINS")
    G.add_node("CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii", type="Classe", label="ARA2")

    G.add_edge(
        "BRAND_VOLTARENE_TEST", "DRUG_03_diclofenac", key="CONTIENT||",
        predicate="CONTIENT", niveau="", population="", symmetric=False,
        evidence=[{
            "chunk_id": "miph_voltarene_001", "source": "MIPH Nomenclature", "tier": 2,
            "version_date": "2026-08-01", "citation": "NOM DE MARQUE : VOLTARENE",
        }],
        n_evidence=1, best_tier=2, sources=["MIPH Nomenclature"],
    )
    G.add_edge(
        "BRAND_VOLTARENE_TEST", "BRAND_VOLT_EQ_TEST", key="EQUIVALENT_DE||",
        predicate="EQUIVALENT_DE", niveau="", population="", symmetric=True,
        evidence=[{
            "chunk_id": "miph_voltarene_001", "source": "MIPH Nomenclature", "tier": 2,
            "version_date": "2026-08-01", "citation": "NOM DE MARQUE : VOLTARENE",
        }],
        n_evidence=1, best_tier=2, sources=["MIPH Nomenclature"],
    )
    G.add_edge(
        "DRUG_03_diclofenac", "CLS_anti_inflammatoires_non_steroidiens", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{
            "chunk_id": "ansm_classe_ains_0001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "diclofénac",
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    G.add_edge(
        "DRUG_32_losartan", "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{
            "chunk_id": "ansm_classe_ara2_0001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "losartan",
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    G.add_edge(
        "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii",
        "CLS_anti_inflammatoires_non_steroidiens",
        key="INTERAGIT_AVEC|precaution_emploi|",
        predicate="INTERAGIT_AVEC", niveau="precaution_emploi", population="", symmetric=True,
        evidence=[{
            "triple_id": "syn_test_ara2_ains",
            "chunk_id": "ansm_classe_ains_0004",
            "source": "ANSM", "tier": 3, "version_date": "2024-06-07",
            "citation": "Précaution d'emploi",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "provenance_status": "verified_direct",
            "review_status": "approved_active",
            "approval_ref": "TEST-TRACE-CONSISTENCY",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "class_scope": {"subject_role": "ARA2", "object_role": "AINS"},
                "exclusions": [],
            },
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    return G


class TestTraceExecutionConsistency(unittest.TestCase):
    def test_1_reasoning_trace_matches_exact_pipeline_outputs(self):
        fake_chunks = [
            {
                "chunk_id": "diclofenac_dailymed_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "version_date": "2026-01-10",
                "section": "7 DRUG INTERACTIONS",
                "drug": "diclofenac",
                "text": "Monitor renal function when co-administered with ARBs.",
                "score": 0.0425,
            }
        ]
        G = _build_synthetic_multi_hop_graph()
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_chunks):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer Voltarene et Cozaar ? Quels équivalents ?",
                k=5,
                use_llm=False,
                graph=G,
                include_trace=True,
            )

        trace = res["trace"]
        self.assertEqual(res["status"], "answered")
        self.assertEqual(trace["status"], res["status"])
        self.assertEqual(trace["final_answer"], res["answer"])

        # Entities match resolved drugs
        trace_ids = {e["canonical_id"] for e in trace["entities_resolved"]}
        self.assertEqual(trace_ids, set(res["resolved_drugs"]))

        # Retrieved documents match exact mocked return list
        self.assertEqual(len(trace["documents_retrieved"]), 1)
        doc = trace["documents_retrieved"][0]
        self.assertEqual(doc["chunk_id"], "diclofenac_dailymed_001")
        self.assertEqual(doc["source"], "FDA DailyMed")
        self.assertEqual(doc["version_date"], "2026-01-10")
        self.assertAlmostEqual(doc["score"], 0.0425)

        # Graph paths match exact symbolic_findings paths & contain real relations
        self.assertEqual(len(trace["graph_paths"]), len(res["symbolic_findings"]))
        expected_paths = [f["path"] for f in res["symbolic_findings"]]
        actual_paths = [gp["path"] for gp in trace["graph_paths"]]
        self.assertEqual(actual_paths, expected_paths)
        all_rels = {r for gp in trace["graph_paths"] for r in gp["relations"]}
        self.assertTrue({"CONTIENT", "MEMBRE_DE", "INTERAGIT_AVEC", "EQUIVALENT_DE"}.issubset(all_rels))
        self.assertTrue(all_rels.issubset(KNOWN_GRAPH_RELATIONS))

        # Triggered rules match symbolic_findings rules
        self.assertEqual(
            [r["rule"] for r in trace["rules_triggered"]],
            [f["rule"] for f in res["symbolic_findings"]],
        )

        # Steps are strictly ordered
        orders = [s["order"] for s in trace["steps"]]
        self.assertEqual(orders, sorted(orders))
        self.assertEqual(
            [s["step"] for s in trace["steps"]],
            ["graph_load", "entity_resolution", "retrieval", "graph_reasoning", "answer_synthesis"],
        )

        # Tools correspond to actually invoked tools
        tool_names = [t["tool"] for t in trace["tools_used"]]
        self.assertIn("graph_engine", tool_names)
        self.assertIn("drug_resolver", tool_names)
        self.assertIn("hybrid_search_v2", tool_names)
        self.assertIn("symbolic_rules_adapter", tool_names)
        self.assertIn("deterministic_synthesizer", tool_names)
        self.assertFalse(any(t["tool"].startswith("groq_llm") for t in trace["tools_used"]))

        audit = validate_trace_completeness(trace)
        self.assertTrue(audit["passed"], audit)

    def test_2_early_out_of_scope_does_not_fabricate_retrieval_or_llm(self):
        with mock.patch.object(reasoning_pipeline, "hybrid_search") as mock_hs:
            res = reasoning_pipeline.reason_and_answer(
                "Quelle posologie pour la warfarine ?",
                use_llm=False,
                graph=_build_synthetic_multi_hop_graph(),
                include_trace=True,
            )
            mock_hs.assert_not_called()

        trace = res["trace"]
        self.assertEqual(res["status"], "out_of_scope")
        self.assertEqual(trace["documents_retrieved"], [])
        self.assertEqual(trace["graph_paths"], [])
        self.assertEqual(trace["rules_triggered"], [])
        self.assertNotIn("hybrid_search_v2", [t["tool"] for t in trace["tools_used"]])
        self.assertEqual(trace["final_answer"], res["answer"])

        audit = validate_trace_completeness(trace)
        self.assertTrue(audit["passed"], audit)
        self.assertEqual(audit["classification"], "valid_empty_result")

    def test_3_partial_execution_when_retrieval_fails_preserves_graph_facts(self):
        G = _build_synthetic_multi_hop_graph()
        with mock.patch.object(reasoning_pipeline, "hybrid_search", side_effect=RuntimeError("BM25 down")):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer Voltarene et Cozaar ?",
                use_llm=False,
                graph=G,
                include_trace=True,
                fallback_on_error=True,
            )

        trace = res["trace"]
        # Symbolic reasoning still answered cleanly without fabricating retrieved docs
        self.assertEqual(res["status"], "answered")
        self.assertEqual(trace["documents_retrieved"], [])
        self.assertGreaterEqual(len(trace["graph_paths"]), 1)
        self.assertEqual(trace["final_answer"], res["answer"])

        step_stats = {s["step"]: s["status"] for s in trace["steps"]}
        self.assertEqual(step_stats["retrieval"], "failed")
        self.assertEqual(step_stats["graph_reasoning"], "success")
        self.assertEqual(len(trace["fallbacks"]), 1)
        self.assertEqual(trace["fallbacks"][0]["stage"], "retrieval")

    def test_4_rag_pipeline_trace_matches_actual_filtered_docs_and_answer(self):
        raw_chunks = [
            {
                "chunk_id": "ibuprofene_ansm_001",
                "source_name": "ANSM",
                "tier": 3,
                "version_date": "2024-06-07",
                "section": "Interactions",
                "drug": "ibuprofene",
                "text": "Ibuprofène + Lithium : Précaution d'emploi",
                "score": 0.05,
                "semantic_score": 0.90,
            },
            {
                "chunk_id": "ibuprofene_dailymed_ind_001",
                "source_name": "FDA DailyMed",
                "tier": 3,
                "version_date": "2026-02-01",
                "section": "INDICATIONS AND USAGE",
                "drug": "ibuprofene",
                "text": "Ibuprofen is indicated for relief of mild to moderate pain.",
                "score": 0.04,
                "semantic_score": 0.88,
            },
        ]
        with mock.patch.object(rag_pipeline, "hybrid_search", return_value=raw_chunks):
            with mock.patch.object(rag_pipeline, "_load_cache", return_value={}):
                with mock.patch.object(rag_pipeline, "_save_cache"):
                    fake_resp_body = b'{"choices":[{"message":{"content":"Indication antalgique [FDA DailyMed | INDICATIONS AND USAGE | ibuprofene_dailymed_ind_001]."}}]}'
                    mock_cm = mock.MagicMock()
                    mock_cm.__enter__.return_value.read.return_value = fake_resp_body
                    with mock.patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}):
                        with mock.patch("urllib.request.urlopen", return_value=mock_cm):
                            res = rag_pipeline.answer_question(
                                "Quelles sont les indications de l'ibuprofène ?",
                                k=5,
                                use_cache=False,
                                include_trace=True,
                            )

        trace = res["trace"]
        self.assertFalse(res["refused"])
        self.assertEqual(trace["final_answer"], res["answer"])
        # Blocked ANSM chunk MUST NOT appear in documents_retrieved, MUST appear in conflicts
        self.assertEqual([d["chunk_id"] for d in trace["documents_retrieved"]], ["ibuprofene_dailymed_ind_001"])
        self.assertEqual(trace["conflicts"][0]["type"], "unreviewed_ansm_rag_blocked")
        self.assertEqual(trace["conflicts"][0]["blocked_count"], 1)
        audit = validate_trace_completeness(trace)
        self.assertTrue(audit["passed"], audit)


if __name__ == "__main__":
    unittest.main()
