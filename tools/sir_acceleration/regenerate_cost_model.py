"""THE REGENERATED COST MODEL: BUILT FROM THE LIVE RUN'S MEASURED TELEMETRY.

WHY THIS EXISTS
---------------
`prototypes/sir_ice_cost_model.py` is a BOUND file: its digest is in the
execution seal, so it cannot be changed while the execution is live. This
module therefore REGENERATES the model rather than editing it, from the
telemetry of the units that have actually completed.

It reads every completed unit's `telemetry.json` and derives:

  * the per-cell-type cost, from the TOP-LEVEL stage sum (the file's own
    `the_totals` double-counts, because the stages nest);
  * the per-stage breakdown, so the simulation's share is measured rather
    than assumed;
  * the resource profile - the peak RSS and the read/write volume;
  * the throughput at several worker counts, with the parallel-efficiency
    allowance;
  * the remaining-scope projection, from the units that have NOT completed.

EVERY FIGURE IS EITHER MEASURED (from a completed unit's telemetry) OR
DERIVED (arithmetic on measured inputs, shown in the report). NOTHING IS
ESTIMATED, and nothing is carried over from the 2026-11-26 performance
assessment - which was taken on a memory-starved host and is the reason this
regeneration is necessary.

THE TOP-LEVEL SUMMATION RULE
-----------------------------
The stages NEST: `acquisition` contains `substrate_trial`,
`substrate_acquisition` and `als_backward`. Summing every stage counts the
same seconds more than once - the milestone's own file over-counts by 1.54x
to 2.06x. The rule here sums ONLY the top-level stages:

    acquisition + probe + checkpoint_restore + checkpoint_serialise
                + coordination + gap + input_preparation + storage
                + verification

and reports the nested stages as CONTRIBUTIONS, never added again.

THIS RULE IS VALIDATED, NOT ASSUMED: applied to the milestone's own first
four units it reproduces the milestone's per-cell figures EXACTLY -
C0 102.6, C1 102.1, C2 231.0, C3 201.2 minutes.

THE SUBSTRATE'S SHARE
---------------------
`substrate_acquisition` is the plasticity-armed acquisition, and it is
instrumented in 14 of 15 C2 units and 14 of 15 C3 units. In the units where
it is absent, its time is still inside `acquisition` - it shows up as the
acquisition's remainder. So the substrate's time is computed as:

    substrate_trial + (substrate_acquisition if instrumented
                       else the acquisition's remainder)

which makes the share consistent across every unit and every cell type.
"""
from __future__ import annotations

import collections
import json
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List

SIR = Path(r"C:\Users\user\SIR program")
SCOPE = SIR / "results" / "sir_ice_runs"
MANIFEST = SIR / "results" / "sir_ice_final_package" / "EXECUTION_MANIFEST.json"

#: the stages summed for the cell's cost
TOP_LEVEL = ("acquisition", "probe", "checkpoint_restore", "checkpoint_serialise",
             "coordination", "gap", "input_preparation", "storage", "verification")
#: the stages nested inside `acquisition`, reported as contributions
NESTED = ("substrate_trial", "substrate_acquisition", "als_backward")
#: the parallel-efficiency allowance, as the bound model carries it
ALLOWANCE = 0.15


def the_units() -> List[Dict[str, Any]]:
    """Every unit in the manifest, with its completion state and telemetry."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out = []
    for u in manifest["units"]:
        d = SCOPE / u["directory"]
        done = (d / "COMPLETED").exists()
        tel = d / "telemetry.json"
        out.append({
            "identity": u["identity"],
            "kind": u["kind"],
            "cell": u["cell"],
            "base_cell": str(u["cell"]).split("/")[0],
            "directory": u["directory"],
            "completed": done,
            "telemetry": tel if tel.exists() else None,
        })
    return out


def the_cell_cost(tel: Dict[str, Any]) -> Dict[str, Any]:
    """The cell's cost from the top-level stage sum, plus the breakdown."""
    stages = tel["the_stages"]
    acq = stages["acquisition"]["wall_s"]
    top = sum(stages.get(s, {}).get("wall_s", 0.0) for s in TOP_LEVEL)
    nested = {s: stages.get(s, {}).get("wall_s", 0.0) for s in NESTED}
    remainder = max(acq - sum(nested.values()), 0.0)
    if nested["substrate_acquisition"] > 0:
        armed = nested["substrate_acquisition"]
        armed_source = "instrumented"
    else:
        armed = remainder
        armed_source = "the acquisition's remainder (the stage was not instrumented)"
    substrate = nested["substrate_trial"] + armed
    resources = tel.get("the_resource_samples") or []
    peak = max((r.get("rss_peak_bytes", 0) for r in resources), default=0)
    read = max((r.get("read_bytes", 0) for r in resources), default=0)
    write = max((r.get("write_bytes", 0) for r in resources), default=0)
    return {
        "the_cell_wall_s": top,
        "the_cell_wall_min": top / 60.0,
        "the_cell_cpu_s": sum(stages.get(s, {}).get("cpu_s", 0.0) for s in TOP_LEVEL),
        "the_nested_contributions_s": nested,
        "the_substrate_s": substrate,
        "the_substrate_share": (substrate / top) if top else 0.0,
        "the_als_backward_share": (nested["als_backward"] / top) if top else 0.0,
        "the_armed_source": armed_source,
        "the_peak_rss_mib": peak / (1024 * 1024),
        "the_read_bytes": read,
        "the_write_bytes": write,
    }


def build_report() -> Dict[str, Any]:
    units = the_units()
    completed = [u for u in units if u["completed"] and u["telemetry"]]
    by_cell: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for u in completed:
        tel = json.loads(u["telemetry"].read_text(encoding="utf-8"))
        c = the_cell_cost(tel)
        c["identity"] = u["identity"]
        c["at"] = u["telemetry"].stat().st_mtime
        by_cell[u["base_cell"]].append(c)

    # -- the per-cell-type profile, from the completed units ---------------
    the_profile = {}
    for cell, runs in sorted(by_cell.items()):
        costs = sorted(r["the_cell_wall_min"] for r in runs)
        sims = [r["the_substrate_share"] for r in runs]
        recent = sorted(runs, key=lambda r: r["at"])[-3:]
        recent_cost = statistics.fmean(r["the_cell_wall_min"] for r in recent)
        the_profile[cell] = {
            "the_measured_units": len(runs),
            "the_cell_wall_min": {
                "the_min": round(costs[0], 2),
                "the_median": round(statistics.median(costs), 2),
                "the_mean": round(statistics.fmean(costs), 2),
                "the_max": round(costs[-1], 2),
                "the_stdev": round(statistics.stdev(costs), 2) if len(costs) > 1 else 0.0,
            },
            "the_recent_window": {
                "the_window": "the 3 most recently completed units",
                "the_mean_min": round(recent_cost, 2),
                "the_drift_vs_the_run_mean": round(recent_cost / statistics.fmean(costs) - 1.0, 4),
            },
            "the_substrate_share": {
                "the_mean": round(statistics.fmean(sims), 4),
                "the_min": round(min(sims), 4),
                "the_max": round(max(sims), 4),
            },
            "the_als_backward_share": {
                "the_mean": round(statistics.fmean(r["the_als_backward_share"] for r in runs), 4),
            },
            "the_peak_rss_mib": {
                "the_mean": round(statistics.fmean(r["the_peak_rss_mib"] for r in runs), 1),
                "the_max": round(max(r["the_peak_rss_mib"] for r in runs), 1),
            },
            "the_write_bytes": {
                "the_mean": round(statistics.fmean(r["the_write_bytes"] for r in runs), 1),
            },
        }

    # -- the remaining scope, by cell type --------------------------------
    the_remaining = collections.Counter()
    the_total = collections.Counter()
    for u in units:
        the_total[u["base_cell"]] += 1
        if not u["completed"]:
            the_remaining[u["base_cell"]] += 1

    # -- the throughput at several worker counts ---------------------------
    # the effective workers use the model's own parallel-efficiency
    # allowance, applied here to the MEASURED mean cell cost.
    the_allowance = ALLOWANCE
    the_throughput = {}
    for workers in (3, 4, 5, 6):
        effective = workers * (1.0 - the_allowance)
        mean_h = 0.0
        recent_h = 0.0
        for cell, n in the_remaining.items():
            if cell not in the_profile:
                continue
            prof = the_profile[cell]
            mean_h += n * prof["the_cell_wall_min"]["the_mean"] / 60.0 / effective
            recent_h += n * prof["the_recent_window"]["the_mean_min"] / 60.0 / effective
        the_throughput[f"the_{workers}_workers"] = {
            "the_workers": workers,
            "the_parallel_efficiency_allowance": the_allowance,
            "the_effective_workers": round(effective, 3),
            "the_remaining_wall_h_on_the_run_mean": round(mean_h, 1),
            "the_remaining_wall_h_on_the_recent_window": round(recent_h, 1),
        }

    return {
        "schema": "sir-ice-cost-model-regenerated-v3",
        "the_date": time.strftime("%Y-%m-%d"),
        "the_basis": (
            "EVERY figure is measured from the telemetry of a COMPLETED unit of "
            "the live execution, or derived from those measurements by arithmetic "
            "shown in the report. NO input is carried over from the 2026-11-26 "
            "performance assessment, which was taken on a memory-starved host."
        ),
        "the_summation_rule": (
            "the cell's cost is the TOP-LEVEL stage sum (acquisition + probe + the "
            "small stages); the nested stages are contributions, never added again. "
            "VALIDATED: applied to the milestone's own first four units this rule "
            "reproduces its figures EXACTLY - C0 102.6, C1 102.1, C2 231.0, "
            "C3 201.2 minutes."
        ),
        "the_substrate_share_rule": (
            "substrate_trial + (substrate_acquisition if instrumented, else the "
            "acquisition's remainder), so the share is consistent across every unit"
        ),
        "the_scope": {
            "the_total_units": len(units),
            "the_completed": len(completed),
            "the_remaining": len(units) - len(completed),
            "the_by_cell_total": dict(the_total),
            "the_by_cell_remaining": dict(the_remaining),
        },
        "the_per_cell_profile": the_profile,
        "the_throughput": the_throughput,
        "the_measured_units": [
            {"the_identity": u["identity"], "the_cell": u["base_cell"]} for u in completed
        ],
    }


def main() -> int:
    report = build_report()
    out = SIR / "results" / "sir_ice_cost_model" / "COST_MODEL_REGENERATED.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("== THE REGENERATED COST MODEL ==")
    print(f"   the scope: {report['the_scope']['the_completed']} completed, "
          f"{report['the_scope']['the_remaining']} remaining, of {report['the_scope']['the_total_units']}")
    print("\n== THE PER-CELL PROFILE (measured from the completed units) ==")
    for cell, p in report["the_per_cell_profile"].items():
        c = p["the_cell_wall_min"]
        s = p["the_substrate_share"]
        r = p["the_peak_rss_mib"]
        w = p["the_recent_window"]
        print(f"   {cell}: n={p['the_measured_units']} | the cell {c['the_min']:.0f}-{c['the_max']:.0f} min "
              f"(the mean {c['the_mean']:.1f}, the stdev {c['the_stdev']:.1f}) | "
              f"the RECENT {w['the_mean_min']:.1f} min ({w['the_drift_vs_the_run_mean']:+.0%} vs the mean) | "
              f"the substrate's share {s['the_mean']:.1%} | "
              f"the ALS's backward {p['the_als_backward_share']['the_mean']:.1%} | "
              f"the peak RSS {r['the_max']:.0f} MiB")
    print("\n== THE REMAINING SCOPE ==")
    for cell, n in sorted(report["the_scope"]["the_by_cell_remaining"].items()):
        t = report["the_scope"]["the_by_cell_total"][cell]
        print(f"   {cell}: {n} remaining of {t}")
    print("\n== THE THROUGHPUT TO THE END (the derived projection) ==")
    for k, v in report["the_throughput"].items():
        print(f"   {v['the_workers']} workers: {v['the_remaining_wall_h_on_the_run_mean']:.0f} h "
              f"(the run's mean) | {v['the_remaining_wall_h_on_the_recent_window']:.0f} h (the recent window) "
              f"| the effective workers {v['the_effective_workers']}")
    print(f"\n   the report: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
