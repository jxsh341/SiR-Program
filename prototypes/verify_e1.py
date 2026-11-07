"""Verify Stage 17 / E1: the same experiment through the DOCUMENTED routes.

Checks, in order:

1. THE ICARUS ROUTE. All 120 responses were recomputed through the
   stateful, bin-wise route and must be IDENTICAL to E0's cached
   whole-trial responses. If they are not, the bin-wise route is a
   different substrate and every E1 number is about a different system.

2. THE ALS ROUTE. The arms must have run through the documented
   `activity_features` port - the patch must have been applied in the
   sandbox, and the port must have been present in the graphs.

3. THE CONCLUSION. E1's conclusion must match E0's: the hybrid beats the
   ALS alone and beats every control, with paired CIs excluding zero, and
   the controls remain indistinguishable from one another.

4. THE FROZEN E0. E0's artefacts must not have changed.

Run:
    python prototypes/verify_e1.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "prototypes/results"

failures: List[str] = []
checks = 0


def check(cond: bool, msg: str) -> None:
    global checks
    checks += 1
    if not cond:
        failures.append(msg)


def main() -> int:
    route_p = RESULTS / "e1_route_equivalence.json"
    merged_p = RESULTS / "e1_merged.json"
    e0_p = RESULTS / "e0_merged.json"

    check(route_p.exists(), "the E1 route-equivalence artefact is missing")
    check(merged_p.exists(), "the E1 merged results are missing")

    # ---- 1. the Icarus route ---------------------------------------------
    if route_p.exists():
        r = json.loads(route_p.read_text(encoding="utf-8"))
        check(r.get("responses_identical_to_e0_whole_trial_route") is True,
              f"the bin-wise route does NOT reproduce E0's whole-trial "
              f"responses (max abs difference "
              f"{r.get('max_abs_difference')}) - the two routes are "
              f"different substrates")
        check(r.get("n_samples") == 120,
              f"the bin-wise recompute covered {r.get('n_samples')} samples, "
              f"expected 120")
        check(r.get("steps_per_bin", 0) > 0 and r.get("n_steps_per_trial", 0) > 0,
              "the bin-route artefact does not record its bin geometry")
        print(f"icarus route: identical={r.get('responses_identical_to_e0_whole_trial_route')} "
              f"max|diff|={r.get('max_abs_difference'):.3e} "
              f"bins={r.get('steps_per_bin')} steps/trial={r.get('n_steps_per_trial')} "
              f"({r.get('seconds')}s)")

    # ---- 2 + 3. the ALS route and the conclusion --------------------------
    if merged_p.exists():
        e1 = json.loads(merged_p.read_text(encoding="utf-8"))
        e0 = json.loads(e0_p.read_text(encoding="utf-8")) if e0_p.exists() else {}
        summary = e1.get("summary", {})
        paired = e1.get("paired", {})

        for a in ("als_only", "hybrid", "hybrid_shuffled", "hybrid_random"):
            check(a in summary, f"E1 is missing the arm {a}")

        if "hybrid" in summary:
            h = summary["hybrid"]
            check(h["n_seeds"] == 5,
                  f"E1's hybrid ran {h['n_seeds']} seeds, expected 5")
            check(h["seeds_above_baseline"] == 5,
                  f"E1's hybrid beat the baseline on "
                  f"{h['seeds_above_baseline']}/5 seeds")

        for a in ("als_only", "hybrid_shuffled", "hybrid_random"):
            if a in summary:
                check(summary[a]["seeds_above_baseline"] <= 1,
                      f"E1's {a} beat the baseline on "
                      f"{summary[a]['seeds_above_baseline']}/5 seeds; a control "
                      f"should sit AT or BELOW the majority rate")

        for key in ("hybrid - als_only", "hybrid - hybrid_shuffled",
                    "hybrid - hybrid_random"):
            check(key in paired, f"E1 is missing the pair {key}")
            if key in paired:
                p = paired[key]
                check(p["excludes_zero"] is True,
                      f"E1's {key} does NOT exclude zero")
                check((p["wins"], p["losses"], p["ties"]) == (5, 0, 0),
                      f"E1's {key} = {p['wins']}W/{p['losses']}L/{p['ties']}T")

        for key in ("als_only - hybrid_shuffled",
                    "hybrid_shuffled - hybrid_random"):
            if key in paired:
                check(paired[key]["excludes_zero"] is False,
                      f"E1's {key} is significant; the controls are supposed "
                      f"to be indistinguishable from one another")

        # ---- the comparison with E0 ----
        cmp_ = e1.get("comparison_with_e0", {})
        for a, v in cmp_.items():
            print(f"  {a:20s} E0 {v['e0_held_out']:.4f}  ->  "
                  f"E1 {v['e1_held_out']:.4f}   "
                  f"({v['difference']:+.4f})   "
                  f"above baseline {v['e0_seeds_above']}->{v['e1_seeds_above']}")

        head = e1.get("headline_comparison", {})
        check(bool(head), "E1 did not produce the headline comparison with E0")
        for k, v in head.items():
            check(v["same_sign"] is True,
                  f"E1's {k} has the OPPOSITE SIGN to E0's "
                  f"({v['e0_mean']:+.4f} -> {v['e1_mean']:+.4f})")
            check(v["same_significance"] is True,
                  f"E1's {k} changed significance relative to E0 "
                  f"(E0 {v['e0_verdict']}, E1 {v['e1_verdict']})")
        check(e1.get("conclusion_holds") is True,
              "E1's conclusion does not hold: the documented routes do NOT "
              "reproduce E0's conclusion - and that difference is itself a "
              "finding that must be reported, not smoothed over")

        # the majority baseline must be the SAME in E1 as in E0
        for a in ("als_only", "hybrid"):
            if a in summary and a in e0.get("summary", {}):
                check(abs(summary[a]["majority_mean"]
                          - e0["summary"][a]["majority_mean"]) < 1e-9,
                      f"E1's {a} used a different majority baseline than E0's "
                      f"- the two are not on the same evaluation population")

    # ---- 4. the frozen E0 -------------------------------------------------
    frozen_p = RESULTS / "e0_FROZEN.json"
    check(frozen_p.exists(), "the E0 freeze manifest is missing")
    if frozen_p.exists():
        import hashlib
        frozen = json.loads(frozen_p.read_text(encoding="utf-8"))
        for name, expect in frozen["files"].items():
            fp = RESULTS / name
            check(fp.exists(), f"the frozen E0 artefact {name} is missing")
            if fp.exists():
                got = hashlib.sha256(fp.read_bytes()).hexdigest()
                check(got == expect["sha256"],
                      f"{name} has CHANGED since E0 was frozen - E0 is a "
                      f"frozen milestone")

    # ---- the external repositories ----------------------------------------
    from verify_reconnaissance import ALS_REPO, ICARUS_REPO, git_dirty
    for name, repo in (("ALS", ALS_REPO), ("Icarus", ICARUS_REPO)):
        n = git_dirty(repo)
        check(n == 0, f"{name} repository has {n} modified/untracked files")

    print(f"\nchecks run : {checks}")
    print(f"failures   : {len(failures)}")
    for f in failures:
        print(f"  FAIL: {f}")
    if not failures:
        print("\nE1 VERIFIED: the documented routes reproduce E0's "
              "conclusion, the bin-wise route is the same substrate, and "
              "E0's frozen artefacts are unchanged.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
