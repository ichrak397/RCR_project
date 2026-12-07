"""
test_reasoning_w4.py
8 end-to-end integration tests for the Pharmeazor Semaine 4 neuro-symbolic
reasoning pipeline (src/reasoning_pipeline.py).

Run with:
    python -m unittest tests/test_reasoning_w4.py -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.reasoning_pipeline import SAFETY_NOTICE, load_reasoning_graph, reason_and_answer


class TestReasoningPipelineW4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = load_reasoning_graph()

    def _assert_valid_finding_contract(self, finding: dict, require_evidence: bool = True):
        self.assertIn("rule", finding)
        self.assertIn("path", finding)
        self.assertIn("conclusion", finding)
        self.assertTrue(finding["rule"])
        self.assertIsInstance(finding["path"], list)
        self.assertGreaterEqual(len(finding["path"]), 3)
        self.assertTrue(finding["conclusion"])
        if require_evidence:
            evs = finding.get("evidence", [])
            self.assertGreater(len(evs), 0, f"Missing evidence in finding: {finding}")
            for ev in evs:
                self.assertTrue(ev.get("chunk_id"))
                self.assertTrue(ev.get("source"))
                self.assertTrue(ev.get("citation"))

    def test_1_multihop_brand_dci_interaction_ansm(self):
        """Test 1: Multi-hop Brand -> DCI -> Classe -> INTERAGIT_AVEC (2-3 hops) preserving ANSM level."""
        res = reason_and_answer(
            "Peut-on associer Voltarene et Cozaar ? Quel est le niveau d'interaction ANSM ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        self.assertEqual(set(res["resolved_drugs"]), {"DRUG_03_diclofenac", "DRUG_32_losartan"})
        inter_findings = [
            f for f in res["symbolic_findings"]
            if f.get("niveau_ansm") is not None
        ]
        self.assertGreater(len(inter_findings), 0, res)
        top = inter_findings[0]
        self._assert_valid_finding_contract(top)
        self.assertEqual(top["niveau_ansm"], "precaution_emploi")
        self.assertIn("CONTIENT", top["path"])
        self.assertIn("INTERAGIT_AVEC", top["path"])
        self.assertIn("precaution_emploi", res["answer"])

    def test_2_class_inheritance_rule(self):
        """Test 2: Class -> Substance inheritance rule (AINS + Acide acetylsalicylique)."""
        res = reason_and_answer(
            "Peut-on associer ibuprofène et acide acétylsalicylique ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        inherited = [f for f in res["symbolic_findings"] if f["rule"] == "regle_heritage_classe"]
        self.assertGreater(len(inherited), 0, res)
        levels = {f["niveau_ansm"] for f in inherited}
        self.assertTrue(levels & {"association_deconseillee", "a_prendre_en_compte"})
        for f in inherited:
            self._assert_valid_finding_contract(f)
            self.assertTrue(f["niveau_ansm"])

    def test_3_duplicate_dci_two_brands(self):
        """Test 3: Duplicate DCI rule when two brands share the same active substance."""
        res = reason_and_answer(
            "Peut-on prendre Doliprane et Paralgan en même temps ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        dups = [f for f in res["symbolic_findings"] if f["rule"] == "regle_doublon_dci"]
        self.assertGreater(len(dups), 0, res)
        self._assert_valid_finding_contract(dups[0])
        self.assertIn("DRUG_01_paracetamol", dups[0]["path"])
        self.assertIn("CONTIENT", dups[0]["path"])
        self.assertIn("surdosage", dups[0]["conclusion"].lower())

    def test_4_class_pregnancy_rule(self):
        """Test 4: Class / Pregnancy contraindication rule (AINS during pregnancy)."""
        res = reason_and_answer(
            "Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        preg = [f for f in res["symbolic_findings"] if f["rule"] == "regle_classe_grossesse"]
        self.assertGreater(len(preg), 0, res)
        self._assert_valid_finding_contract(preg[0])
        self.assertGreater(len(res["citations"]), 0)

    def test_5_substitution_equivalent_rule(self):
        """Test 5: EQUIVALENT_DE substitution rule for Algerian registered brand."""
        res = reason_and_answer(
            "Quels sont les équivalents enregistrés pour Amlor en Algérie ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "answered")
        subs = [f for f in res["symbolic_findings"] if f["rule"] == "regle_substitution_equivalent"]
        self.assertGreater(len(subs), 0, res)
        self._assert_valid_finding_contract(subs[0])
        self.assertTrue(
            "EQUIVALENT_DE" in subs[0]["path"] or "CONTIENT" in subs[0]["path"]
        )

    def test_6_typo_and_ambiguous_name(self):
        """Test 6: Typo tolerance resolves cleanly AND ambiguous multi-DCI brand is flagged."""
        res_typo = reason_and_answer(
            "Quelles sont les indications de l'amoxicyline ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res_typo["status"], "answered")
        self.assertIn("DRUG_13_amoxicilline", res_typo["resolved_drugs"])
        self.assertGreater(len(res_typo["symbolic_findings"]), 0)
        self._assert_valid_finding_contract(res_typo["symbolic_findings"][0])

        res_amb = reason_and_answer(
            "Quelle est la posologie de lotevan ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res_amb["status"], "ambiguous")
        self.assertGreaterEqual(len(res_amb.get("ambiguous_candidates", [])), 2)
        self.assertEqual(res_amb["symbolic_findings"], [])

    def test_7_no_conclusion_missing_interaction_in_graph(self):
        """Test 7: Two catalogued drugs without known interaction -> no_conclusion + safety notice."""
        res = reason_and_answer(
            "Peut-on associer paracétamol et amoxicilline ?",
            use_llm=False,
            graph=self.graph,
        )
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(res["symbolic_findings"], [])
        self.assertIn("absence de risque", res["answer"].lower())
        self.assertEqual(res["safety_notice"], SAFETY_NOTICE)

    def test_8_out_of_scope_and_missing_rcp_refusal(self):
        """Test 8: Out-of-catalogue (warfarine) & missing clinical RCP (néfopam) -> proper refusal."""
        for q in (
            "Quels sont les effets indésirables du néfopam selon la notice officielle ?",
            "Quelles sont les contre-indications de la warfarine pendant la grossesse ?",
        ):
            res = reason_and_answer(q, use_llm=False, graph=self.graph)
            self.assertEqual(res["status"], "out_of_scope", q)
            self.assertEqual(res["symbolic_findings"], [], q)
            self.assertEqual(res["citations"], [], q)
            self.assertIn("absence de risque", res["answer"].lower(), q)


if __name__ == "__main__":
    unittest.main(verbosity=2)
