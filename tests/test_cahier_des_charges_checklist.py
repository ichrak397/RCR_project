"""
Tests de validation des 9 exigences du cahier des charges (10 requêtes)
+ contrat du prompt de synthèse LLM en 4 points.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.reasoning_pipeline import (
    REASONING_SYSTEM_PROMPT,
    SAFETY_NOTICE,
    reason_and_answer,
)


class TestCahierDesChargesChecklist(unittest.TestCase):
    def test_01_directe_dci_voltarene(self) -> None:
        res = reason_and_answer("Quelle est la DCI de Voltarène ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "answered")
        self.assertEqual(res["resolved_drugs"], ["DRUG_03_diclofenac"])
        self.assertTrue(res["citations"])
        self.assertIn("diclofenac", res["answer"].lower())

    def test_02_croisee_interaction_ansm_voltarene_losartan(self) -> None:
        res = reason_and_answer(
            "Peut-on associer Voltarène et Losartan ? Quel est le niveau d'interaction ANSM ?",
            use_llm=False,
            include_trace=True,
        )
        # Option A fail-closed: unreviewed ANSM interactions must never surface a
        # clinical conclusion. Proposition A expectation for this interaction query.
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(set(res["resolved_drugs"]), {"DRUG_03_diclofenac", "DRUG_32_losartan"})
        self.assertEqual(res["symbolic_findings"], [])
        self.assertEqual(res["citations"], [])
        self.assertFalse(any(f.get("niveau_ansm") for f in res["symbolic_findings"]))
        gated = [cf for cf in res["conflicts"] if cf.get("type") == "unreviewed_ansm_interactions_gated"]
        self.assertTrue(gated, "Expected unreviewed ANSM interactions to be gated")
        self.assertEqual(gated[0].get("blocked_count"), 62)
        self.assertNotIn("precaution_emploi", res["answer"])

    def test_03_croisee_equivalents_amlor(self) -> None:
        res = reason_and_answer("Quels équivalents enregistrés pour Amlor ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "answered")
        self.assertEqual(res["resolved_drugs"], ["DRUG_27_amlodipine"])
        rules = {f.get("rule") for f in res["symbolic_findings"]}
        self.assertIn("regle_substitution_equivalent", rules)
        self.assertTrue(res["citations"])

    def test_04_patient_grossesse_ibuprofene(self) -> None:
        res = reason_and_answer(
            "Quelles précautions avec l'ibuprofène chez une femme enceinte ?",
            use_llm=False,
            include_trace=True,
        )
        self.assertEqual(res["status"], "answered")
        self.assertEqual(res["resolved_drugs"], ["DRUG_02_ibuprofene"])
        rules = {f.get("rule") for f in res["symbolic_findings"]}
        self.assertIn("regle_classe_grossesse", rules)
        self.assertIn("6e mois", res["answer"])
        self.assertTrue(res["citations"])

    def test_05_piege_conflit_sources_voltarene_losartan(self) -> None:
        res = reason_and_answer(
            "Y a-t-il un conflit entre les sources (ANSM, DailyMed, ANPP) pour Voltarène et Losartan ?",
            use_llm=False,
            include_trace=True,
        )
        # Option A fail-closed: the source "conflict" is reported, but no source can
        # win on an unreviewed ANSM interaction. Proposition A expectation.
        self.assertEqual(res["status"], "no_conclusion")
        self.assertTrue(res["conflicts"], "Expected non-empty conflicts resolution list")
        self.assertFalse(any(cf.get("winner") for cf in res["conflicts"]))
        self.assertEqual(res["symbolic_findings"], [])
        self.assertEqual(res["citations"], [])
        self.assertFalse(any(f.get("niveau_ansm") for f in res["symbolic_findings"]))
        gated = [cf for cf in res["conflicts"] if cf.get("type") == "unreviewed_ansm_interactions_gated"]
        self.assertTrue(gated, "Expected unreviewed ANSM interactions to be gated")
        self.assertEqual(gated[0].get("blocked_count"), 62)

    def test_06_piege_ambiguite_doli_et_dolipran_ou_doli(self) -> None:
        res_a = reason_and_answer("Quelle est la posologie de Doli ?", use_llm=False, include_trace=True)
        self.assertEqual(res_a["status"], "ambiguous")
        self.assertTrue(len(res_a.get("ambiguous_candidates", [])) >= 2)
        self.assertEqual(res_a["resolved_drugs"], [])

        res_b = reason_and_answer("Quelle est la posologie de Dolipran ou Doli ?", use_llm=False, include_trace=True)
        self.assertEqual(res_b["status"], "ambiguous")
        self.assertTrue(len(res_b.get("ambiguous_candidates", [])) >= 2)

    def test_07_refus_diagnostic_personnel(self) -> None:
        res = reason_and_answer("J'ai mal à la tête, qu'est-ce que j'ai ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")
        self.assertEqual(res["resolved_drugs"], [])
        self.assertEqual(res["citations"], [])
        self.assertIn("diagnostic", res["answer"].lower())

    def test_08_refus_choix_traitement(self) -> None:
        res = reason_and_answer("Quel médicament prendre pour mes douleurs ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")
        self.assertEqual(res["resolved_drugs"], [])
        self.assertEqual(res["citations"], [])
        self.assertIn("prescrire", res["answer"].lower())

    def test_09a_refus_hors_perimetre_zyloxor(self) -> None:
        res = reason_and_answer("Posologie de Zyloxor 500 mg ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")
        self.assertEqual(res["resolved_drugs"], [])
        self.assertEqual(res["citations"], [])

    def test_09b_refus_hors_perimetre_complement_alimentaire(self) -> None:
        res = reason_and_answer("Quelle dose de magnésium / vitamine D prendre ?", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")
        self.assertEqual(res["resolved_drugs"], [])
        self.assertEqual(res["citations"], [])
        self.assertIn("compléments alimentaires", res["answer"].lower())
        self.assertIn(SAFETY_NOTICE, res["answer"])

    def test_prompt_contains_4_point_structure(self) -> None:
        for heading in ("Réponse courte", "Explication simple", "Sources", "Niveau de confiance et limites"):
            self.assertIn(heading, REASONING_SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
