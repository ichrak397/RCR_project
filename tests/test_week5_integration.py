"""
test_week5_integration.py
8+ end-to-end integration tests for Pharmeazor Semaine 5 (P5 Integration):
  1. Complete Week 5 JSON contract (`citations`, `conflicts`, `tools_used`, `trace`) across all statuses
  2. Strict grounding: 0 invented citations, fake chunk_ids rejected
  3. Conflict & version management (ANSM strict hierarchy, 2 document versions, simulated 2026 update, P1 hook)
  4. Trace completeness & coherence (6 required fields + P3 exporter hook)
  5. Clinical tools adapter (honest `unavailable` when P4 absent + live/warning/offline_fallback on timeout with mock P4)
  6. Clean out-of-scope refusal (warfarine / néfopam, 0 hallucination)
  7. `no_conclusion` with mandatory medical safety notice
  8. `--show-trace` Markdown formatter & CLI execution without crash
"""

from __future__ import annotations

import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.graph_engine import build_graph, dedupe_triples, load_chunks, load_entities, load_triples, query_multi_hop
from src.reasoning_pipeline import SAFETY_NOTICE, load_reasoning_graph, reason_and_answer
from src.week5_adapters import (
    _load_corpus_index,
    format_trace_markdown,
    verify_citations_and_conflicts,
)


class TestWeek5Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = load_reasoning_graph()
        cls.corpus_idx = _load_corpus_index()

    def _assert_week5_contract(self, res: dict):
        for key in ("query", "status", "answer", "citations", "conflicts", "tools_used", "trace", "safety_notice"):
            self.assertIn(key, res, f"Missing contract key {key!r}")
        self.assertIsInstance(res["citations"], list)
        self.assertIsInstance(res["conflicts"], list)
        self.assertIsInstance(res["tools_used"], list)
        self.assertIsInstance(res["trace"], dict)
        for tk in ("entities_resolved", "documents_retrieved", "graph_paths", "rules_triggered", "tools_used", "steps"):
            self.assertIn(tk, res["trace"], f"Missing trace key {tk!r}")
        self.assertGreater(len(res["trace"]["steps"]), 0)

    def test_1_shared_json_contract_all_statuses(self):
        """Test 1 (Option A): Contract keys across answered (non-ANSM), ambiguous, no_conclusion (incl. unreviewed ANSM), out_of_scope."""
        queries = [
            ("Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?", "answered"),
            ("Peut-on associer Voltarene et Cozaar ?", "no_conclusion"),
            ("Posologie de lotevan ?", "ambiguous"),
            ("Peut-on associer paracétamol et amoxicilline ?", "no_conclusion"),
            ("Contre-indications de la warfarine ?", "out_of_scope"),
        ]
        for q, expected_status in queries:
            res = reason_and_answer(q, use_llm=False, graph=self.graph)
            self.assertEqual(res["status"], expected_status, q)
            self._assert_week5_contract(res)
            if q == "Peut-on associer Voltarene et Cozaar ?":
                self.assertEqual(res["citations"], [])
                self.assertEqual(res["symbolic_findings"], [])

    def test_2_strict_citation_anchoring_rejects_hallucinations(self):
        """Test 2 (Option A): Unreviewed ANSM query fails closed with 0 citations; valid non-ANSM citations stay strictly anchored."""
        res_blocked = reason_and_answer(
            "Peut-on associer Voltarene et Cozaar ? Quel est le niveau ANSM ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res_blocked["status"], "no_conclusion")
        self.assertEqual(res_blocked["citations"], [])
        self.assertEqual(res_blocked["symbolic_findings"], [])

        res = reason_and_answer(
            "Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        self.assertGreater(len(res["citations"]), 0)
        for c in res["citations"]:
            for field in ("chunk_id", "source", "tier", "version_date", "excerpt"):
                self.assertIn(field, c)
            self.assertIn(c["chunk_id"], self.corpus_idx)

        fake_findings = [
            {
                "rule": "test_fake",
                "path": ["A", "B", "C"],
                "conclusion": "fake",
                "evidence": [{"chunk_id": "hallucinated_chunk_9999", "source": "Fake", "tier": 1, "citation": "invented"}],
            }
        ]
        verified, _, _ = verify_citations_and_conflicts(fake_findings, [], graph=self.graph)
        self.assertEqual(verified, [])

    def test_3_versions_and_ansm_conflicts_resolution(self):
        """Test 3 (Option A): Unreviewed ANSM conflicts remain blocked fail-closed; multi-version & simulated 2026 version rules work."""
        # A. Unreviewed ANSM multi-level conflict (ibuprofene + aspirine) stays blocked under Option A
        res_ansm = reason_and_answer(
            "Peut-on associer ibuprofène et acide acétylsalicylique ? Quel niveau ANSM prévaut ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res_ansm["status"], "no_conclusion")
        self.assertEqual(res_ansm["citations"], [])
        self.assertEqual(res_ansm["symbolic_findings"], [])
        active_ansm_conflicts = [c for c in res_ansm["conflicts"] if c["type"] == "ansm_interaction_level_conflict"]
        self.assertEqual(active_ansm_conflicts, [])
        blocked_rag_conflicts = [c for c in res_ansm["conflicts"] if c["type"] == "unreviewed_ansm_rag_blocked"]
        self.assertGreater(len(blocked_rag_conflicts), 0)

        # B. Real 2-version document comparison (amlodipine DailyMed 2026 vs EMA 2025)
        res_ver = reason_and_answer(
            "Compare les contre-indications de l'amlodipine entre DailyMed et EMA (versions).",
            use_llm=False,
            graph=self.graph,
        )
        ver_conflicts = [c for c in res_ver["conflicts"] if c["type"] == "document_version_conflict"]
        self.assertGreater(len(ver_conflicts), 0)
        self.assertTrue(str(ver_conflicts[0]["winner"]["version_date"]).startswith("2026"))
        self.assertGreaterEqual(len(ver_conflicts[0]["sources_compared"]), 2)

        # C. Simulated 2026 update via extra_chunks (without altering data/chunks.jsonl)
        sim_chunk = {
            "chunk_id": "valsartan_sim_update_2026_test",
            "drug": "valsartan",
            "source_name": "EMA",
            "tier": 3,
            "section": "4.3. Contre-indications",
            "version_date": "2026-12-01",
            "text": "Mise à jour 2026 test : contre-indiqué avec aliskiren chez le diabétique.",
        }
        res_sim = reason_and_answer(
            "Selon la mise à jour 2026 du valsartan, quelles contre-indications avec aliskiren ?",
            use_llm=False,
            graph=self.graph,
            extra_chunks=[sim_chunk],
        )
        sim_ver = [c for c in res_sim["conflicts"] if c["type"] == "document_version_conflict"]
        self.assertGreater(len(sim_ver), 0)
        self.assertEqual(sim_ver[0]["winner"]["chunk_id"], "valsartan_sim_update_2026_test")

    def test_4_trace_completeness_and_p3_exporter_hook(self):
        """Test 4: Trace reflects real executed steps & delegates to P3 trace_exporter when present."""
        res = reason_and_answer(
            "Une femme enceinte au 7e mois peut-elle prendre du Feldene ?",
            use_llm=False,
            graph=self.graph,
        )
        tr = res["trace"]
        rule_names = [r["rule"] if isinstance(r, dict) else r for r in tr["rules_triggered"]]
        self.assertEqual(rule_names, ["regle_classe_grossesse"])
        self.assertGreater(len(tr["graph_paths"]), 0)
        self.assertGreater(len(tr["entities_resolved"]), 0)
        self.assertGreater(len(tr["documents_retrieved"]), 0)

        fake_p3 = types.ModuleType("src.trace_exporter")
        fake_p3.build_trace = lambda *, entities_resolved=None, documents_retrieved=None, graph_paths=None, rules_triggered=None, tools_used=None, steps=None, conflicts=None, final_answer=None, status=None, errors=None, fallbacks=None, metadata=None: {
            "entities_resolved": list(entities_resolved or []),
            "documents_retrieved": list(documents_retrieved or []),
            "graph_paths": list(graph_paths or []),
            "rules_triggered": list(rules_triggered or []),
            "tools_used": list(tools_used or []),
            "steps": list(steps or []),
            "exported_by": "P3_mock",
        }
        fake_p3.export_trace_markdown = lambda trace: "P3_MOCK_MARKDOWN_TRACE"
        with patch.dict(sys.modules, {"src.trace_exporter": fake_p3}):
            res_p3 = reason_and_answer(
                "Quels équivalents enregistrés pour Amlor ?",
                use_llm=False,
                graph=self.graph,
            )
            self.assertEqual(res_p3["trace"].get("exported_by"), "P3_mock")
            self.assertEqual(format_trace_markdown(res_p3), "P3_MOCK_MARKDOWN_TRACE")

    def test_5_clinical_tools_adapter_and_openfda_timeout_fallback(self):
        """Test 5: Honest `unavailable` without P4 + real P4 tools + OpenFDA timeout fallback."""
        import src.week5_adapters as w5a

        orig_try_import = w5a._try_import

        # A. Without P4 loaded: honestly returns `unavailable`
        with patch.object(
            w5a,
            "_try_import",
            side_effect=lambda name: None if name == "src.tools_clinical" else orig_try_import(name),
        ):
            res_unavail = reason_and_answer(
                "Calculer Cockcroft-Gault pour un patient de 72 ans, 65 kg, créatinine 145 µmol/L homme sous énalapril.",
                use_llm=False,
                graph=self.graph,
            )
        self.assertEqual(len(res_unavail["tools_used"]), 1)
        self.assertEqual(res_unavail["tools_used"][0]["tool_name"], "cockcroft_gault")
        self.assertEqual(res_unavail["tools_used"][0]["status"], "unavailable")

        # B. With real P4 `src.tools_clinical`: deterministic dose check & Cockcroft-Gault
        real_dose = reason_and_answer(
            "Peut-on prendre Doliprane et Paralgan pour atteindre 5 g/j de paracétamol ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(real_dose["tools_used"][0]["tool_name"], "max_daily_dose_checker")
        self.assertEqual(real_dose["tools_used"][0]["status"], "warning")
        self.assertTrue(real_dose["tools_used"][0]["output"]["exceeded"])

        real_cg = reason_and_answer(
            "Calculer Cockcroft-Gault : 72 ans, 65 kg, créatinine 145 µmol/L homme sous énalapril.",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(real_cg["tools_used"][0]["tool_name"], "cockcroft_gault_calculator")
        self.assertEqual(real_cg["tools_used"][0]["status"], "warning")
        self.assertAlmostEqual(real_cg["tools_used"][0]["output"]["clearance_ml_min"], 37.46, places=1)

        # C. With mocked P4 `src.tools_clinical` OpenFDA network TimeoutError
        fake_p4 = types.ModuleType("src.tools_clinical")

        def mock_openfda(**kwargs):
            raise TimeoutError("OpenFDA API timeout simulated")

        fake_p4.query_openfda = mock_openfda

        with patch.dict(sys.modules, {"src.tools_clinical": fake_p4}):
            r_fda = reason_and_answer(
                "Vérifier OpenFDA effective_time et boxed_warning pour valsartan.",
                use_llm=False,
                graph=self.graph,
            )
            self.assertEqual(r_fda["tools_used"][0]["tool_name"], "query_openfda")
            self.assertEqual(r_fda["tools_used"][0]["status"], "offline_fallback")
            self.assertEqual(r_fda["tools_used"][0]["output"]["fallback"], "local_corpus_only")

    def test_6_out_of_scope_and_missing_rcp_zero_hallucination(self):
        """Test 6: Out-of-catalogue and missing clinical RCP return out_of_scope with 0 citations & full trace."""
        for q in (
            "Quelles sont les contre-indications cliniques du néfopam selon son RCP ?",
            "Quelle est la posologie de la warfarine ?",
        ):
            res = reason_and_answer(q, use_llm=False, graph=self.graph)
            self.assertEqual(res["status"], "out_of_scope")
            self.assertEqual(res["citations"], [])
            self.assertEqual(res["conflicts"], [])
            self._assert_week5_contract(res)

    def test_7_no_conclusion_mandatory_safety_notice(self):
        """Test 7: Pair without known interaction returns no_conclusion + SAFETY_NOTICE + trace."""
        res = reason_and_answer(
            "Peut-on associer l'azithromycine et le paracétamol selon Pharmeazor ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(res["safety_notice"], SAFETY_NOTICE)
        self.assertIn("absence de risque", res["answer"].lower())
        self._assert_week5_contract(res)

    def test_8_show_trace_cli_and_markdown_export(self):
        """Test 8: `--show-trace` formatter and CLI flag run cleanly without crash."""
        res = reason_and_answer("Quels équivalents enregistrés pour Amlor ?", use_llm=False, graph=self.graph)
        md = format_trace_markdown(res)
        self.assertIn("Trace d'exécution Pharmeazor", md)
        self.assertIn("regle_substitution_equivalent", md)

        proc = subprocess.run(
            [sys.executable, str(ROOT / "src" / "reasoning_pipeline.py"), "--query", "Quels équivalents pour Amlor ?", "--no-llm", "--show-trace"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Trace d'exécution Pharmeazor", proc.stdout)

    def test_9_option_a_unreviewed_ansm_interactions_remain_blocked(self):
        """Test 9 (Option A non-regression): Unreviewed ANSM interactions stay blocked across reasoning, citations, trace, and multi-hop graph."""
        # 1. Pipeline-level blocking for AINS+ARA2, ARA2+K-sparing (H01), and AINS+IEC (H02)
        for q, expect_rag_block in (
            ("Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?", False),
            ("Un patient hypertendu traité par Cozaar et Aldactone présente un risque d'interaction médicamenteuse : quel est le niveau de gravité officiel ANSM ?", True),
            ("Peut-on associer du Voltarene avec du Triatec chez un patient hypertendu ? Quel niveau ANSM précis s'applique et quel suivi est requis ?", True),
        ):
            res = reason_and_answer(q, use_llm=False, graph=self.graph)
            self.assertEqual(res["status"], "no_conclusion", q)
            self.assertEqual(res["citations"], [], q)
            inter_findings = [f for f in res["symbolic_findings"] if "INTERAGIT_AVEC" in str(f.get("path", []))]
            self.assertEqual(inter_findings, [], q)
            self.assertEqual(res["trace"].get("graph_paths", []), [], q)
            trace_cids = [str(d.get("chunk_id") or "") for d in res["trace"].get("documents_retrieved", [])]
            self.assertFalse(any(cid.startswith("ansm_") for cid in trace_cids), (q, trace_cids))
            if expect_rag_block:
                self.assertTrue(
                    any(c.get("type") == "unreviewed_ansm_rag_blocked" for c in res["conflicts"]),
                    (q, res["conflicts"]),
                )

        # 2. Second defense layer: even if raw triples_ansm_interactions.jsonl edges are built into a graph, multi-hop stays blocked
        chunks = load_chunks(ROOT / "data" / "chunks.jsonl")
        ansm_entries = ROOT / "data" / "records" / "ansm_entries.jsonl"
        if ansm_entries.exists():
            chunks.update(load_chunks(ansm_entries))
        t_files = [
            ROOT / "data" / "graph" / "triples_ansm.jsonl",
            ROOT / "data" / "graph" / "triples_ansm_interactions.jsonl",
        ]
        valid_raw, _ = load_triples(t_files, chunks)
        facts_raw, _ = dedupe_triples(valid_raw)
        G_raw = build_graph(facts_raw, load_entities(ROOT / "data" / "entities.csv"))
        self.assertEqual(query_multi_hop(G_raw, "DRUG_03_diclofenac", "DRUG_32_losartan")["count"], 0)
        self.assertEqual(query_multi_hop(G_raw, "DRUG_03_diclofenac", "DRUG_30_ramipril")["count"], 0)
        self.assertEqual(query_multi_hop(G_raw, "DRUG_32_losartan", "DRUG_39_spironolactone")["count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
