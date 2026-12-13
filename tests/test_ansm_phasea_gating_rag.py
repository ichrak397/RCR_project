"""
Phase A tests for ANSM-specific gating, prebuilt-graph enforcement, runtime
applicability evaluation, targeted RAG safety, and cache invalidation.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src import ansm_review_policy, graph_engine, rag_pipeline, reasoning_pipeline
from src.ansm_review_policy import (
    evaluate_applicability_for_context,
    filter_safe_rag_chunks,
    is_ansm_interaction_evidence_blocked,
    is_unreviewed_ansm_interaction_rag_chunk,
    policy_fingerprint,
)


def _mini_graph(inter_evidence: list[dict], *, extra_edge_attrs: dict | None = None) -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    G.add_node("DRUG_03_diclofenac", type="Substance", label="diclofenac")
    G.add_node("DRUG_32_losartan", type="Substance", label="losartan")
    G.add_node("CLS_ains", type="Classe", label="AINS")
    G.add_node("CLS_ara2", type="Classe", label="ARA2")
    G.add_edge(
        "DRUG_03_diclofenac", "CLS_ains", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{
            "chunk_id": "ansm_classe_ains_0001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "diclofenac",
            "loaded_from": "triples_ansm.jsonl", "origin_file": "triples_ansm.jsonl",
            "provenance_verified": True,
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    G.add_edge(
        "DRUG_32_losartan", "CLS_ara2", key="MEMBRE_DE||",
        predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
        evidence=[{
            "chunk_id": "ansm_classe_ara2_0001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "losartan",
            "loaded_from": "triples_ansm.jsonl", "origin_file": "triples_ansm.jsonl",
            "provenance_verified": True,
        }],
        n_evidence=1, best_tier=3, sources=["ANSM"],
    )
    attrs = {
        "predicate": "INTERAGIT_AVEC",
        "niveau": "precaution_emploi",
        "population": "",
        "symmetric": True,
        "evidence": inter_evidence,
        "n_evidence": len(inter_evidence),
        "best_tier": 3,
        "sources": sorted({e.get("source", "") for e in inter_evidence}),
    }
    if extra_edge_attrs:
        attrs.update(extra_edge_attrs)
    G.add_edge("CLS_ains", "CLS_ara2", key="INTERAGIT_AVEC|precaution_emploi|", **attrs)
    return G


class TestAnsmGatingDecisions(unittest.TestCase):
    def test_ansm_missing_or_unverified_loaded_from_fails_closed(self):
        for ev in [
            {"source": "ANSM", "chunk_id": "c1", "citation": "x"},
            {"source": "ANSM", "chunk_id": "c1", "citation": "x", "loaded_from": "   "},
            {
                "source": "ANSM", "chunk_id": "c1", "citation": "x",
                "loaded_from": "triples_ansm_interactions.jsonl",
                "provenance_verified": False,
                "review_status": "approved_active",
                "approval_ref": "APR-1",
                "applicability": {"scope_kind": "class_with_exclusions", "exclusions": []},
            },
        ]:
            blocked, _ = is_ansm_interaction_evidence_blocked(ev)
            self.assertTrue(blocked, ev)

        # Even if passed inside a prebuilt graph bypassing load_reasoning_graph()
        G = _mini_graph([{
            "chunk_id": "c_unverified", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "Precaution",
            "review_status": "approved_active", "approval_ref": "APR-1",
            "applicability": {"scope_kind": "class_with_exclusions", "exclusions": []},
        }])
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=[]):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer diclofenac et losartan ?", use_llm=False, graph=G
            )
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(res["symbolic_findings"], [])

    def test_non_ansm_verified_remains_unaffected_even_with_gated_conflict(self):
        non_ansm = {
            "chunk_id": "dm_1", "source": "DailyMed", "tier": 3,
            "version_date": "2025-01-01", "citation": "NSAIDs + ARB precaution",
            "loaded_from": "triples_llm_antihypertenseurs_a.jsonl",
            "origin_file": "triples_llm_antihypertenseurs_a.jsonl",
            "provenance_verified": True,
        }
        gated_conflict_ev = {
            "chunk_id": "ansm_1", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "ANSM cite",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "review_status": "approved_active",
            "approval_ref": "APR-1",
            "applicability": {"scope_kind": "class_with_exclusions", "exclusions": []},
        }
        gated_bad = {
            "chunk_id": "ansm_2", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "ANSM cite 2",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "review_status": "approved_active",
            "approval_ref": "APR-2",
            "applicability": {"scope_kind": "substance_reference_text", "substance_reference": {"label_fr": "losartan"}},
        }
        G = _mini_graph([gated_conflict_ev, gated_bad, non_ansm], extra_edge_attrs={"gated_ansm_applicability_conflict": True})
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=[]):
            res = reasoning_pipeline.reason_and_answer(
                "Peut-on associer diclofenac et losartan ?", use_llm=False, graph=G
            )
        self.assertEqual(res["status"], "answered")
        self.assertEqual(len(res["symbolic_findings"]), 1)
        sources = {e["source"] for e in res["symbolic_findings"][0]["evidence"]}
        self.assertIn("DailyMed", sources)
        self.assertNotIn("ansm_1", {e["chunk_id"] for e in res["symbolic_findings"][0]["evidence"]})
        self.assertNotIn("ansm_2", {e["chunk_id"] for e in res["symbolic_findings"][0]["evidence"]})


class TestApplicabilityRuntimeEvaluation(unittest.TestCase):
    def test_word_boundary_and_exclusions(self):
        triple_ex = {
            "review_status": "approved_active",
            "approval_ref": "APR-1",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "exclusions": [{"kind": "substance_reference_text", "label_fr": "lercanidipine"}],
            },
        }
        r_ex = evaluate_applicability_for_context(
            triple_ex, resolved_medicine_label="lercanidipine", medicine_identity_confident=True
        )
        self.assertFalse(r_ex.allowed)
        self.assertFalse(r_ex.review_required)

        r_ok = evaluate_applicability_for_context(
            triple_ex, resolved_medicine_label="amlodipine", medicine_identity_confident=True
        )
        self.assertTrue(r_ok.allowed)

        triple_sub = {
            "review_status": "approved_active",
            "approval_ref": "APR-3",
            "applicability": {
                "scope_kind": "substance_reference_text",
                "substance_reference": {"label_fr": "tamol"},
            },
        }
        r_no_sub = evaluate_applicability_for_context(
            triple_sub, resolved_medicine_label="paracetamol", medicine_identity_confident=True
        )
        self.assertFalse(r_no_sub.allowed)


class TestTargetedRagSafetyAndCache(unittest.TestCase):
    def test_rag_filter_blocks_ansm_interactions_only_not_index_or_dailymed(self):
        chunks = [
            {"chunk_id": "ansm_thesaurus_p191_p03", "source_name": "ANSM", "section": "Interactions", "drug": "thesaurus_ansm", "file": "thesaurus_ansm_2026.pdf", "text": "+ TAMOXIFENE"},
            {"chunk_id": "ansm_index_substances_p001", "source_name": "ANSM", "section": "Autre", "drug": "index_ansm", "file": "index_substances_ansm_2026.pdf", "text": "IBUPROFENE"},
            {"chunk_id": "ibuprofene_dailymed_001", "source_name": "DailyMed", "section": "Indications", "drug": "ibuprofene", "file": "ibuprofene_dailymed_2026.pdf", "text": "Indicated for pain"},
        ]
        self.assertTrue(is_unreviewed_ansm_interaction_rag_chunk(chunks[0]))
        self.assertFalse(is_unreviewed_ansm_interaction_rag_chunk(chunks[1]))
        self.assertFalse(is_unreviewed_ansm_interaction_rag_chunk(chunks[2]))

        safe, blocked = filter_safe_rag_chunks(chunks)
        self.assertEqual([c["chunk_id"] for c in blocked], ["ansm_thesaurus_p191_p03"])
        self.assertEqual([c["chunk_id"] for c in safe], ["ansm_index_substances_p001", "ibuprofene_dailymed_001"])

    def test_reasoning_and_rag_pipeline_refuse_unreviewed_ansm_interactions(self):
        fake_ansm_chunks = [{
            "chunk_id": "ansm_thesaurus_p191_p03",
            "source_name": "ANSM",
            "tier": 3,
            "version_date": "2024-06-07",
            "section": "Interactions",
            "drug": "thesaurus_ansm",
            "file": "thesaurus_ansm_2026.pdf",
            "text": "+ TAMOXIFENE Association DECONSEILLEE",
            "semantic_score": 0.85,
            "bm25_score": 12.0,
        }]
        G = _mini_graph([])
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=fake_ansm_chunks):
            res_r = reasoning_pipeline.reason_and_answer(
                "Quelles sont les interactions de l'ibuprofène selon l'ANSM ?",
                use_llm=False,
                graph=G,
            )
        self.assertEqual(res_r["status"], "no_conclusion")
        self.assertEqual(res_r["citations"], [])

        with mock.patch.object(rag_pipeline, "hybrid_search", return_value=fake_ansm_chunks):
            res_rag = rag_pipeline.answer_question("Quelles sont les interactions de l'ibuprofène selon l'ANSM ?", k=5, use_cache=False)
        self.assertTrue(res_rag["refused"])
        self.assertEqual(res_rag["refusal_reason"], "unreviewed_ansm_source")
        self.assertEqual(res_rag["sources"], [])

    def test_mixed_source_1drug_rag_keeps_safe_dailymed_unless_ansm_filtered(self):
        mixed = [
            {
                "chunk_id": "ansm_thesaurus_p191_p03",
                "source_name": "ANSM",
                "tier": 3,
                "version_date": "2024-06-07",
                "section": "Interactions",
                "drug": "thesaurus_ansm",
                "file": "thesaurus_ansm_2026.pdf",
                "text": "+ TAMOXIFENE Association DECONSEILLEE",
            },
            {
                "chunk_id": "ibu_dm_int_01",
                "source_name": "DailyMed",
                "tier": 3,
                "version_date": "2025-01-01",
                "section": "Drug Interactions",
                "drug": "ibuprofene",
                "file": "ibuprofene_dailymed_2026.pdf",
                "text": "Ibuprofen may reduce the antihypertensive effect of ACE inhibitors.",
            },
        ]
        G = _mini_graph([])
        with mock.patch.object(reasoning_pipeline, "hybrid_search", return_value=mixed):
            res_general = reasoning_pipeline.reason_and_answer(
                "Quelles sont les interactions de l'ibuprofène ?",
                use_llm=False,
                graph=G,
            )
            res_ansm = reasoning_pipeline.reason_and_answer(
                "Quelles sont les interactions de l'ibuprofène selon l'ANSM ?",
                use_llm=False,
                graph=G,
            )
        self.assertEqual(res_general["status"], "answered")
        cids = [c["chunk_id"] for c in res_general["citations"]]
        self.assertEqual(cids, ["ibu_dm_int_01"])
        self.assertNotIn("ansm_thesaurus_p191_p03", res_general["answer"])

        self.assertEqual(res_ansm["status"], "no_conclusion")
        self.assertEqual(res_ansm["citations"], [])

    def test_miph_fallback_hydration_is_not_marked_verified_direct(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            chunks_f = td / "chunks.jsonl"
            chunks_f.write_text(
                json.dumps({
                    "chunk_id": "miph_row_001",
                    "section": "nomenclature aout 2026",
                    "drug": "paracetamol",
                    "source_name": "MIPH nomenclature",
                    "tier": 2,
                    "version_date": "2026-08-31",
                    "text": "NOM DE MARQUE : DOLIPRANE\nFORME : COMPRIME\nDOSAGE : 500 MG\nN°ENREGISTREMENT : 123/45",
                }) + "\n",
                encoding="utf-8",
            )
            empty_graph_dir = td / "graph"
            empty_graph_dir.mkdir()
            with mock.patch.object(reasoning_pipeline, "CHUNKS_PATH", chunks_f), \
                 mock.patch.object(reasoning_pipeline, "ANSM_ENTRIES_PATH", td / "missing_ansm.jsonl"), \
                 mock.patch.object(reasoning_pipeline, "GRAPH_DIR", empty_graph_dir), \
                 mock.patch.object(reasoning_pipeline, "TRUSTED_DIRECT_SOURCE_PATHS", ()), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph", None), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph_sig", None), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph_meta", {}):
                G = reasoning_pipeline.load_reasoning_graph(force_reload=True)
            contient_edges = [d for _, _, d in G.edges(data=True) if d.get("predicate") == "CONTIENT"]
            self.assertEqual(len(contient_edges), 1)
            ev = contient_edges[0]["evidence"][0]
            self.assertFalse(ev["provenance_verified"])
            self.assertEqual(ev["provenance_status"], "fallback_unverified")
            self.assertEqual(ev["origin_file"], "chunks.jsonl")

    def test_cache_invalidation_on_policy_fingerprint_change(self):
        self.assertTrue(policy_fingerprint().startswith("ansm_review_policy_v2_phaseA:"))
        fake_chunks = [{
            "chunk_id": "dm_c1",
            "source_name": "DailyMed",
            "tier": 3,
            "version_date": "2025-01-01",
            "section": "Indications",
            "drug": "ibuprofene",
            "text": "Ibuprofen is indicated for mild to moderate pain.",
            "semantic_score": 0.90,
            "bm25_score": 15.0,
        }]

        class _FakeResp:
            def __init__(self, body: dict):
                self._b = json.dumps(body).encode("utf-8")
            def read(self):
                return self._b
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        calls = []

        def fake_urlopen(req, timeout=60):
            calls.append(req)
            return _FakeResp({"choices": [{"message": {"content": f"Answer #{len(calls)} [DailyMed | Indications | dm_c1]"}}]})

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            rag_cache = td / "rag_cache.json"
            reason_cache = td / "reason_cache.json"

            with mock.patch.object(rag_pipeline, "CACHE_PATH", rag_cache), \
                 mock.patch.object(rag_pipeline, "hybrid_search", return_value=fake_chunks), \
                 mock.patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}), \
                 mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                with mock.patch.object(rag_pipeline, "policy_fingerprint", return_value="fp_v1"):
                    r1 = rag_pipeline.answer_question("Quelles sont les indications de l'ibuprofène ?", use_cache=True)
                    r2 = rag_pipeline.answer_question("Quelles sont les indications de l'ibuprofène ?", use_cache=True)
                self.assertFalse(r1["cached"])
                self.assertTrue(r2["cached"])
                with mock.patch.object(rag_pipeline, "policy_fingerprint", return_value="fp_v2"):
                    r3 = rag_pipeline.answer_question("Quelles sont les indications de l'ibuprofène ?", use_cache=True)
                self.assertFalse(r3["cached"])

            prev_calls = len(calls)
            with mock.patch.object(reasoning_pipeline, "CACHE_PATH", reason_cache), \
                 mock.patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}), \
                 mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                with mock.patch.object(reasoning_pipeline, "policy_fingerprint", return_value="fp_v1"):
                    _ = reasoning_pipeline._synthesize_with_llm("q", [], fake_chunks, use_cache=True)
                    _ = reasoning_pipeline._synthesize_with_llm("q", [], fake_chunks, use_cache=True)
                self.assertEqual(len(calls), prev_calls + 1)
                with mock.patch.object(reasoning_pipeline, "policy_fingerprint", return_value="fp_v2"):
                    _ = reasoning_pipeline._synthesize_with_llm("q", [], fake_chunks, use_cache=True)
                self.assertEqual(len(calls), prev_calls + 2)


class TestMultiHopAndAllowlistSecurity(unittest.TestCase):
    def _build_brand_graph(self, inter_evidence: list[dict], *, extra_edge_attrs: dict | None = None) -> nx.MultiDiGraph:
        G = _mini_graph(inter_evidence, extra_edge_attrs=extra_edge_attrs)
        G.add_node("DRUG_40_lercanidipine", type="Substance", label="lercanidipine")
        G.add_node("BRAND_voltarene", type="Medicament", label="Voltarene 50 mg")
        G.add_node("BRAND_cozaar", type="Medicament", label="Cozaar 50 mg")
        G.add_node("BRAND_zanidip", type="Medicament", label="Zanidip 10 mg")
        G.add_edge(
            "BRAND_voltarene", "DRUG_03_diclofenac", key="CONTIENT||",
            predicate="CONTIENT", niveau="", population="", symmetric=False,
            evidence=[{"chunk_id": "miph_v1", "source": "MIPH", "tier": 2, "version_date": "2026-08-31", "citation": "Voltarene"}],
            n_evidence=1, best_tier=2, sources=["MIPH"],
        )
        G.add_edge(
            "BRAND_cozaar", "DRUG_32_losartan", key="CONTIENT||",
            predicate="CONTIENT", niveau="", population="", symmetric=False,
            evidence=[{"chunk_id": "miph_c1", "source": "MIPH", "tier": 2, "version_date": "2026-08-31", "citation": "Cozaar"}],
            n_evidence=1, best_tier=2, sources=["MIPH"],
        )
        G.add_edge(
            "BRAND_zanidip", "DRUG_40_lercanidipine", key="CONTIENT||",
            predicate="CONTIENT", niveau="", population="", symmetric=False,
            evidence=[{"chunk_id": "miph_z1", "source": "MIPH", "tier": 2, "version_date": "2026-08-31", "citation": "Zanidip"}],
            n_evidence=1, best_tier=2, sources=["MIPH"],
        )
        G.add_edge(
            "DRUG_40_lercanidipine", "CLS_ains", key="MEMBRE_DE||",
            predicate="MEMBRE_DE", niveau="", population="", symmetric=False,
            evidence=[{"chunk_id": "ansm_cls_test", "source": "ANSM", "tier": 3, "version_date": "2024-06-07", "citation": "lercanidipine"}],
            n_evidence=1, best_tier=3, sources=["ANSM"],
        )
        return G

    def test_multihop_traversal_cannot_bypass_option_a_or_exclusions(self):
        unreviewed_ev = {
            "chunk_id": "ansm_unrev_001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "Unreviewed interaction",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "review_status": "legacy_unreviewed",
        }
        G_unrev = self._build_brand_graph([unreviewed_ev])
        self.assertEqual(graph_engine.traverse_2hop_brand_interactions(G_unrev, "BRAND_voltarene"), [])
        self.assertEqual(graph_engine.traverse_3hop_brand_to_brand(G_unrev, "BRAND_voltarene", "BRAND_cozaar"), [])
        self.assertEqual(graph_engine.query_multi_hop(G_unrev, "BRAND_voltarene", "BRAND_cozaar")["count"], 0)

        # Approved with exclusion for lercanidipine allows diclofenac+losartan but blocks lercanidipine
        approved_ex_ev = {
            "chunk_id": "ansm_app_001", "source": "ANSM", "tier": 3,
            "version_date": "2024-06-07", "citation": "Precaution sauf lercanidipine",
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "review_status": "approved_active",
            "approval_ref": "APR-MH-1",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "exclusions": [{"kind": "substance_reference_text", "label_fr": "lercanidipine"}],
            },
        }
        G_app = self._build_brand_graph([approved_ex_ev])
        res_2hop = graph_engine.traverse_2hop_brand_interactions(G_app, "BRAND_voltarene")
        self.assertEqual(len(res_2hop), 1)
        res_3hop_ok = graph_engine.query_multi_hop(G_app, "BRAND_voltarene", "BRAND_cozaar")
        self.assertEqual(res_3hop_ok["count"], 1)
        res_3hop_ex = graph_engine.query_multi_hop(G_app, "BRAND_zanidip", "BRAND_cozaar")
        self.assertEqual(res_3hop_ex["count"], 0)

        # Mixed edge keeps verified DailyMed and strips blocked ANSM evidence from path step
        non_ansm = {
            "chunk_id": "dm_safe_001", "source": "DailyMed", "tier": 3,
            "version_date": "2025-01-01", "citation": "DailyMed NSAID+ARB warning",
            "loaded_from": "triples_llm_antihypertenseurs_a.jsonl",
            "origin_file": "triples_llm_antihypertenseurs_a.jsonl",
            "provenance_verified": True,
        }
        G_mixed = self._build_brand_graph([unreviewed_ev, non_ansm], extra_edge_attrs={"gated_ansm_applicability_conflict": True})
        mixed_mh = graph_engine.query_multi_hop(G_mixed, "BRAND_voltarene", "BRAND_cozaar")
        self.assertEqual(mixed_mh["count"], 1)
        inter_steps = [s for s in mixed_mh["results"][0]["path"] if s["predicate"] == "INTERAGIT_AVEC"]
        self.assertEqual(inter_steps[0]["chunk_id"], "dm_safe_001")
        self.assertEqual(inter_steps[0]["source"], "DailyMed")

    def test_load_reasoning_graph_ignores_newly_discovered_untrusted_triple_files(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            untrusted = td / "triples_untrusted_extra.jsonl"
            untrusted.write_text(
                json.dumps({
                    "subject": "DRUG_01_paracetamol",
                    "predicate": "TRAITE",
                    "object": "IND_douleur_test_new",
                    "chunk_id": "c_new_1",
                    "source": "DailyMed",
                    "tier": 3,
                    "version_date": "2025-01-01",
                    "citation": "pain",
                    "niveau": "",
                }) + "\n",
                encoding="utf-8",
            )
            chunks_f = td / "chunks.jsonl"
            chunks_f.write_text(
                json.dumps({
                    "chunk_id": "c_new_1",
                    "source_name": "DailyMed",
                    "tier": 3,
                    "version_date": "2025-01-01",
                    "text": "Indicated for pain relief.",
                }) + "\n",
                encoding="utf-8",
            )
            with mock.patch.object(reasoning_pipeline, "GRAPH_DIR", td), \
                 mock.patch.object(reasoning_pipeline, "CHUNKS_PATH", chunks_f), \
                 mock.patch.object(reasoning_pipeline, "ANSM_ENTRIES_PATH", td / "missing_ansm.jsonl"), \
                 mock.patch.object(reasoning_pipeline, "TRUSTED_DIRECT_SOURCE_PATHS", ()), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph", None), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph_sig", None), \
                 mock.patch.object(reasoning_pipeline, "_cached_graph_meta", {}):
                G = reasoning_pipeline.load_reasoning_graph(force_reload=True)
            self.assertNotIn("IND_douleur_test_new", G)

    def test_blocked_ansm_never_leaks_and_disk_records_remain_preserved(self):
        ansm_inter_path = ROOT / "data" / "graph" / "triples_ansm_interactions.jsonl"
        ansm_entries_path = ROOT / "data" / "records" / "ansm_entries.jsonl"
        self.assertTrue(ansm_inter_path.exists())
        self.assertTrue(ansm_entries_path.exists())
        rows = [json.loads(line) for line in ansm_inter_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(rows), 62)
        self.assertTrue(all(ansm_review_policy.effective_review_status(r) != "approved_active" for r in rows))

        G_real = reasoning_pipeline.load_reasoning_graph(force_reload=True)
        res = reasoning_pipeline.reason_and_answer(
            "Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?",
            use_llm=False,
            graph=G_real,
            include_trace=True,
        )
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(res["citations"], [])
        self.assertEqual(res["symbolic_findings"], [])
        self.assertEqual(res["trace"]["graph_paths"], [])
        self.assertEqual(res["trace"]["rules_triggered"], [])
        for doc in res["trace"]["documents_retrieved"]:
            self.assertFalse(str(doc.get("chunk_id", "")).startswith("ansm_thesaurus"))
        self.assertNotIn("precaution_emploi", res["answer"].lower())
        self.assertNotIn("association_deconseillee", res["answer"].lower())
        self.assertNotIn("contre_indication", res["answer"].lower())


if __name__ == "__main__":
    unittest.main()
