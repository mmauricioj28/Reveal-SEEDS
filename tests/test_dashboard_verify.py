"""Independent raw-data checks use tiny synthetic CSVs, not national findings."""

import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from dashboard.export import calendar_rows, digest
from dashboard.verify import verify, verify_bundle


class DashboardVerificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        for source, header, rows in (
            ("census", ["dot_number", "power_units", "carrier_operation"], [(1, 0, "A"), (2, "", "C")]),
            ("crash", ["crash_id", "dot_number", "report_date", "state", "ci_status_code"],
             [(1, "0001.0", "20240101", "NJ", "C"), (2, 99, "20240101", "NJ", "C"),
              (3, 0, "20240229", "", "C"), (4, 1, "20250101", "PA", "C")]),
            ("inspection", ["inspection_id", "dot_number", "insp_date", "report_state", "ci_status_code"],
             [(5, 2, "2025-03-01", "NY", "C"), (6, 1, "20250301", "NY", "C")]),
        ):
            with (self.raw / (source + ".csv")).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(header)
                writer.writerows(rows)
        inputs = {source: digest(self.raw / (source + ".csv")) for source in ("census", "crash", "inspection")}
        snapshot = {"period": [2024, 2025], "inputs": inputs, "coverage": {
            "crash": {"min": "2024-01-01", "max": "2025-01-01", "unobserved_month_count": 21},
            "inspection": {"min": "2025-03-01", "max": "2025-03-01", "unobserved_month_count": 23}}}
        activity = [dict(zip(("source", "year", "month", "state", "matched", "unmatched", "unidentified"), row))
                    for row in (("crash", 2024, 1, "NJ", 1, 1, 0), ("crash", 2024, 2, "missing", 0, 0, 1),
                                ("crash", 2025, 1, "PA", 1, 0, 0), ("inspection", 2025, 3, "NY", 2, 0, 0))]
        carriers = [dict(zip(("year", "dimension", "category", "carrier_years", "crash_records", "inspection_records"), row))
                    for row in ((2024, "fleet", "0", 1, 1, None), (2024, "operation", "A", 1, 1, None),
                                (2025, "fleet", "0", 1, 1, 1), (2025, "fleet", "Missing", 1, 0, 1),
                                (2025, "operation", "A", 1, 1, 1), (2025, "operation", "C", 1, 0, 1))]
        self.data = {"version": 1, "snapshot": snapshot, "activity": activity, "carriers": carriers}
        self.data["calendar"] = calendar_rows(activity, snapshot["period"], snapshot["coverage"])
        self.receipt_path = self.root / "receipt.json"
        self.receipt = {"checks_passed": True, "period_requested": [2024, 2025],
            "inputs": {key: {"sha256": value} for key, value in inputs.items()},
            "row_partition": {key: {"input_rows": n, "retained_rows": n, "duplicate_rows": 0,
                "conflicting_duplicate_rows": 0, "excluded_identifier": 0, "excluded_date": 0,
                "excluded_window": 0, "excluded_status": 0} for key, n in (("census", 2), ("crash", 4), ("inspection", 2))},
            "reconciliation": {"integrated_carrier_years": 4, "integrated_distinct_carriers": 3}}
        self.write_bundle()

    def write_bundle(self):
        self.receipt_path.write_text(json.dumps(self.receipt), encoding="utf-8")
        snapshot = self.data["snapshot"]
        snapshot.pop("id", None)
        snapshot["id"] = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        (self.bundle / "dashboard.json").write_text(json.dumps(self.data), encoding="utf-8")
        files = {}
        for name in ("activity", "carriers", "calendar"):
            records = self.data.get(name, [])
            fields = list(records[0]) if records else ["source", "year", "month", "coverage"]
            with (self.bundle / (name + ".csv")).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(records)
        for path in self.bundle.iterdir():
            if path.name == "manifest.json":
                continue
            files[path.name] = {"sha256": digest(path), "bytes": path.stat().st_size}
            if path.suffix == ".csv":
                files[path.name]["rows"] = len(self.data.get(path.stem, []))
        manifest = {"version": 1, "snapshot_id": snapshot["id"], "files": files,
                    "input_documents_sha256": {"receipt": digest(self.receipt_path)}}
        (self.bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def audit(self):
        return verify(self.bundle, self.raw, self.receipt_path)

    def test_raw_sql_reconciles_all_linkage_and_carrier_groups(self):
        result = self.audit()
        self.assertTrue(result["checks_passed"])
        self.assertEqual(result["source_rows"], {"census": 2, "crash": 4, "inspection": 2})
        self.assertEqual(result["record_totals"]["crash"], {"matched": 2, "unmatched": 1, "unidentified": 1})
        self.assertEqual((result["activity_groups"], result["carrier_groups"]), (4, 6))
        self.assertIn("+00:00", result["executed_at"])
        self.assertEqual(result["export_manifest_sha256"], digest(self.bundle / "manifest.json"))

    def test_changed_bundle_bytes_are_rejected(self):
        with (self.bundle / "activity.csv").open("a", encoding="utf-8") as handle:
            handle.write("changed")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            verify_bundle(self.bundle)

    def test_wrong_exported_counts_are_rejected_despite_updated_manifest(self):
        self.data["activity"][0]["matched"] += 1
        self.data["calendar"] = calendar_rows(self.data["activity"], self.data["snapshot"]["period"], self.data["snapshot"]["coverage"])
        self.write_bundle()
        with self.assertRaisesRegex(ValueError, "Raw activity differs"):
            self.audit()

    def test_wrong_carrier_dimension_is_rejected(self):
        self.data["carriers"][0]["carrier_years"] = 2
        self.write_bundle()
        with self.assertRaisesRegex(ValueError, "carrier dimensions differ"):
            self.audit()

    def test_zero_activity_row_cannot_create_an_observed_month(self):
        self.data["activity"].append({"source": "crash", "year": 2024, "month": 3, "state": "NJ",
                                      "matched": 0, "unmatched": 0, "unidentified": 0})
        self.data["snapshot"]["coverage"]["crash"]["unobserved_month_count"] -= 1
        self.data["calendar"] = calendar_rows(self.data["activity"], self.data["snapshot"]["period"], self.data["snapshot"]["coverage"])
        self.write_bundle()
        with self.assertRaisesRegex(ValueError, "no observations"):
            self.audit()

    def test_csv_and_browser_disagreement_is_rejected_even_with_new_file_hash(self):
        path = self.bundle / "activity.csv"
        path.write_text(path.read_text(encoding="utf-8").replace("NJ", "PA"), encoding="utf-8")
        manifest_path = self.bundle / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][path.name].update(sha256=digest(path), bytes=path.stat().st_size)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "CSV and browser"):
            verify_bundle(self.bundle)

    def test_raw_hash_change_is_rejected(self):
        with (self.raw / "crash.csv").open("a", encoding="utf-8") as handle:
            handle.write("7,1,20240101,NJ,C\n")
        with self.assertRaisesRegex(ValueError, "Raw input fingerprint"):
            self.audit()

    def test_inconsistent_calendar_is_rejected_even_with_new_file_hash(self):
        self.data["calendar"][0]["coverage"] = "unobserved"
        self.write_bundle()
        with self.assertRaisesRegex(ValueError, "CSV and browser rows differ: calendar"):
            verify_bundle(self.bundle)

    def test_exclusion_receipt_is_explicitly_unsupported(self):
        self.receipt["row_partition"]["crash"]["excluded_date"] = 1
        self.write_bundle()
        with self.assertRaisesRegex(ValueError, "without excluded"):
            self.audit()

    def test_invalid_raw_dates_and_duplicate_ids_are_not_hidden_by_receipt(self):
        path = self.raw / "crash.csv"
        original = path.read_text(encoding="utf-8")
        for replacement in (original.replace("20240229", "20240230"), original.replace("2,99,", "1,99,")):
            path.write_text(replacement, encoding="utf-8")
            value = digest(path)
            self.data["snapshot"]["inputs"]["crash"] = value
            self.receipt["inputs"]["crash"]["sha256"] = value
            self.write_bundle()
            with self.assertRaisesRegex(ValueError, "invalid/duplicate"):
                self.audit()
