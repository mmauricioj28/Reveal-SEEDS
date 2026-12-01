# FMCSA presentation and research handoff

Prepared November 30, 2026 from the November 2 integration route. This is a source package for the existing team presentation, not a replacement final deck or a record of historical hours/meetings. The current team deck was inspected read-only: its substantive analysis includes FARS and VMT with a different population and time range. Keep this FMCSA segment explicitly separate; its raw counts cannot inherit those exposure denominators. No teammate slides were changed.

## Evidence and reproducible assets

The selected snapshot is `0fd4457bc8bf379f1e197b83505228f388b15cb926c6fc4fdf5c4697b18ea57a`. The [fresh raw audit](../dashboard/national-validation.json) checks all three raw hashes, 7,696 jurisdiction-month groups, 18,598 linkage cells and both carrier dimensions. The [figure manifest](figures/manifest.json) carries the complete snapshot, date range, geographic scope, units, filters, exact plotted values, denominators, captions and asset hashes for every figure. Editable SVGs and slide-ready PNGs share the same filenames.

Reproduce with `python -m dashboard.figures --export-dir dashboard/data --verification docs/dashboard/national-validation.json --output-dir figures-new` after the [export and audit steps](../dashboard/README.md). For new data, use a newly executed matching audit instead of the committed national receipt. The generator refuses an existing destination and a mismatched audit. Keep `manifest.json` beside figures distributed to the white-paper group.

| Figure and suggested placement | Supported observation for this snapshot | Interpretation to retain |
| --- | --- | --- |
| [Annual crashes](figures/annual-crashes.png), narrative 6 | 2018 has 196,568 records; 2020 has 167,613. All ten years contain records in 12 months. | Coverage presence alone does not establish complete reporting or explain the change. |
| [Calendar-month crashes](figures/calendar-month-crashes.png), narrative 7 | October mean is 17,401.5 records across 10 included Octobers; April is 14,125.4 across 10 Aprils. | These are mean monthly counts, with no adjustment for month length, travel or weather. |
| [Crash jurisdictions](figures/crash-jurisdictions.png), narrative 8 | Texas has 212,725 retained crash records, the largest count in this extract. The plot shows 12 categories; the manifest retains all 56 recorded codes/categories. | Crash location is not carrier domicile; counts do not rank safety. |
| [Inspection coverage](figures/inspection-coverage.png), narrative 5 | 27 of 120 requested months have records; October 2023 is a partial boundary and 93 months are unobserved. | Earlier absence is unknown activity, and “observed” is not complete reporting. |
| [Matched fleet](figures/matched-fleet.png), narrative 9 | The current 101+ group accounts for 486,781 matched crash records. Zero-power-unit and missing groups remain distinct. | Current Census fleet size cannot establish historical fleet size or per-carrier risk. |
| [Matched operation](figures/matched-operation.png), narrative 9 | Current operation A accounts for 1,197,577 matched crash records. Both dimensions independently total 1,445,220. | Do not add the two dimensions. Unknown classifications remain visible. |
| [Crash linkage](figures/crash-linkage.png), narrative 4 | 1,445,220 matched, 22,154 unmatched and 401,579 unidentified records sum to 1,868,953. | Identified-but-unmatched and unidentified records are distinct; both belong in overall activity. |

The suggested full captions are in the figure manifest. Research question, source file, selected dates, analytical unit, aggregation, filter configuration and caveat are recorded separately there for each figure. This table supplies the supported observation. Use all of these fields when adapting a figure for the paper; no new result should be inferred from a caption alone.

## Slide-by-slide content and speaker notes

Use the existing Rutgers title/body styles, preserve teammates' FARS narrative, and insert only the FMCSA additions agreed by the team. The sequence below is an editable content outline; adjacent items can share a slide when time is short. Aim for an eight-minute segment including the demo.

| Narrative item | Suggested slide content | Speaker notes and transition |
| --- | --- | --- |
| 1. Motivation (20 s) | “Where and when do motor carrier safety records appear?” Show two questions: activity over time/place; current characteristics of linked carriers. | “Our dashboard makes the counted population and its limits visible. This FMCSA segment complements the team's separate FARS analysis.” |
| 2. Objectives (20 s) | Reproducible exports; understandable filters; traceable figures for the paper. | “The goal is a descriptive analytical tool. A risk comparison needs additional exposure data.” |
| 3. Datasets (25 s) | Census snapshot: 4,523,548 retained entities. Crash: 1,868,953 retained records. Inspection: 5,852,073 retained records. Safety window 2016–2025. | “These are the November 2 integration inputs, not the separate October database. The Census count includes its retained registered-entity universe, not just event-bearing carriers.” |
| 4. Integration (35 s) | Raw files → identifier/date rules → three linkage statuses → DOT/year event union → national aggregates → manifest/independent audit. Use linkage figure. | “Usable identifiers absent from Census are unmatched. Missing/unusable identifiers are unidentified. Both remain in overall event views. The event union contains 1,569,209 carrier-years and 773,094 distinct event carriers; those units differ.” |
| 5. Method and coverage (35 s) | Inclusive years; event/reporting jurisdiction; null missing periods; inspection calendar. | “Inspections begin October 30, 2023. We cannot interpret the earlier blank history as no inspections. A month containing records is not necessarily complete.” |
| 6. Annual activity (25 s) | Annual crash figure; exact 2018 and 2020 values. | “The counts differ. We have not identified a causal explanation or exposure-adjusted safety effect from these aggregates.” |
| 7. Monthly comparison (25 s) | Calendar-month figure with n labels; explain October versus April. | “For each month, divide by its included observed occurrences, omitting partial source boundary months. This denominator differs from days, carriers, trips and miles.” |
| 8. Geography (25 s) | Ranked crash-location bars and full table; optional NJ 2024 demo. | “Crash STATE, inspection REPORT_STATE and Census PHY_STATE have different meanings. A high count can reflect activity scale and reporting, not higher risk.” |
| 9. Carrier characteristics (35 s) | Fleet figure; operation figure as an optional alternate, with matched total and exclusions. | “Every historical event inherits one current Census classification. Fleet and operation are alternative views of the same matched records. Carrier-years count recurring carriers again.” |
| 10. Dashboard demonstration (130 s) | Follow the six actions below; keep local figures ready. | “Watch the population line as I change filters. National carrier groups deliberately ignore a selected crash jurisdiction.” |
| 11. Limitations and future work (30 s) | Historical Census attributes; exposure; incomplete inspection history; nonrandom inspections; team review. | “Dated carrier attributes and defensible exposure measures are prerequisites for historical risk comparisons. Their absence does not prevent useful descriptive exploration.” |
| 12. Conclusions (25 s) | Recorded crash activity varies by time and place; linkage limits carrier comparisons; coverage controls inspection interpretation. | “The contribution is a tested explorer and reproducible evidence package. The team still chooses the final comparisons, slide placements and release.” |

## Six-action local demonstration

Start `python -m http.server 8000 --bind 127.0.0.1 --directory dashboard` and open `http://127.0.0.1:8000/`. No external scripts, fonts, map tiles or APIs are needed after the export exists. The browser receives only aggregates. Use **Reset all filters** before step 1.

| Action | Exact configuration and expected behavior | Presenter words |
| --- | --- | --- |
| 1 | Crash, 2016–2025, all jurisdictions, Annual. Open exact values. Total=1,868,953; 2018=196,568; 2020=167,613. | “These are retained source records, not distinct roadway incidents.” |
| 2 | Change Time grouping to Monthly, then Calendar month. October mean=17,401.5; table denominator=10/10. | “The calendar-month chart averages eligible occurrences. A blank month would stay unobserved.” |
| 3 | From/Through=2024, jurisdiction=NJ. Total=6,508. Open Geography: it compares all jurisdictions; the scope text says the trend selection does not apply. | “This first selection uses crash location. The ranked view compares jurisdictions without silently filtering to one.” |
| 4 | Reset; Records=Inspection; Time grouping=Monthly. Total=5,852,073; 27/120 months. Then years=2023: October has a boundary annotation. Calendar month omits that October. | “The first record date is October 30, 2023. Earlier gaps are not zeros or a ten-year growth trend.” |
| 5 | Reset; choose NJ; open Carrier characteristics. Scope becomes national. Matched crash total=1,445,220; excluded=423,733. Switch Power units→Carrier operation, then A: 1,197,577. | “Both dimensions describe the same matched population using current Census attributes. The exclusion card remains national even when one group is selected.” |
| 6 | Open Source and definitions, copy the fingerprint and identify the matching manifest/figure caption. Reset again. | “The paper and slides should identify this exact source and counting rule. The prepared figures are the offline fallback.” |

If the page cannot load: confirm HTTP is serving `dashboard`, verify `data/dashboard.json`, and regenerate to a new directory if its manifest fails. Never substitute a different vintage silently. If the presentation machine cannot run Python, display the committed PNG/SVG figures and read their exact-value manifest; disclose that the interactive demonstration is unavailable.

## Questions to rehearse

- **Did safety improve in 2020?** The retained count is lower than in 2018. This view lacks exposure and a causal design, so it does not establish a change in per-mile risk or its cause.
- **Does Texas have the least safe carriers?** The figure counts crash-location records. It does not measure carrier domicile, miles traveled or risk.
- **Are the 93 inspection months zero?** No; no observations are available in this extract. Do not interpolate them.
- **Does “101+” describe fleet size at the crash date?** No; it is the current Census snapshot classification.
- **Can I sum fleet and operation?** No; each independently partitions the same matched population.
- **Why is one group's exclusion card unchanged?** It reports the national unmatched/unidentified population for the selected source/years, outside all matched categories.
- **Can FMCSA counts use the FARS VMT denominator?** That requires an independently justified compatible population/time/geography design; it is not established by this dashboard.

## Week 10 release checklist

| Priority | Remaining action | Owner/dependency actually known | Evidence required |
| --- | --- | --- | --- |
| P0 | Choose final FMCSA figures and captions with research/white-paper group | Research/white-paper group; individual reviewer not assigned | Recorded figure IDs, exact window, snapshot and agreed interpretation |
| P0 | Place compatible additions into the existing team deck | Raghul: dashboard/visualization/final-presentation responsibility; team controls shared deck | Final slide text and retained caveats; no duplicate FARS/FMCSA units |
| P0 | Rehearse the six-action demo on the actual presentation computer | Presenter; hardware/access dependency | Local export loads, keyboard focus, no clipping at projector size, fallback figures available |
| P1 | Complete and reopen native Tableau workbook if needed | Dashboard group; native authoring/save and team decision | Separate data sources, example totals, coverage/nulls, packaged-path check |
| P1 | Select release host, permissions, refresh owner and archived input location | Team assignment pending | Accessible approved URL and reproducible source/archive instructions |
| P1 | Confirm final accessibility and offline reliability | Dashboard/presentation group | Desktop/mobile/presentation smoke checks on release machine; screen-reader check still pending |
| P1 | Final team sign-off on deck, paper references and release | Team review pending | Explicit review record; no sign-off is inferred from a merge |

The scholar reflection and meeting attendance are non-code activities. This package makes no claim that the planned historical ten hours were worked, that a canceled meeting occurred, or that specific mentor feedback was received.
