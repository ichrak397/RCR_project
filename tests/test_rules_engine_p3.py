#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for P3 rules engine (src/rules_engine.py).
Covers the four rule families: Inheritance, Duplicate DCI, Class/Pregnancy, Substitution.
Includes positive/negative/missing-info/conflicting-evidence/duplicate/invalid-substitution cases,
and checks explanations + evidence traceability.
"""
from __future__ import annotations

import unittest
import sys
from pathlib import Path

# Ensure repo root on path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rules_engine import (
    check_inheritance_rule,
    check_duplicate_dci_rule,
    check_class_pregnancy_rule,
    check_substitution_rule,
    STATUS_PASS,
    STATUS_FAIL,
    STATUS_REVIEW,
)


class TestInheritance(unittest.TestCase):
    def test_inheritance_positive(self):
        r = check_inheritance_rule(
            child_id="BRAND_X_500mg_comprime_123",
            parent_id="DRUG_01_paracetamol",
            child_type="BRAND",
            parent_type="DRUG",
            allowed_child_types_for_parent=["BRAND"],
            permitted_properties=["dosage", "form", "registration_number"],
            child_properties=["dosage", "form"],
            evidence_sources=[{"chunk_id": "miph_row_1", "source_name": "MIPH nomenclature", "url": "https://www.miph.gov.dz/"}],
        )
        self.assertEqual(r.status, STATUS_PASS)
        self.assertIn("permitted", r.explanation.lower())
        self.assertTrue(any("chunk_id" in e for e in r.evidence_source_ids))
        d = r.to_dict()
        self.assertEqual(d.get("rule_id"), "P3-INH-001")
        self.assertIn("family", d)
        self.assertEqual(d.get("family"), d.get("rule_family"))
        for k in ("rule_id", "rule_family", "if_condition", "then_decision", "entities", "evidence_source_ids", "explanation", "status", "family"):
            self.assertIn(k, d)

    def test_inheritance_negative_forbidden_type(self):
        r = check_inheritance_rule(
            child_id="SOMETHING_ELSE",
            parent_id="DRUG_01_paracetamol",
            child_type="RANDOM_TYPE",
            parent_type="DRUG",
            allowed_child_types_for_parent=["BRAND"],
            permitted_properties=["dosage"],
            child_properties=["dosage"],
        )
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("not permitted", r.explanation.lower())

    def test_inheritance_missing_info(self):
        r = check_inheritance_rule(
            child_id="",
            parent_id="DRUG_01_paracetamol",
            child_type="BRAND",
            parent_type="DRUG",
            allowed_child_types_for_parent=["BRAND"],
        )
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("missing", r.explanation.lower())

    def test_inheritance_forbidden_property(self):
        r = check_inheritance_rule(
            child_id="BRAND_Y",
            parent_id="DRUG_01_paracetamol",
            child_type="BRAND",
            parent_type="DRUG",
            allowed_child_types_for_parent=["BRAND"],
            permitted_properties=["dosage"],
            child_properties=["dosage", "secret_field"],
        )
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("not permitted", r.explanation.lower())

    def test_inheritance_empty_allowlist_review(self):
        r = check_inheritance_rule(
            child_id="BRAND_Y",
            parent_id="DRUG_01_paracetamol",
            child_type="BRAND",
            parent_type="DRUG",
            allowed_child_types_for_parent=[],
            permitted_properties=["dosage"],
            child_properties=["dosage"],
        )
        self.assertEqual(r.status, STATUS_REVIEW)

    def test_inheritance_missing_permitted_properties_with_child_props_review(self):
        r = check_inheritance_rule(
            child_id="BRAND_Y",
            parent_id="DRUG_01_paracetamol",
            child_type="BRAND",
            parent_type="DRUG",
            allowed_child_types_for_parent=["BRAND"],
            permitted_properties=None,
            child_properties=["dosage"],
        )
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("permitted", r.explanation.lower())


class TestDuplicateDCI(unittest.TestCase):
    def test_duplicate_dci_positive_no_duplicates(self):
        recs = [
            {"entity_id": "DRUG_01_paracetamol", "entity_type": "DRUG", "dci": "paracetamol"},
        ]
        rs = check_duplicate_dci_rule(records=recs, evidence_sources=[{"provenance_id": "P-1"}])
        self.assertTrue(any(r.status == STATUS_PASS for r in rs))
        self.assertTrue(any("No duplicate" in r.explanation or "no duplicate" in r.explanation.lower() or r.rule_id == "P3-DDCI-004" for r in rs))
        for r in rs:
            d = r.to_dict()
            self.assertIn("family", d)
            self.assertEqual(d.get("family"), d.get("rule_family"))
            self.assertTrue(d.get("explanation"))

    def test_duplicate_dci_negative_two_drug_same_dci(self):
        recs = [
            {"entity_id": "DRUG_01_paracetamol", "entity_type": "DRUG", "dci": "paracetamol"},
            {"entity_id": "DRUG_01B_paracetamol", "entity_type": "DRUG", "dci": "Paracétamol"},
        ]
        rs = check_duplicate_dci_rule(records=recs)
        self.assertTrue(any(r.status == STATUS_FAIL for r in rs))
        self.assertTrue(any("duplicate active-substance" in r.explanation.lower() for r in rs))

    def test_duplicate_dci_brands_same_dci_ok(self):
        recs = [
            {"entity_id": "BRAND_A", "entity_type": "BRAND", "dci": "ibuprofene", "registration_number": "R1"},
            {"entity_id": "BRAND_B", "entity_type": "BRAND", "dci": "ibuprofene", "registration_number": "R2"},
        ]
        rs = check_duplicate_dci_rule(records=recs)
        self.assertTrue(any(r.status == STATUS_PASS for r in rs))
        self.assertTrue(any("preserve" in r.explanation.lower() for r in rs))

    def test_duplicate_dci_missing_info(self):
        recs = [
            {"entity_id": "X1", "entity_type": "BRAND", "dci": ""},
            {"entity_id": "X2", "entity_type": "BRAND", "dci": "diclofenac"},
        ]
        rs = check_duplicate_dci_rule(records=recs)
        self.assertTrue(any(r.status == STATUS_REVIEW for r in rs))
        self.assertTrue(any("missing" in r.explanation.lower() for r in rs))

    def test_duplicate_dci_empty_records_review(self):
        rs = check_duplicate_dci_rule(records=[])
        self.assertTrue(len(rs) >= 1)
        self.assertTrue(any(r.status == STATUS_REVIEW and r.rule_id == "P3-DDCI-000" for r in rs))

    def test_duplicate_dci_single_brand_only_group(self):
        recs = [
            {"entity_id": "BRAND_ONLY", "entity_type": "BRAND", "dci": "metronidazole", "registration_number": "R9"},
        ]
        rs = check_duplicate_dci_rule(records=recs)
        self.assertTrue(any(r.status == STATUS_PASS and r.rule_id == "P3-DDCI-004" for r in rs))

    def test_duplicate_dci_mixed_unclear_types_review(self):
        recs = [
            {"entity_id": "DRUG_MIX", "entity_type": "DRUG", "dci": "xdrug"},
            {"entity_id": "BRAND_MIX", "entity_type": "BRAND", "dci": "xdrug"},
        ]
        rs = check_duplicate_dci_rule(records=recs)
        self.assertTrue(any(r.status == STATUS_REVIEW and r.rule_id == "P3-DDCI-005" for r in rs))
        self.assertTrue(any("review" in r.explanation.lower() or "verify" in r.explanation.lower() for r in rs))


class TestClassPregnancy(unittest.TestCase):
    def test_pregnancy_positive_allowed_with_evidence(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_20_ciprofloxacine",
            substance_label="ciprofloxacine",
            drug_class="Fluoroquinolones",
            pregnancy_status="allowed",
            pregnancy_evidence=[{"note": "document states allowed under conditions", "chunk_id": "x"}],
            conflicting_evidence=False,
            evidence_sources=[{"chunk_id": "cipro_preg_001", "source_name": "DailyMed", "url": "https://dailymed.nlm.nih.gov/"}],
        )
        self.assertEqual(r.status, STATUS_PASS)
        self.assertTrue(r.evidence_source_ids)
        d = r.to_dict()
        self.assertEqual(d.get("family"), d.get("rule_family"))
        self.assertEqual(d.get("family"), "Class/Pregnancy")
        self.assertTrue(d.get("explanation"))

    def test_pregnancy_negative_contraindicated_with_evidence(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_03_diclofenac",
            drug_class="AINS",
            pregnancy_status="contraindicated",
            pregnancy_evidence=[{"chunk_id": "diclo_preg"}],
            evidence_sources=[{"chunk_id": "diclo_preg", "source_name": "DailyMed"}],
        )
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("contraind", r.explanation.lower())

    def test_pregnancy_missing_evidence(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_01_paracetamol",
            drug_class="Analgesic",
            pregnancy_status=None,
            pregnancy_evidence=[],
        )
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("no explicit documentary", r.explanation.lower())

    def test_pregnancy_conflicting_evidence(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_02_ibuprofene",
            drug_class="AINS",
            pregnancy_status="caution",
            pregnancy_evidence=[{"chunk_id": "a"}, {"chunk_id": "b"}],
            conflicting_evidence=True,
            evidence_sources=[{"chunk_id": "a"}, {"chunk_id": "b"}],
        )
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("conflict", r.explanation.lower())

    def test_pregnancy_caution_with_evidence_review(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_02_ibuprofene",
            drug_class="AINS",
            pregnancy_status="caution",
            pregnancy_evidence=[{"chunk_id": "c1"}],
            conflicting_evidence=False,
            evidence_sources=[{"chunk_id": "c1"}],
        )
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("caution", r.explanation.lower())

    def test_pregnancy_unknown_status_with_evidence_review(self):
        r = check_class_pregnancy_rule(
            substance_id="DRUG_01_paracetamol",
            drug_class="Analgesic",
            pregnancy_status="unknown",
            pregnancy_evidence=[{"chunk_id": "u1"}],
            conflicting_evidence=False,
        )
        self.assertEqual(r.status, STATUS_REVIEW)


class TestSubstitution(unittest.TestCase):
    def test_substitution_positive(self):
        a = {
            "product_id": "BRAND_PARALGAN_500_comprime_REG1",
            "dci": "paracetamol",
            "dosage": "500 mg",
            "form": "comprimé",
            "registration_number": "REG-001",
            "registration_valid": True,
            "registration_evidence_ids": ["miph_row_214"],
        }
        b = {
            "product_id": "BRAND_DOLIPRANE_500_comprime_REG2",
            "dci": "paracétamol",
            "dosage": "500 mg",
            "form": "comprimé",
            "registration_number": "REG-002",
            "registration_valid": True,
            "registration_evidence_ids": ["miph_row_999"],
        }
        r = check_substitution_rule(product_a=a, product_b=b, evidence_sources=[{"source_name": "MIPH nomenclature"}])
        self.assertEqual(r.status, STATUS_PASS)
        self.assertIn("same dci", r.explanation.lower())
        d = r.to_dict()
        self.assertEqual(d.get("family"), d.get("rule_family"))
        self.assertEqual(d.get("family"), "Substitution")
        self.assertTrue(any("reg_A" in x or "reg_B" in x for x in d.get("evidence_source_ids", [])))
        for k in ("rule_id", "if_condition", "then_decision", "entities", "explanation", "status"):
            self.assertIn(k, d)
            self.assertTrue(d.get(k) or k == "entities")

    def test_substitution_negative_different_dosage(self):
        a = {"product_id": "A", "dci": "ibuprofene", "dosage": "200 mg", "form": "comprimé", "registration_number": "R1", "registration_valid": True, "registration_evidence_ids": ["e1"]}
        b = {"product_id": "B", "dci": "ibuprofene", "dosage": "400 mg", "form": "comprimé", "registration_number": "R2", "registration_valid": True, "registration_evidence_ids": ["e2"]}
        r = check_substitution_rule(product_a=a, product_b=b)
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("dosage differs", r.explanation.lower())

    def test_substitution_negative_different_dci(self):
        a = {"product_id": "A", "dci": "ibuprofene", "dosage": "200 mg", "form": "comprimé", "registration_number": "R1", "registration_valid": True, "registration_evidence_ids": ["e1"]}
        b = {"product_id": "B", "dci": "diclofenac", "dosage": "200 mg", "form": "comprimé", "registration_number": "R2", "registration_valid": True, "registration_evidence_ids": ["e2"]}
        r = check_substitution_rule(product_a=a, product_b=b)
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("dci differs", r.explanation.lower())

    def test_substitution_negative_different_form(self):
        a = {"product_id": "A", "dci": "ibuprofene", "dosage": "200 mg", "form": "comprimé", "registration_number": "R1", "registration_valid": True, "registration_evidence_ids": ["e1"]}
        b = {"product_id": "B", "dci": "ibuprofene", "dosage": "200 mg", "form": "gelule", "registration_number": "R2", "registration_valid": True, "registration_evidence_ids": ["e2"]}
        r = check_substitution_rule(product_a=a, product_b=b)
        self.assertEqual(r.status, STATUS_FAIL)
        self.assertIn("form differs", r.explanation.lower())

    def test_substitution_invalid_missing_registration_evidence(self):
        a = {"product_id": "A", "dci": "diclofenac", "dosage": "50 mg", "form": "comprimé", "registration_number": "", "registration_valid": False, "registration_evidence_ids": []}
        b = {"product_id": "B", "dci": "diclofenac", "dosage": "50 mg", "form": "comprimé", "registration_number": "R2", "registration_valid": True, "registration_evidence_ids": ["e2"]}
        r = check_substitution_rule(product_a=a, product_b=b)
        self.assertIn(r.status, (STATUS_FAIL, STATUS_REVIEW))
        self.assertIn("registration", r.explanation.lower())

    def test_substitution_registration_valid_but_no_number_no_evidence_conservative(self):
        a = {"product_id": "A", "dci": "diclofenac", "dosage": "50 mg", "form": "comprimé", "registration_number": "", "registration_valid": True, "registration_evidence_ids": []}
        b = {"product_id": "B", "dci": "diclofenac", "dosage": "50 mg", "form": "comprimé", "registration_number": "R2", "registration_valid": True, "registration_evidence_ids": ["e2"]}
        r = check_substitution_rule(product_a=a, product_b=b)
        # current conservative behavior: evidence not established => not PASS; implementation returns FAIL when valid flags not None
        self.assertIn(r.status, (STATUS_FAIL, STATUS_REVIEW))
        self.assertIn("registration", r.explanation.lower())

    def test_substitution_missing_info(self):
        a = {"product_id": "A", "dci": "paracetamol", "dosage": "", "form": "comprimé", "registration_valid": True}
        b = {"product_id": "B", "dci": "paracetamol", "dosage": "500 mg", "form": "comprimé", "registration_valid": True}
        r = check_substitution_rule(product_a=a, product_b=b)
        self.assertEqual(r.status, STATUS_REVIEW)
        self.assertIn("missing", r.explanation.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
