# FMCSA activity explorer

Use this explorer to inspect when and where the extract contains crash and inspection records, then examine how many of those records link to carriers in the Company Census. The [chart definitions](charts.md) explain which comparisons each view supports. The [review and demo guide](handoff.md) includes reference values for the November run.

## Run locally

Start in this repository with Python 3.10 or later. Install the repository dependencies and run the tests.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

With Node.js 18 or newer, run `node --test tests/dashboard.test.cjs` for the browser aggregation and load-error checks. The viewer itself runs in a browser without Node.

The Week 9 refinements add a reset button, visible filter/population scope, linkage counts, accessible exact-value tables and stricter payload validation. The year endpoints are inclusive; changing one past the other moves the opposite endpoint to the same year. Source changes clear the jurisdiction selection. Geography compares all jurisdictions; carrier groups are national and explicitly disregard the trend jurisdiction filter.

The example below uses a sibling checkout called `integration` for the upstream data. Put the archived national run in its `outputs/safety_run_2016_2025` directory. Use the independent [November 2 receipt](https://github.com/mmauricioj28/Reveal-SEEDS/blob/cc4143ae0feb318e5678163a77c31277c60ac710/docs/full_dataset_validation.json) from that checkout. The builder needs `monthly_activity.parquet`, `carrier_safety_2016_2025.parquet`, `integration_validation.json` and `run_metadata.json` from the same run.

```sh
python -m dashboard.export --run-dir ../integration/outputs/safety_run_2016_2025 --receipt ../integration/docs/full_dataset_validation.json --output-dir dashboard/data
python -m http.server 8000 --bind 127.0.0.1 --directory dashboard
```

Open [the local explorer](http://127.0.0.1:8000/). The server is rooted in the dashboard directory. No carrier identifiers or row-level events are needed by the browser. For a refresh, export to a new directory, inspect its receipt and totals, then stop the server and swap directories. The exporter refuses to replace an existing export.

The exporter also writes `manifest.json`: SHA-256 and byte sizes of each output, CSV row counts, the unchanged v1 snapshot ID, and hashes of the three input documents. All two Parquets and three documents are hashed before reading and checked again immediately before publication. Output is staged beside the destination and renamed only after successful validation. This detects changes at the verification boundaries; it does not lock the input files. Existing v1 browser exports still load, but must be regenerated to obtain a manifest for the verification and figure tools.

### Independently audit and reproduce presentation figures

The raw verifier supports reviewed runs with **no excluded or duplicate input rows**. It refuses other runs, which require an independent implementation of their exclusion/deduplication rules. It reads raw Census/crash/inspection CSVs, verifies their hashes, IDs and dates, then recomputes every exported linkage/jurisdiction/month cell and both carrier dimensions. Equality at this grain also reconciles yearly, monthly, geographic and national totals. See the actual [national audit receipt](national-validation.json) and [Week 9 validation record](week9-validation.md).

```sh
python -m dashboard.verify --export-dir dashboard/data --raw-dir ../integration/data --receipt ../integration/docs/full_dataset_validation.json --output audit-new.json
python -m pip install -r requirements-presentation.txt
python -m dashboard.figures --export-dir dashboard/data --verification audit-new.json --output-dir figures-new
```

Both output paths must be new. The figure generator verifies bundle bytes, CSV/browser agreement and the matching raw-audit identity. It writes PNGs, editable SVGs and a figure manifest containing exact values, denominators, filters, source fingerprints and captions. The [presentation package](../presentation/README.md) supplies speaker notes and rehearsal steps. It supplements the existing team deck.

### Reproduce browser QA

With an installed Chromium binary, set `CHROMIUM_PATH` to its executable and run:

```sh
node tests/dashboard.browser.cjs
```

This national-snapshot smoke test uses a temporary localhost server and a separate headless browser. It exercises the documented 2016–2025/NJ examples at 1280×900, 360×800 and 1920×1080. `DASHBOARD_DATA_DIR` can select an alternative aggregate bundle; `QA_SCREENSHOT_DIR` optionally saves three review screenshots outside the repository. Synthetic edge cases run separately in the Python and JavaScript unit suites.

### Obtain the integration inputs

The [integration checkout](https://github.com/mmauricioj28/Reveal-SEEDS/tree/cc4143ae0feb318e5678163a77c31277c60ac710) has the upstream pipeline, the independent receipt and reference aggregates. Git LFS on the default branch supplies the team's separate Census and crash Parquets. It does not supply this three-source integration run. A reviewer with the archived raw files can reproduce the run separately from the dashboard branch.

```sh
git fetch origin raghul/weeks5-6-eda-handoff
git worktree add --detach ../integration cc4143ae0feb318e5678163a77c31277c60ac710
cd ../integration
python -m pip install -r requirements-parquet.txt
python -m analysis.build_safety_dataset --census data/census.csv --crashes data/crash.csv --inspections data/inspection.csv --output-dir outputs/safety_run_2016_2025 --chunk-size 200000 --parquet
```

Use archived input files whose SHA-256 values match the receipt. For a new extraction, the upstream `python -m analysis.fetch_fmcsa_extract --dataset all --output-dir data` downloads each source with its own count and hash. A new vintage needs its own reviewed receipt with raw input hashes, requested years, linkage reconciliation and observed date ranges. Preserve the pipeline version alongside it. Return to the dashboard checkout before running the export.

### Tableau

Open `calendar.csv`, `activity.csv` and `carriers.csv` as separate text data sources. The [chart definitions](charts.md) give the dimensions, measures and filters. Joining these files row by row would multiply counts. For the original October database and its existing Tableau workflow, see the [team's DuckDB module](../../Python/fmcsa_duckdb/). This viewer opens DuckDB in memory and reads Parquet directly.

The [Tableau construction guide](tableau/README.md) gives exact calculated fields, coverage-safe denominators and manual acceptance checks. No native workbook or hosted Tableau publication is included.

### If a run fails

| Symptom | Check |
| --- | --- |
| Parquet read error or a missing column | Check the integration directory and linkage schema. For separate default-branch data, use `git lfs install` and `git lfs pull` to materialize pointer files. |
| Receipt, coverage or count mismatch | Check both input vintages and the upstream commit. Preserve the discrepancy for review before generating charts. |
| Browser cannot load its export | Start HTTP in `dashboard` and confirm that `data/dashboard.json` exists beneath it. A file opened directly from disk cannot use the same fetch path reliably. |
| Empty inspection chart for an early year | Switch to the full period and read the first observed date. Absence can be a property of the extract. |
