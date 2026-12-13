"""
Unit & integration tests for conversational handling (greetings, personal symptoms),
fuzzy therapeutic class resolution/traversal, and clean DCI/status behavior.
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

from src.drug_resolver import (
    detect_drugs,
    detect_greeting,
    detect_symptom_intent,
    resolve_therapeutic_class,
)
from src.reasoning_pipeline import SAFETY_NOTICE, reason_and_answer


class TestConversationalAndClasses(unittest.TestCase):
    def test_greetings_detection_and_pipeline(self) -> None:
        self.assertEqual(detect_greeting("hi"), "en")
        self.assertEqual(detect_greeting("salam alikom"), "fr")
        self.assertEqual(detect_greeting("bonjour"), "fr")
        self.assertEqual(detect_greeting("مرحبا"), "ar")
        # Greeting combined with real drug question must NOT short-circuit as pure greeting
        self.assertIsNone(detect_greeting("bonjour, effets du Doliprane ?"))

        res = reason_and_answer("hi", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "answered")
        self.assertEqual(res.get("resolved_drugs"), [])
        self.assertIn("Pharmeazor", res["answer"])

    def test_personal_symptoms_fr_and_darija_refusal(self) -> None:
        for q in ("ma tete me fait mal", "rassi yawja3", "rassi ywj3", "j'ai envie de vomir"):
            symp = detect_symptom_intent(q)
            self.assertIsNotNone(symp, f"Symptom not detected for: {q}")
            res = reason_and_answer(q, use_llm=False, include_trace=True)
            self.assertEqual(res["status"], "out_of_scope", f"Unexpected status for: {q}")
            self.assertEqual(res.get("resolved_drugs"), [])
            self.assertEqual(res.get("citations"), [])
            # Safety notice must not appear twice inside answer itself
            self.assertLessEqual(res["answer"].count(SAFETY_NOTICE), 1)

    def test_prescription_request_stays_out_of_scope(self) -> None:
        q = "quel medicament prendre pour mes douleurs ?"
        self.assertEqual(resolve_therapeutic_class(q), [])
        res = reason_and_answer(q, use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")

    def test_fuzzy_therapeutic_class_ains_answered_with_graph_and_citations(self) -> None:
        for q in ("c quoi anti falamatoire", "c quoi antinflamatoire", "quels sont les AINS disponibles ?"):
            classes = resolve_therapeutic_class(q)
            self.assertTrue(classes, f"No class resolved for: {q}")
            self.assertEqual(classes[0]["class_key"], "ains")
            self.assertTrue(classes[0]["in_catalogue"])

            res = reason_and_answer(q, use_llm=False, include_trace=True)
            self.assertEqual(res["status"], "answered", f"Failed class reasoning for: {q}")
            self.assertTrue(res.get("symbolic_findings"), "Expected symbolic class traversal findings")
            self.assertTrue(res.get("citations"), "Expected grounded citations for AINS class")
            self.assertIn("DRUG_02_ibuprofene", res.get("resolved_drugs", []))

    def test_out_of_catalogue_class_stays_out_of_scope(self) -> None:
        classes = resolve_therapeutic_class("c quoi un ipp")
        self.assertTrue(classes)
        self.assertFalse(classes[0]["in_catalogue"])
        res = reason_and_answer("c quoi un ipp", use_llm=False, include_trace=True)
        self.assertEqual(res["status"], "out_of_scope")

    def test_voltarene_losartan_interaction_preserved(self) -> None:
        res = reason_and_answer(
            "Peut-on associer Voltarene et Losartan ?",
            use_llm=False,
            include_trace=True,
        )
        # Option A fail-closed: drug detection/entity resolution is preserved, but the
        # unreviewed ANSM interaction must not yield a clinical conclusion.
        # Proposition A expectation.
        self.assertEqual(res["status"], "no_conclusion")
        self.assertEqual(set(res["resolved_drugs"]), {"DRUG_03_diclofenac", "DRUG_32_losartan"})
        levels = {f.get("niveau_ansm") for f in res.get("symbolic_findings", []) if f.get("niveau_ansm")}
        self.assertEqual(levels, set())
        self.assertEqual(res["symbolic_findings"], [])
        self.assertEqual(res["citations"], [])
        gated = [cf for cf in res["conflicts"] if cf.get("type") == "unreviewed_ansm_interactions_gated"]
        self.assertTrue(gated, "Expected unreviewed ANSM interactions to be gated")
        self.assertEqual(gated[0].get("blocked_count"), 62)
        self.assertEqual(detect_drugs("Voltarene"), {"diclofenac"})


if __name__ == "__main__":
    unittest.main()
