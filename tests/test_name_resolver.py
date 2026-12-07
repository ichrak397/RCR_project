"""
test_name_resolver.py
Unit tests for P5 name normalization & resolution (src/drug_resolver.py).
Runnable directly with `python tests/test_name_resolver.py` or `pytest`.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.drug_resolver import resolve_name, resolve_query


class TestNameResolver(unittest.TestCase):
    def test_exact_dci_fr_and_case_accents(self):
        for inp, exp_id, exp_dci in [
            ("paracétamol", "DRUG_01_paracetamol", "paracetamol"),
            ("IBUPROFENE", "DRUG_02_ibuprofene", "ibuprofene"),
            ("Acide Acétylsalicylique", "DRUG_06_acide_acetylsalicylique", "acide acetylsalicylique"),
            ("amlodipine", "DRUG_27_amlodipine", "amlodipine"),
            ("cotrimoxazole", "DRUG_23_cotrimoxazole", "cotrimoxazole"),
        ]:
            res = resolve_name(inp)
            self.assertEqual(res["status"], "exact", inp)
            self.assertEqual(res["canonical_id"], exp_id, inp)
            self.assertEqual(res["canonical_dci"], exp_dci, inp)
            self.assertEqual(res["confidence"], 1.0, inp)

    def test_exact_dci_en_and_atc_and_arabic(self):
        r_en = resolve_name("acetaminophen")
        self.assertEqual(r_en["status"], "exact")
        self.assertEqual(r_en["canonical_id"], "DRUG_01_paracetamol")
        self.assertEqual(r_en["match_type"], "dci_en")

        r_atc = resolve_name("C08CA01")
        self.assertEqual(r_atc["status"], "exact")
        self.assertEqual(r_atc["canonical_id"], "DRUG_27_amlodipine")
        self.assertEqual(r_atc["match_type"], "atc")

        r_ar = resolve_name("باراسيتامول")
        self.assertEqual(r_ar["status"], "exact")
        self.assertEqual(r_ar["canonical_id"], "DRUG_01_paracetamol")
        self.assertEqual(r_ar["match_type"], "arabic")

    def test_brands_algerian_and_international(self):
        for brand, exp_id in [
            ("Doliprane", "DRUG_01_paracetamol"),
            ("Voltarene", "DRUG_03_diclofenac"),
            ("Mibral", "DRUG_27_amlodipine"),
            ("Augmentin", "DRUG_14_amoxicilline_acide_clavulanique"),
            ("Detensiel", "DRUG_34_bisoprolol"),
            ("Esidrex", "DRUG_37_hydrochlorothiazide"),
        ]:
            res = resolve_name(brand)
            self.assertEqual(res["status"], "exact", brand)
            self.assertEqual(res["canonical_id"], exp_id, brand)
            self.assertEqual(res["match_type"], "brand", brand)

    def test_fuzzy_typos(self):
        for typo, exp_id in [
            ("paracetamole", "DRUG_01_paracetamol"),
            ("ibuproffene", "DRUG_02_ibuprofene"),
            ("amoxicyline", "DRUG_13_amoxicilline"),
            ("amlodpine", "DRUG_27_amlodipine"),
            ("losartane", "DRUG_32_losartan"),
            ("ciprofloxacyn", "DRUG_20_ciprofloxacine"),
            ("dolipran", "DRUG_01_paracetamol"),
            ("voltaren", "DRUG_03_diclofenac"),
        ]:
            res = resolve_name(typo)
            self.assertEqual(res["status"], "fuzzy", f"{typo} -> {res}")
            self.assertEqual(res["canonical_id"], exp_id, f"{typo} -> {res}")
            self.assertEqual(res["match_type"], "fuzzy", typo)
            self.assertGreater(res["confidence"], 0.7, typo)

    def test_combined_medicine(self):
        res = resolve_name("amoxicilline + acide clavulanique")
        self.assertEqual(res["status"], "exact")
        self.assertEqual(res["canonical_id"], "DRUG_14_amoxicilline_acide_clavulanique")

        _, detected = resolve_query("Posologie de amoxicilline + acide clavulanique ?")
        self.assertEqual(detected, {"amoxicilline acide clavulanique"})

    def test_ambiguous_cases_explicitly_flagged(self):
        for amb in ("lotevan", "coveram", "doltram", "efferalgan", "cefuxime", "alsartan", "cef", "amox"):
            res = resolve_name(amb)
            self.assertEqual(res["status"], "ambiguous", f"{amb} -> {res}")
            self.assertIsNone(res["canonical_id"], amb)
            self.assertIsNone(res["dci_fr"], amb)
            self.assertGreaterEqual(len(res["candidates"]), 2, amb)
            self.assertTrue(res["warning"], amb)

    def test_out_of_catalogue_not_found(self):
        for ooc in ("insuline", "insuline glargine", "warfarine"):
            res = resolve_name(ooc)
            self.assertEqual(res["status"], "not_found", f"{ooc} -> {res}")
            self.assertIsNone(res["canonical_id"], ooc)
            self.assertEqual(res["confidence"], 0.0, ooc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
