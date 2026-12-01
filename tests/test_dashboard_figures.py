"""Figure calculations use synthetic data; the committed figures use the raw audit."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dashboard.figures import generate, series


class FigureTests(unittest.TestCase):
    def data(self):
        return {"snapshot": {"period": [2024, 2025], "coverage": {
            "crash": {"min": "2024-02-28", "max": "2025-02-28", "unobserved_month_count": 21},
            "inspection": {"min": None, "max": None, "unobserved_month_count": 24}}},
            "activity": [{"source": "crash", "year": year, "month": month, "state": state,
                          "matched": matched, "unmatched": 1, "unidentified": 2}
                         for year, month, state, matched in [(2024, 2, "NJ", 7), (2024, 4, "NJ", 17), (2025, 2, "Unknown", 27)]],
            "carriers": [{"dimension": d, "category": c, "year": 2024, "crash_records": 24}
                         for d, c in [("fleet", "0"), ("operation", "A")]]}

    def test_denominators_gaps_and_alternative_dimensions(self):
        result = series(self.data())
        self.assertEqual([r["value"] for r in result["annual-crashes"]], [30, 30])
        self.assertTrue(all(r["partial"] for r in result["annual-crashes"]))
        months = result["calendar-month-crashes"]
        self.assertEqual((months[0]["value"], months[0]["months"]), (None, 0))
        self.assertEqual((months[1]["value"], months[1]["months"]), (30, 1))
        self.assertEqual((months[3]["value"], months[3]["months"]), (20, 1))
        self.assertTrue(all(r["coverage"] == "unobserved" for r in result["inspection-coverage"]))
        self.assertEqual(sum(r["value"] for r in result["crash-linkage"]), 60)
        self.assertEqual(sum(r["value"] for r in result["matched-fleet"]), 24)
        self.assertEqual(sum(r["value"] for r in result["matched-operation"]), 24)
        self.assertIn("Unknown", [r["label"] for r in result["crash-jurisdictions"]])

    def test_partial_boundaries_and_leap_month(self):
        data = self.data()
        data["snapshot"]["coverage"]["crash"]["min"] = "2024-02-01"
        result = series(data)
        self.assertEqual(result["calendar-month-crashes"][1]["value"], 20)
        data["snapshot"]["coverage"]["inspection"] = {
            "min": "2024-02-01", "max": "2024-02-28", "unobserved_month_count": 23}
        data["activity"].append({"source": "inspection", "year": 2024, "month": 2, "state": "NJ",
                                 "matched": 1, "unmatched": 0, "unidentified": 0})
        self.assertEqual(series(data)["inspection-coverage"][1]["coverage"], "partial boundary")
        data["snapshot"]["coverage"]["inspection"]["max"] = "2024-02-29"
        self.assertEqual(series(data)["inspection-coverage"][1]["coverage"], "observed")

    def test_figures_refuse_a_different_snapshot_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            audit = root / "audit.json"
            audit.write_text(json.dumps({"checks_passed": True, "snapshot_id": "different"}), encoding="utf-8")
            with patch("dashboard.figures.verify_bundle", return_value={"snapshot": {"id": "expected"}}):
                with self.assertRaisesRegex(ValueError, "matching successful"):
                    generate(root, audit, root / "figures")
            self.assertFalse((root / "figures").exists())

    def test_figures_refuse_an_old_audit_after_manifest_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "manifest.json").write_text("modified bundle", encoding="utf-8")
            audit = root / "audit.json"
            audit.write_text(json.dumps({"checks_passed": True, "snapshot_id": "same", "raw_inputs_sha256": {},
                                         "export_manifest_sha256": "previous bundle"}), encoding="utf-8")
            with patch("dashboard.figures.verify_bundle", return_value={"snapshot": {"id": "same", "inputs": {}}}):
                with self.assertRaisesRegex(ValueError, "matching successful"):
                    generate(root, audit, root / "figures")
            self.assertFalse((root / "figures").exists())
