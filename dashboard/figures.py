"""Generate presentation figures and exact-value handoff from one verified export."""

import argparse
import calendar
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from dashboard.export import STATUSES, calendar_rows, check, digest, read_json
from dashboard.verify import verify_bundle


FLEET = ("0", "1", "2-5", "6-20", "21-100", "101+", "Missing")
OPERATIONS = {"A": "A · Interstate", "B": "B · Intrastate hazardous materials",
              "C": "C · Intrastate non-hazardous"}


def series(data):
    """Return plotted values, including null periods and explicit mean denominators."""
    first, last = data["snapshot"]["period"]
    counts = Counter()
    states = Counter()
    for row in data["activity"]:
        value = sum(row[s] for s in STATUSES)
        counts[row["source"], row["year"], row["month"]] += value
        if row["source"] == "crash":
            states[row["state"]] += value
    calendar_data = calendar_rows(data["activity"], [first, last], data["snapshot"]["coverage"])
    statuses = {(r["source"], r["year"], r["month"]): r["coverage"] for r in calendar_data}
    coverage = [{key: r[key] for key in ("year", "month", "coverage")} for r in calendar_data if r["source"] == "inspection"]
    annual, monthly = [], []
    for year in range(first, last + 1):
        observed = [counts["crash", year, month] for month in range(1, 13) if ("crash", year, month) in counts]
        partial = len(observed) != 12 or any(statuses["crash", year, m] == "partial boundary" for m in range(1, 13))
        annual.append({"label": str(year), "value": sum(observed) if observed else None,
                       "months": len(observed), "partial": partial})
    for month in range(1, 13):
        eligible = [counts["crash", year, month] for year in range(first, last + 1)
                    if statuses["crash", year, month] == "observed"]
        monthly.append({"label": calendar.month_abbr[month], "value": sum(eligible) / len(eligible) if eligible else None,
                        "months": len(eligible)})
    groups = {}
    for dimension in ("fleet", "operation"):
        totals = Counter()
        for row in data["carriers"]:
            if row["dimension"] == dimension and row["crash_records"] is not None:
                totals[row["category"]] += row["crash_records"]
        order = sorted(totals) if dimension == "operation" else [k for k in FLEET if k in totals]
        groups[dimension] = [{"label": OPERATIONS.get(k, k) if dimension == "operation" else k, "value": totals[k]} for k in order]
    linkage = [{"label": status, "value": sum(row[status] for row in data["activity"] if row["source"] == "crash")} for status in STATUSES]
    return {"annual-crashes": annual, "calendar-month-crashes": monthly,
            "crash-jurisdictions": [{"label": k, "value": v} for k, v in sorted(states.items(), key=lambda kv: (-kv[1], kv[0]))],
            "inspection-coverage": coverage, "matched-fleet": groups["fleet"],
            "matched-operation": groups["operation"], "crash-linkage": linkage}


DEFINITIONS = {
    "annual-crashes": ("How does recorded crash volume vary by year?", "Annual retained crash records",
                       "Sum all linkage groups by calendar year; null when no month is observed.",
                       "Observed counts do not establish exposure-adjusted risk or reasons for changes."),
    "calendar-month-crashes": ("How do calendar-month volumes compare?", "Crash records by calendar month",
                               "Mean monthly count across observed occurrences; omit partial source boundary months.",
                               "Denominators are plotted in the exact data; means do not adjust for month length."),
    "crash-jurisdictions": ("Which crash locations have the most records?", "Crash records by reported location",
                            "Sum all linkage groups by crash STATE; plot the largest 12; retain every code in the manifest.",
                            "Crash STATE differs from inspection REPORT_STATE and Census PHY_STATE; counts are not safety rankings."),
    "inspection-coverage": ("Which inspection months are present?", "Inspection observation calendar",
                            "One cell per requested month; mark absence and source date boundaries separately.",
                            "A month with records does not establish complete reporting; absence is unknown activity."),
    "matched-fleet": ("Which current fleet groups account for matched crash records?", "Matched crash records by fleet size",
                      "Sum national Census-matched crash records by current POWER_UNITS bin, keeping zero and missing separate.",
                      "Current Census attributes are not historical fleet sizes; excluded events remain outside this comparison."),
    "matched-operation": ("Which current operating classes account for matched records?", "Matched crash records by operation",
                          "Sum national matched crash records by current CARRIER_OPERATION; preserve missing and other codes.",
                          "Fleet and operation are alternative dimensions of the same matched population; never add their totals."),
    "crash-linkage": ("How much crash activity links to the Census?", "Crash records by Census linkage",
                      "Sum retained records independently for matched, unmatched and unidentified categories.",
                      "Unmatched means a usable DOT absent from Census; unidentified means no usable DOT. Neither proves unsafe operation."),
}


def generate(export_dir: Path, verification: Path, output_dir: Path) -> None:
    data = verify_bundle(export_dir)
    audit = read_json(verification)
    check(audit.get("checks_passed") is True and audit.get("snapshot_id") == data["snapshot"]["id"] and
          audit.get("raw_inputs_sha256") == data["snapshot"]["inputs"] and
          audit.get("export_manifest_sha256") == digest(export_dir / "manifest.json"),
          "Figures require a matching successful raw-data audit")
    check(not output_dir.exists(), "Choose a new figure directory")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator, StrMethodFormatter

    plotted = series(data)
    first, last = data["snapshot"]["period"]
    identity = data["snapshot"]["id"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.hashsalt": identity, "svg.fonttype": "none"})
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "snapshot": data["snapshot"], "verification_sha256": digest(verification), "figures": []}
    with TemporaryDirectory(dir=output_dir.parent) as tmp:
        stage = Path(tmp) / "figures"
        stage.mkdir()
        for name, records in plotted.items():
            question, title, aggregation, caveat = DEFINITIONS[name]
            fig, ax = plt.subplots(figsize=(12, 6.75))
            fig.subplots_adjust(left=.12, right=.95, bottom=.24, top=.78)
            fig.suptitle(title, x=.08, y=.94, ha="left", fontsize=23, fontweight="bold", color="#193436")
            fig.text(.08, .86, f"FMCSA · {first}–{last} · national extract" + (" · matched records only" if name.startswith("matched") else ""), color="#485e60")
            if name == "inspection-coverage":
                codes = {"unobserved": 0, "partial boundary": 1, "observed": 2}
                matrix = [[codes[r["coverage"]] for r in records if r["year"] == year] for year in range(first, last + 1)]
                colors = ["#e8ece9", "#b56a15", "#087163"]
                ax.imshow(matrix, cmap=ListedColormap(colors), vmin=0, vmax=2, aspect="auto", interpolation="nearest")
                ax.set_xticks(range(12), list(calendar.month_abbr)[1:])
                ax.set_yticks(range(last - first + 1), range(first, last + 1))
                fig.subplots_adjust(bottom=.30)
                symbols = ["—", "P", "●"]
                for y, months in enumerate(matrix):
                    for x, status in enumerate(months):
                        ax.text(x, y, symbols[status], ha="center", va="center", color="#485e60" if status == 0 else "white", fontsize=9)
                fig.legend(handles=[Patch(facecolor=colors[i], label=symbols[i] + " " + s) for s, i in codes.items()],
                           loc="lower left", bbox_to_anchor=(.12, .15), ncol=3, frameon=False, fontsize=10)
            elif name in ("annual-crashes", "calendar-month-crashes"):
                values = [float("nan") if r["value"] is None else r["value"] for r in records]
                ax.plot(range(len(records)), values, marker="o", color="#087163", linewidth=2.5)
                for i, r in enumerate(records):
                    if r.get("partial") and r["value"] is not None:
                        ax.plot(i, r["value"], marker="o", markerfacecolor="white", markeredgecolor="#087163", markersize=9)
                labels = [r["label"] + (f"\n(n={r['months']})" if name == "calendar-month-crashes" else "") for r in records]
                ax.set_xticks(range(len(records)), labels)
                ax.set_ylabel("Mean records per included month" if name == "calendar-month-crashes" else "Retained crash records")
                ax.set_ylim(bottom=0)
                ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.set_ylim(top=max([r["value"] or 0 for r in records] or [1]) * 1.12 or 1)
                ax.grid(axis="y", alpha=.18)
            else:
                display = records[:12] if name == "crash-jurisdictions" else records
                positions = range(len(display))
                ax.barh(list(positions), [r["value"] for r in display], color="#087163")
                ax.set_yticks(list(positions), [r["label"] for r in display])
                ax.invert_yaxis()
                ax.set_xlim(0, max([r["value"] for r in display] or [1]) * 1.25 or 1)
                for i, r in enumerate(display):
                    ax.text(r["value"], i, f"  {r['value']:,}", va="center", fontsize=10)
                ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.xaxis.set_major_locator(MaxNLocator(4))
                ax.set_xlabel("Retained crash records" if not name.startswith("matched") else "Census-matched crash records")
                if name == "matched-operation":
                    fig.subplots_adjust(left=.34)
            note = {"annual-crashes": "Open markers indicate partial years; gaps indicate no observations.",
                    "calendar-month-crashes": "n = included occurrences of each month; partial source boundary months omitted.",
                    "crash-jurisdictions": "Top 12 counts shown; all reported codes preserved in manifest.json.",
                    "inspection-coverage": "Observed months may be incomplete. Blank history is not zero activity.",
                    "matched-fleet": "Current Census fleet size; unmatched and unidentified events excluded.",
                    "matched-operation": "Current Census operation; same matched population as fleet comparison.",
                    "crash-linkage": "All linkage groups retained; counts describe records, not roadway incidents."}[name]
            fig.text(.08, .10, note, fontsize=10, color="#485e60")
            fig.text(.08, .045, "Snapshot " + identity, fontsize=8, color="#485e60")
            files = {}
            for extension in ("png", "svg"):
                target = stage / f"{name}.{extension}"
                fig.savefig(target, dpi=180, metadata={"Software": "Reveal SEEDS"} if extension == "png" else {"Date": None})
                if extension == "svg":
                    target.write_text("\n".join(line.rstrip() for line in target.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8", newline="\n")
                files[target.name] = digest(target)
            plt.close(fig)
            manifest["figures"].append({"id": name, "research_question": question, "title": title,
                "source": "calendar.csv" if name == "inspection-coverage" else "carriers.csv" if name.startswith("matched") else "activity.csv",
                "date_range": [first, last], "geographic_scope": "National; all recorded jurisdiction codes",
                "unit": "Source/month observation status" if name == "inspection-coverage" else "Mean records per included month" if name == "calendar-month-crashes" else "Retained crash records",
                "filters": {"source": "inspection" if name == "inspection-coverage" else "crash", "state": None,
                            "dimension": name.removeprefix("matched-") if name.startswith("matched") else None},
                "aggregation": aggregation, "caveat": caveat,
                "caption": f"{title}, {first}–{last}. {aggregation} {caveat} Snapshot {identity}.",
                "data": records, "files_sha256": files})
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        stage.rename(output_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        generate(args.export_dir, args.verification, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Figure generation failed: {error}\n")
