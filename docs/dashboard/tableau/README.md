# Reproduce the FMCSA worksheets in Tableau

Use the three aggregate CSVs from one manifest-verified export as **separate data sources**. Do not join activity, calendar and carrier tables. Keep `manifest.json` with the workbook and put its snapshot ID in every worksheet caption. Preserve jurisdiction fields as strings so missing/nonstandard codes remain visible.

Tableau Desktop 2026.2 loaded `activity.csv` during the November 30 refinement: the data preview displayed 7 fields and 7,696 aggregate rows. A host UI interruption prevented completion of calculated-field authoring and workbook save. Native calculation totals, packaged workbook portability and Tableau Server/Public publication remain unverified. The browser dashboard and figures are the working demonstration.

## Activity source

Create `Retained records = [Matched] + [Unmatched] + [Unidentified]`. Make Source, State, Year and Month dimensions (Year/Month whole numbers). All three linkage measures are whole numbers. Keep unknown/exceptional State values in totals.

1. Annual crashes: filter Source=`crash`, Year=2016–2025 inclusive, all states; put discrete Year on Columns and `SUM([Retained records])` on Rows; choose Line. Set the y-axis minimum to zero and label the axis “Retained crash records”. The sum must be 1,868,953; 2018=196,568 and 2020=167,613. This is a record count, not a roadway-incident or risk estimate.
2. Jurisdictions: same filters, State on Rows, `SUM([Retained records])` on Columns; descending bars. A top-12 view is optional, but offer a full table and retain all states in national totals. Texas=212,725 for this snapshot. Title “Crash records by reported location”. For inspections, change Source and title to “Inspection records by reporting jurisdiction”; never reuse the crash-location caption.
3. New Jersey check: filter Year=2024 and State=`NJ`. Crash count=6,508; inspection count=46,933. These geographical measures have different definitions.

## Coverage calendar source

Create `Month date = MAKEDATE(INT([Year]), INT([Month]), 1)`.
Create `Retained records = [Matched] + [Unmatched] + [Unidentified]` **without ZN()**: empty cells must stay null.
Create `Eligible month records = IF [Coverage] = 'observed' THEN [Retained records] END`.

- Monthly sheet: Source filter; continuous Month date on Columns and SUM(Retained records) on Rows. Show missing month positions and leave nulls as gaps. Put Coverage on Tooltip; mark “partial boundary” explicitly.
- Calendar-month mean: discrete Month on Columns, `SUM([Eligible month records]) / COUNT([Eligible month records])` on Rows; Year filters inclusive. Display `COUNT([Eligible month records])` as the denominator in Tooltip. COUNT includes observed zero values and excludes nulls and partial boundary months. For national crashes each month has n=10; October mean=17,401.5. Do not use this national calendar source for state-specific means; use the browser or export the same state/month coverage explicitly.
- Inspection coverage: Year on Rows, Month on Columns, Coverage on Color and Label; use symbols/text as well as color. National coverage has 93 unobserved months, one partial boundary (October 2023) and 26 other months with records. The first record date is 2023-10-30. “Observed” does not guarantee reporting completeness.

## Carrier source

Choose one Dimension before aggregating. Filter Dimension=`fleet` or `operation`, Year=2016–2025 and **no State filter**. Category on Rows; SUM(Crash records) on Columns. Keep `0` and `Missing` separate. Fleet order: 0, 1, 2-5, 6-20, 21-100, 101+, Missing. Operation labels: A=interstate, B=intrastate hazardous materials, C=intrastate non-hazardous; preserve missing and other codes.

Each dimension must independently total 1,445,220 matched crash records. The 101+ fleet group has 486,781; operation A has 1,197,577. Neither is a per-carrier rate. SUM(Carrier years) is the matched DOT/year event union, including carriers with either event type; it is not distinct carriers or a source-specific exposure denominator. Null inspection years stay null. Exclusions are obtained independently from national activity: 22,154 unmatched and 401,579 unidentified crashes. Do not sum fleet and operation totals together.

## Manual workbook acceptance and save

- Verify the example totals and snapshot ID against [national-validation.json](../national-validation.json) and the figure manifest.
- Test Source and Year filters per data source; avoid “apply to all related data sources” that propagates unsupported geography.
- Add captions explaining observation coverage, linkage exclusions, current Census characteristics and lack of exposure adjustment.
- Save a local packaged workbook only after the worksheets pass. Reopen on the presentation machine to test relative packaged paths and aggregate data availability.
- Agree on hosting, access, refresh owner and research review with the team before publishing. No publication or team approval is claimed here.
