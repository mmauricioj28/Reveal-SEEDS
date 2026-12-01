"""Independently reconcile a dashboard bundle against unchanged raw FMCSA CSVs.

This audit supports reviewed runs with no excluded or duplicate input records.
Runs requiring preprocessing exclusions must be audited with their pipeline rules.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import duckdb

from dashboard.export import calendar_rows, digest, read_json


SOURCES = ("crash", "inspection")
STATUSES = ("matched", "unmatched", "unidentified")
BUNDLE_FILES = ("activity.csv", "calendar.csv", "carriers.csv", "dashboard.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_bundle(export_dir: Path) -> dict:
    """Check the published bytes and CSV/browser agreement before using figures."""
    export_dir = Path(export_dir)
    manifest = read_json(export_dir / "manifest.json")
    require(manifest.get("version") == 1 and set(manifest.get("files", {})) == set(BUNDLE_FILES),
            "Invalid export manifest version or file inventory")
    for name in BUNDLE_FILES:
        path, expected = export_dir / name, manifest["files"][name]
        require(path.stat().st_size == expected["bytes"] and digest(path) == expected["sha256"],
                f"Export fingerprint mismatch: {name}")
    data = read_json(export_dir / "dashboard.json")
    snapshot = dict(data["snapshot"])
    fingerprint = snapshot.pop("id")
    require(data.get("version") == 1 and fingerprint == manifest["snapshot_id"] ==
            hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest(),
            "Export snapshot identity mismatch")
    for name in ("activity", "carriers", "calendar"):
        with (export_dir / (name + ".csv")).open(encoding="utf-8", newline="") as handle:
            records = list(csv.DictReader(handle))
        require(len(records) == manifest["files"][name + ".csv"]["rows"], f"CSV row count mismatch: {name}")
        expected_rows = data.get(name) if name != "calendar" else calendar_rows(
            data["activity"], snapshot["period"], snapshot["coverage"])
        if expected_rows is not None:
            require(records == [{key: "" if value is None else str(value) for key, value in row.items()}
                                for row in expected_rows], f"CSV and browser rows differ: {name}")
    return data


def verify(export_dir: Path, raw_dir: Path, receipt_path: Path) -> dict:
    """Recompute every exported activity and carrier group directly from raw data."""
    manifest_hash = digest(Path(export_dir) / "manifest.json")
    data = verify_bundle(export_dir)
    receipt = read_json(Path(receipt_path))
    period = data["snapshot"]["period"]
    require(receipt.get("checks_passed") is True and receipt["period_requested"] == period,
            "Receipt does not approve this export period")
    for source in ("census", *SOURCES):
        partition = receipt["row_partition"][source]
        require(all(partition[key] == 0 for key in ("duplicate_rows", "conflicting_duplicate_rows",
                    "excluded_identifier", "excluded_date", "excluded_window", "excluded_status")) and
                partition["input_rows"] == partition["retained_rows"],
                "Raw audit supports only receipts without excluded or duplicate records")
    paths = {source: Path(raw_dir) / (source + ".csv") for source in ("census", *SOURCES)}
    hashes = {source: digest(path) for source, path in paths.items()}
    require(all(hashes[source] == data["snapshot"]["inputs"][source] == receipt["inputs"][source]["sha256"]
                for source in paths), "Raw input fingerprint mismatch")
    manifest = read_json(Path(export_dir) / "manifest.json")
    require(digest(Path(receipt_path)) == manifest["input_documents_sha256"]["receipt"],
            "Audit receipt differs from the export receipt")
    actual = {}
    source_rows = {}
    coverage = {}
    with duckdb.connect() as con:
        # Independent SQL normalization implements the documented raw integer/date rules.
        con.execute("""
            CREATE MACRO digits(v) AS ltrim(regexp_replace(trim(coalesce(v,'')), '\\.0+$', ''), '0');
            CREATE MACRO uint(v) AS CASE
                WHEN regexp_full_match(trim(coalesce(v,'')), '[0-9]+(\\.0+)?') AND length(digits(v)) <= 15
                THEN try_cast(coalesce(nullif(digits(v),''),'0') AS BIGINT) END;
            CREATE MACRO identifier(v) AS CASE WHEN uint(v)>0 THEN cast(uint(v) AS VARCHAR) END;
            CREATE MACRO jurisdiction(v) AS CASE
                WHEN upper(trim(coalesce(v,''))) IN ('','N/A','NULL','NAN') THEN 'missing'
                WHEN regexp_full_match(upper(trim(v)), '[A-Z]{2}') THEN upper(trim(v)) ELSE 'invalid' END;
            CREATE MACRO event_date(v) AS CASE
                WHEN regexp_full_match(trim(v), '[0-9]{8}') THEN try_strptime(trim(v), '%Y%m%d')
                WHEN regexp_full_match(trim(v), '[0-9]{4}-[0-9]{2}-[0-9]{2}') THEN try_strptime(trim(v), '%Y-%m-%d') END;
        """)
        con.read_csv(str(paths["census"]), all_varchar=True).create_view("raw_census")
        con.execute("""CREATE TABLE census AS SELECT identifier(DOT_NUMBER) dot, uint(POWER_UNITS) power,
            CASE WHEN upper(trim(coalesce(CARRIER_OPERATION,''))) IN ('','N/A','NULL','NAN') THEN 'Missing'
                 ELSE upper(trim(CARRIER_OPERATION)) END operation FROM raw_census""")
        total, identified, unique = con.execute("SELECT count(*),count(dot),count(DISTINCT dot) FROM census").fetchall()[0]
        require(total == identified == unique == receipt["row_partition"]["census"]["input_rows"],
                "Raw Census contains invalid or duplicate carrier identifiers")
        source_rows["census"] = total
        for source, key, date_column, state in (("crash", "CRASH_ID", "REPORT_DATE", "STATE"),
                                                ("inspection", "INSPECTION_ID", "INSP_DATE", "REPORT_STATE")):
            con.read_csv(str(paths[source]), all_varchar=True).create_view("raw_events", replace=True)
            con.execute(f"""CREATE OR REPLACE TABLE events AS
                SELECT identifier({key}) event_id, identifier(DOT_NUMBER) dot,
                       event_date({date_column}) date, jurisdiction({state}) state,
                       upper(trim(CI_STATUS_CODE)) status FROM raw_events""")
            total, valid, unique, bad = con.execute("""SELECT count(*),count(event_id),count(DISTINCT event_id),
                count(*) FILTER (WHERE date IS NULL OR year(date) NOT BETWEEN ? AND ?
                                 OR (?='inspection' AND status='D')) FROM events""", [*period, source]).fetchall()[0]
            require(total == valid == unique == receipt["row_partition"][source]["input_rows"] and bad == 0,
                    f"Raw {source} contains invalid/duplicate identifiers, dates, or excluded statuses")
            source_rows[source] = total
            first, last = con.execute("SELECT min(date)::DATE,max(date)::DATE FROM events").fetchall()[0]
            coverage[source] = {"min": first.isoformat() if first else None, "max": last.isoformat() if last else None}
            require(all(coverage[source][key] == data["snapshot"]["coverage"][source][key] for key in ("min", "max")),
                    f"Raw {source} date bounds disagree with the export")
            raw_groups = con.execute("""SELECT year(e.date),month(e.date),e.state,
                CASE WHEN e.dot IS NULL THEN 'unidentified' WHEN c.dot IS NULL THEN 'unmatched' ELSE 'matched' END,
                count(*) FROM events e LEFT JOIN census c USING(dot) GROUP BY ALL""").fetchall()
            for year, month, jurisdiction, status, count in raw_groups:
                actual[source, year, month, jurisdiction, status] = count
            con.execute(f"""CREATE TABLE {source}_years AS SELECT year(date) AS event_year,dot,count(*) records
                            FROM events WHERE dot IS NOT NULL GROUP BY ALL""").fetchall()
        expected = {}
        grains = set()
        for row in data["activity"]:
            grain = tuple(row[key] for key in ("source", "year", "month", "state"))
            require(grain not in grains, "Duplicate exported activity key")
            grains.add(grain)
            for status in STATUSES:
                require(type(row[status]) is int and row[status] >= 0, "Invalid exported activity count")
                if row[status]:
                    expected[*grain, status] = row[status]
            require(sum(row[status] for status in STATUSES) > 0, "Activity row has no observations")
        require(actual == expected, "Raw activity differs from exported source/month/jurisdiction/linkage groups")
        con.execute("""CREATE TABLE carrier_years AS SELECT event_year,dot,
            coalesce(c.records,0) crashes,coalesce(i.records,0) inspections
            FROM crash_years c FULL OUTER JOIN inspection_years i USING(event_year,dot)""")
        union_count, carriers = con.execute("SELECT count(*),count(DISTINCT dot) FROM carrier_years").fetchall()[0]
        require(union_count == receipt["reconciliation"]["integrated_carrier_years"] and
                carriers == receipt["reconciliation"]["integrated_distinct_carriers"],
                "Raw carrier/year union disagrees with the receipt")
        # Group raw Census attributes first; fleet labels are assigned separately in Python.
        groups = con.execute("""SELECT y.event_year,c.power,c.operation,count(*),sum(y.crashes),sum(y.inspections)
            FROM carrier_years y JOIN census c USING(dot) GROUP BY ALL""").fetchall()
    dimensions = {}
    for year, power, operation, n, crashes, inspections in groups:
        fleet = "Missing" if power is None else next(label for maximum, label in
            ((0, "0"), (1, "1"), (5, "2-5"), (20, "6-20"), (100, "21-100"), (float("inf"), "101+")) if power <= maximum)
        for dimension, category in (("fleet", fleet), ("operation", operation)):
            key = year, dimension, category
            counts = dimensions.setdefault(key, [0, 0, 0])
            for i, value in enumerate((n, crashes, inspections)):
                counts[i] += value
    observed_years = {(row["source"], row["year"]) for row in data["activity"]}
    for (year, _, _), values in dimensions.items():
        for i, source in enumerate(SOURCES, start=1):
            if (source, year) not in observed_years:
                values[i] = None
    exported = {}
    for row in data["carriers"]:
        key = row["year"], row["dimension"], row["category"]
        require(key not in exported, "Duplicate exported carrier group key")
        require(type(row["carrier_years"]) is int and row["carrier_years"] > 0 and
                all(value is None or type(value) is int and value >= 0
                    for value in (row["crash_records"], row["inspection_records"])),
                "Invalid exported carrier count")
        exported[key] = [row[field] for field in ("carrier_years", "crash_records", "inspection_records")]
    require(dimensions == exported, "Raw matched carrier dimensions differ from the export")
    require(all(digest(path) == hashes[source] for source, path in paths.items()), "Raw inputs changed during audit")
    require(digest(Path(export_dir) / "manifest.json") == manifest_hash and verify_bundle(export_dir) == data,
            "Export bundle changed during audit")
    totals = {source: {status: sum(count for (s, _, _, _, k), count in actual.items() if s == source and k == status)
                       for status in STATUSES} for source in SOURCES}
    return {"version": 1, "executed_at": datetime.now(timezone.utc).isoformat(), "checks_passed": True,
            "snapshot_id": data["snapshot"]["id"], "export_manifest_sha256": manifest_hash,
            "raw_inputs_sha256": hashes, "source_rows": source_rows,
            "coverage": coverage, "record_totals": totals, "carrier_years": union_count,
            "distinct_event_carriers": carriers, "activity_groups": len(grains),
            "linkage_groups": len(actual), "carrier_groups": len(dimensions),
            "checked_groups": {"source_year": len({grain[:2] for grain in grains}),
                               "source_month": len({grain[:3] for grain in grains}),
                               "source_year_jurisdiction": len({(grain[0], grain[1], grain[3]) for grain in grains}),
                               "source_month_jurisdiction": len(grains), "linkage_cells": len(actual),
                               "year_fleet": sum(dimension == "fleet" for _, dimension, _ in dimensions),
                               "year_operation": sum(dimension == "operation" for _, dimension, _ in dimensions)},
            "scope": "All raw records; no excluded/duplicate-input runs supported. Activity grain includes source, year, month, jurisdiction and linkage. Each carrier dimension reconciled independently."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new JSON audit receipt")
    args = parser.parse_args()
    try:
        require(not args.output.exists(), "Choose a new audit output path")
        result = verify(args.export_dir, args.raw_dir, args.receipt)
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.exit(1, f"Verification failed: {error}\n")
