import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath("src"))

from tools_clinical import (
    calculate_cockcroft_gault,
    check_max_daily_dose,
    query_openfda_label,
    route_and_execute_tools,
)

REQUIRED_KEYS = {"tool_name", "input", "output", "status", "latency_ms"}
ALLOWED_STATUSES = {"PASS", "warning", "error", "unavailable"}


class TestClinicalToolsOffline(unittest.TestCase):
    """Tests unitaires deterministes sans dependance reseau (calculs + cache/fallback)."""

    def _assert_contract(self, res: dict):
        self.assertTrue(REQUIRED_KEYS.issubset(res.keys()))
        self.assertIn(res["status"], ALLOWED_STATUSES)
        self.assertIsInstance(res["latency_ms"], float)

    def test_01_cockcroft_normal(self):
        res = calculate_cockcroft_gault(age_years=35, weight_kg=75, creatinine_umol_l=80, sex="M")
        self._assert_contract(res)
        self.assertEqual(res["status"], "PASS")
        self.assertGreaterEqual(res["output"]["clearance_ml_min"], 60.0)

    def test_02_cockcroft_severe_renal_impairment(self):
        res = calculate_cockcroft_gault(age_years=82, weight_kg=52, creatinine_umol_l=190, sex="F")
        self._assert_contract(res)
        self.assertEqual(res["status"], "warning")
        self.assertLess(res["output"]["clearance_ml_min"], 30.0)

    def test_03_cockcroft_invalid_params(self):
        res = calculate_cockcroft_gault(age_years=-5, weight_kg=70, creatinine_umol_l=80, sex="X")
        self._assert_contract(res)
        self.assertEqual(res["status"], "error")

    def test_04_paracetamol_dose_valid(self):
        res = check_max_daily_dose(dci="paracetamol", daily_dose_mg=3000, weight_kg=70)
        self._assert_contract(res)
        self.assertEqual(res["status"], "PASS")
        self.assertFalse(res["output"]["exceeded"])

    def test_05_paracetamol_overdose_low_weight(self):
        res = check_max_daily_dose(dci="paracetamol", daily_dose_mg=3500, weight_kg=45)
        self._assert_contract(res)
        self.assertEqual(res["status"], "warning")
        self.assertTrue(res["output"]["exceeded"])

    def test_06_ibuprofene_overdose(self):
        res = check_max_daily_dose(dci="ibuprofene", daily_dose_mg=1600)
        self._assert_contract(res)
        self.assertEqual(res["status"], "warning")
        self.assertEqual(res["output"]["max_daily_dose_mg"], 1200.0)

    def test_07_unknown_drug_dose_unavailable(self):
        res = check_max_daily_dose(dci="amoxicilline", daily_dose_mg=2000)
        self._assert_contract(res)
        self.assertEqual(res["status"], "unavailable")

    def test_08_openfda_offline_no_cache_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "empty.json"
            res = query_openfda_label("ibuprofen", cache_path=cache_file, force_offline=True)
            self._assert_contract(res)
            self.assertEqual(res["status"], "error")
            self.assertEqual(res["output"]["provenance"], "indisponible")

    def test_09_openfda_offline_with_cache_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "cache.json"
            cache_file.write_text(
                '{"ibuprofen": {"effective_time": "20250101", "boxed_warning": "GI/CV risk", "drug_interactions": "Aspirin"}}',
                encoding="utf-8",
            )
            res = query_openfda_label("ibuprofen", cache_path=cache_file, force_offline=True)
            self._assert_contract(res)
            self.assertEqual(res["status"], "warning")
            self.assertEqual(res["output"]["provenance"], "cache")

    def test_10_router_combined_execution(self):
        tools = route_and_execute_tools(
            "Le patient prend 5 g de paracetamol par jour",
            context={"age_years": 78, "weight_kg": 55, "creatinine_umol_l": 150, "sex": "F"},
        )
        self.assertEqual(len(tools), 2)
        for t in tools:
            self._assert_contract(t)


class TestClinicalToolsLiveAndTimeout(unittest.TestCase):
    """Test separe pour l'appel reel OpenFDA (avec marque algerienne MIPH) et le scenario timeout."""

    def test_live_openfda_algerian_brand_acepral(self):
        res = query_openfda_label("Acepral", timeout=8.0)
        self.assertTrue(REQUIRED_KEYS.issubset(res.keys()))
        self.assertIn(res["status"], ALLOWED_STATUSES)
        if res["status"] == "PASS":
            self.assertEqual(res["output"]["provenance"], "live")
            self.assertIn("complementary_note", res["output"])

    def test_timeout_openfda_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = query_openfda_label("ibuprofen", timeout=0.0001, cache_path=Path(tmp) / "c.json")
            self.assertIn(res["status"], {"warning", "error"})


if __name__ == "__main__":
    unittest.main(verbosity=2)