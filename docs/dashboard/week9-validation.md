# Week 9 engineering validation

Executed November 30, 2026 (America/New_York). UTC audit timestamps can fall on December 1. This record describes implementation and verification performed now; the November 16–20 plan defines scope, not work dates or hours. No timesheet, correspondence, meeting record or reflection was changed.

## Baseline and contribution boundary

Initial remote `main`: `d6a1298d7df0ad1d62bc17583eecf99623e4ebb4`. Existing contributions #20 and #21 were open with unchanged heads `8c0aaca539f592eb5d7a40ac11650d3d1851bb90` and `08f8c7cce4f3ba953a4cfbba5ab6c635e765e965`. Both authors were RaghulKS, both based on main, and their file changes did not overlap. Source, tests, documentation and diffs were inspected. The active Protect Main ruleset required PRs, zero approving reviews and no status checks. No protection bypass was used.

| Baseline executed | Python tests | JavaScript tests |
| --- | ---: | ---: |
| Initial main | 14 passed | Not present |
| Repair branch #20 | 15 passed | Not present |
| Explorer branch #21 | 27 passed | 3 passed |
| Combined integration tree | 28 passed | 3 passed |

The GitHub connector could read PRs but returned 403 for merging. The authenticated GitHub browser UI successfully merged #20 as `17dc749e6d745ed77e393e3548c01bd8d0cc05c1` and #21 as `4b266ef7ab08b1a6356d2b259cbc825564be396a`. Fetching confirmed the new main. The Week 9 branch incorporates that baseline.

PRs #11–14 remain open as a stack: #11 targets `ayaan/data_exploration`; #12 targets #11's head; #13 targets #12's head; #14 targets #13's head. Their counted download, classification, EDA and receipt outputs were inspected as source context. They were not imported into main. The dashboard consumes the archived run and independent receipt from `cc4143ae0feb318e5678163a77c31277c60ac710`. Already-merged #16 supplies the October integrated DuckDB/seasonal route; #17–19 supply the Census/crash database and organization work. Those implementations were retained.

Existing functionality includes DuckDB aggregation, inclusive time/state exploration, calendar-month means, carrier grouping, missing/partial periods and the original six-action guide. New Week 9 work hardens input/output provenance and contracts, independently audits raw records, improves filter/accessible chart behavior, and produces a reusable presentation package. No performance speedup is claimed.

## Commands and environments

Equivalent commands from the repository root:

```sh
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
node tests/dashboard.browser.cjs
python -m dashboard.export --run-dir ../integration/outputs/safety_run_2016_2025 --receipt ../integration/docs/full_dataset_validation.json --output-dir dashboard/data
python -m dashboard.verify --export-dir dashboard/data --raw-dir ../integration/data --receipt ../integration/docs/full_dataset_validation.json --output audit-new.json
python -m dashboard.figures --export-dir dashboard/data --verification audit-new.json --output-dir figures-new
git diff --check
```

The execution environment used CPython 3.12.14 on Windows, DuckDB 2.0.1, pandas 3.1.2, PyArrow 26.0.1 and Matplotlib 3.11.2. Installed requirements were isolated outside the repository. The system Python alias was unavailable, so the actual executable path was supplied explicitly with workspace-local `PYTHONPATH`. Initial sandbox test attempts failed on temporary-directory permissions; the same suites ran successfully with permitted temporary-file access. These were environment failures, not baseline application failures.

The browser test uses `CHROMIUM_PATH` pointing to an installed headless Chromium; no npm package is needed. It ran HeadlessChrome/153.0.8010.12 at 1280×900, 360×800 and 1920×1080. Checks cover chart rendering/overflow, year/jurisdiction selection, national carrier scope, operation/category selection, source changes, absent/partial inspections, calendar denominators, accessible table semantics, native Enter activation of Reset, contradictory year correction, tooltip title text, keyboard table focus and missing/malformed exports. Screenshots were reviewed locally and were not added as a screenshot dump. Native tooltip hover display and a full assistive-technology audit were not performed.

Final pre-commit results: **50 Python tests passed**, **9 JavaScript tests passed**, and all **17 browser smoke scenarios passed**. Relative to the combined baseline, this adds 22 Python tests and six JavaScript tests. The new regressions include output/receipt mutation, atomic publication failure, raw-data corruption, calendar/manifest consistency, figure-audit mismatch, untruncated carrier categories and dimension transitions. The first browser-harness runs needed navigation-readiness, scrollbar-width and Enter-event corrections; the final suite passed without changing product behavior to satisfy those harness errors.

## National reconciliation and reproducibility

The selected November 2 run is separate from the October 24 route. October counts remain attributed to the existing module documentation; its national database was not rebuilt. Fresh national verification for the selected route is recorded in [national-validation.json](national-validation.json), including actual execution time and raw hashes.

| Check | Fresh result |
| --- | --- |
| Census raw rows / valid unique DOT identifiers | 4,523,548 |
| Crash records | 1,868,953: 1,445,220 matched; 22,154 unmatched; 401,579 unidentified |
| Inspection records | 5,852,073: 5,851,766 matched; 307 unmatched; 0 unidentified |
| Source × year totals | 13 observed groups reconcile |
| Source × month totals | 147 observed groups reconcile |
| Source × year × jurisdiction | 696 groups reconcile |
| Source × year × month × jurisdiction | 7,696 groups reconcile |
| Nonzero linkage cells within those groups | 18,598 reconcile |
| Matched year/fleet and year/operation categories | 68 and 40 reconcile independently, including carrier-years and both event measures |
| DOT/year event union / distinct event carriers | 1,569,209 / 773,094 |
| Observed date bounds | Crash 2016-01-01–2025-12-31; inspection 2023-10-30–2025-12-31 |

The verifier reads raw CSVs directly and independently normalizes identifiers, dates and jurisdictions in SQL, classifies linkage by Census membership, and aggregates raw carrier attributes. It does not call the exporter's aggregation SQL. This audit deliberately supports only receipts with no excluded/duplicate raw rows and checks that assumption against actual raw identifiers/dates/statuses. It refuses other runs instead of silently claiming preprocessing parity.

Two exports of the same national inputs produced identical bytes for `activity.csv`, `calendar.csv`, `carriers.csv`, `dashboard.json` and `manifest.json`. The v1 snapshot ID remains `0fd4457bc8bf379f1e197b83505228f388b15cb926c6fc4fdf5c4697b18ea57a`. The export manifest SHA-256 is `8082f09300aaefc98d4ffb31ff75cdb9cbdcb4d42bb513c0136372d6611f097c`. The raw audit binds to that manifest; figure generation refuses changed aggregate files paired with an old audit.

Seven figures were generated from this audited bundle: annual crash counts, calendar-month means, crash jurisdictions, inspection coverage, matched fleet, matched operation and crash linkage. PNGs were visually inspected; editable SVGs and exact-value metadata are included. A source-only checksum is not treated as validation of a changed figure.

Repeating figure generation with the same audit produced identical bytes for all 15 package files, and all 14 image hashes agreed with the figure manifest. This reproducibility result applies to the recorded library environment; different renderer versions can change image bytes without changing values.

## Scope traceability and limits

| Planned activity | Implemented evidence | Status |
| --- | --- | --- |
| Nov 16: dashboard refinement | Population/linkage labels, reset, accessible captions/row headers, full carrier categories, clear chart/filter scope | Implemented and browser checked |
| Nov 17: data integration/validation | Hashed input/output manifest, atomic failure tests, strict receipts/dates, independent raw verifier | Implemented; selected national run reconciled |
| Nov 19: functionality assessment | Python/JavaScript regression suites and reproducible Chromium smoke test | Implemented and executed; screen-reader audit pending |
| Nov 20: demonstration/presentation | Seven audited figures, exact-value/caption manifest, twelve-part outline/speaker notes, six-action demo, research handoff and Week 10 checklist | Implemented; shared-deck placement and team sign-off pending |

The native Tableau CSV preview loaded 7 fields and 7,696 rows. Host UI interruption prevented completing/saving a workbook; no fake workbook or publication is claimed. The [construction guide](tableau/README.md) supplies exact remaining steps. Team review, final shared-deck insertion, release host, archive/refresh ownership and rehearsal on the actual presentation hardware remain collaborative dependencies. No historical carrier-risk, causality, inspection completeness or peer approval is inferred from passing engineering checks.

## Inspected PR inventory

Public repository: `mmauricioj28/Reveal-SEEDS`. Status checked during the November 30 execution. Open-PR test merge SHAs are deliberately omitted; they are not merges.

| PR | Head branch | Head SHA | Base | Status / actual merge SHA |
| --- | --- | --- | --- | --- |
| [#11](https://github.com/mmauricioj28/Reveal-SEEDS/pull/11) | `raghul/weeks5-6-full-data-validation` | `f1a9e2df45a666f473432e3ea3b504eb52ca9e4f` | `ayaan/data_exploration` | Open; unchanged |
| [#12](https://github.com/mmauricioj28/Reveal-SEEDS/pull/12) | `raghul/weeks5-6-linkage-methodology` | `02b8087c1c56b099e39d8554b9060c8781bab033` | `raghul/weeks5-6-full-data-validation` | Open; unchanged |
| [#13](https://github.com/mmauricioj28/Reveal-SEEDS/pull/13) | `raghul/weeks5-6-eda-trends` | `0a3741a4066672ee33085ab7895babe7fb70934f` | `raghul/weeks5-6-linkage-methodology` | Open; unchanged |
| [#14](https://github.com/mmauricioj28/Reveal-SEEDS/pull/14) | `raghul/weeks5-6-eda-handoff` | `cc4143ae0feb318e5678163a77c31277c60ac710` | `raghul/weeks5-6-eda-trends` | Open; unchanged |
| [#16](https://github.com/mmauricioj28/Reveal-SEEDS/pull/16) | `harika/mcmis-data-exploration` | `be2cb2ad157c0fd092d0b8c3af173832bb2298e4` | `main` | Merged · `e20c73c648d3bab3859e071979a99e405bde6e10` |
| [#17](https://github.com/mmauricioj28/Reveal-SEEDS/pull/17) | `Crash_DB_Creation` | `36bfcf2529eff3a1de7b5fd50e7e3ebdacac8fc9` | `main` | Merged · `07cd1519a117176e769896f1246ff9180ee074af` |
| [#18](https://github.com/mmauricioj28/Reveal-SEEDS/pull/18) | `File_Organization` | `83aaef854226fe46b4cb56491c698a0a1b0558ea` | `main` | Merged · `41ed530dbc59ae348105997cc4c42b4435d97e89` |
| [#19](https://github.com/mmauricioj28/Reveal-SEEDS/pull/19) | `File_Organization` | `e2fd1c0f5d0c16010b48e24fcd1e72dd466fa6e5` | `main` | Merged · `d6a1298d7df0ad1d62bc17583eecf99623e4ebb4` |
| [#20](https://github.com/mmauricioj28/Reveal-SEEDS/pull/20) | `raghul/repair-duckdb-entrypoint` | `8c0aaca539f592eb5d7a40ac11650d3d1851bb90` | `main` | Merged · `17dc749e6d745ed77e393e3548c01bd8d0cc05c1` |
| [#21](https://github.com/mmauricioj28/Reveal-SEEDS/pull/21) | `raghul/dashboard-explorer` | `08f8c7cce4f3ba953a4cfbba5ab6c635e765e965` | `main` | Merged · `4b266ef7ab08b1a6356d2b259cbc825564be396a` |

The Week 9 PR is recorded in GitHub with this validation record. The rules for main require a PR but no approving reviews or required CI status checks; domain interpretation and release sign-off remain separate team work.
