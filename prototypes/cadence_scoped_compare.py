"""The side-by-side scoped comparison of the two upstream confirmation receipts.

Preregistered in section 9.10 of the benchmark preregistration: the 2026-10-05
receipt is reproduced at the SCOPE that carries the question - the `defaults`
arm (the only arm that diverged) and the `live` arm (the arm the suite's
gates are computed over) - and compared with the already-complete 2026-10-06
reproduction.

Rows are compared by their (arm, exposure, seed) key, never by index.

Usage:
    python prototypes/cadence_scoped_compare.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from cadence_divergence_probe import collect_numbers, compare_slice, load_json  # noqa: E402

RESULTS = HERE / "results"
CADENCE = HERE.parent / "third_party/cadence"
SCOPE_ARMS = ("defaults", "live")


def arm_rows(body: Dict[str, Any], arms=SCOPE_ARMS) -> List[Dict[str, Any]]:
    return [r for r in (body.get("rows") or []) if r.get("arm") in arms]


def published(name: str) -> Dict[str, Any]:
    return load_json(CADENCE / "benchmarks/reversal/results" / name)["body"]


def summarise(label: str, receipt_path: Path, published_name: str) -> Dict[str, Any]:
    body = load_json(receipt_path)
    body = body.get("body", body)
    pub = published(published_name)
    rows = arm_rows(body)
    comparison = compare_slice(rows, arm_rows(pub))
    per_arm = {}
    for arm in SCOPE_ARMS:
        one = compare_slice([r for r in rows if r["arm"] == arm],
                            [r for r in arm_rows(pub) if r["arm"] == arm])
        per_arm[arm] = {"lives": one["n_lives_compared"],
                        "exact": one["exact_lives"],
                        "differing": one["n_differing_lives"],
                        "matches_exactly": one["matches_published_exactly"]}
    our_gates = body.get("gates") or {}
    pub_gates = pub.get("gates") or {}
    gate_detail = []
    for exposure in sorted(set(our_gates) & set(pub_gates),
                           key=lambda k: (len(str(k)), str(k))):
        a, b = our_gates[exposure], pub_gates[exposure]
        if not isinstance(a, dict) or not isinstance(b, dict):
            continue
        an, bn = collect_numbers(a), collect_numbers(b)
        diffs = [p for p in sorted(set(an) & set(bn)) if an[p] != bn[p]]
        only = sorted(set(an) ^ set(bn))
        gate_detail.append({"exposure": exposure, "identical": not diffs and not only,
                            "n_differing": len(diffs), "n_only_on_one_side": len(only)})
    return {"label": label, "published_receipt": published_name,
            "receipt": str(receipt_path),
            "cadence_version": body.get("cadence"),
            "protocol_sha256": body.get("protocol_sha256"),
            "per_arm": per_arm,
            "overall": {"lives": comparison["n_lives_compared"],
                        "exact": comparison["exact_lives"],
                        "differing": comparison["n_differing_lives"],
                        "matches_published_exactly": comparison["matches_published_exactly"]},
            "gates": {"per_exposure": gate_detail,
                      "our_decision_passed": our_gates.get("passed"),
                      "published_decision_passed": pub_gates.get("passed"),
                      "decision_matches": our_gates.get("passed") == pub_gates.get("passed"),
                      "all_exposures_identical": all(g["identical"] for g in gate_detail)},
            "fields_differing": comparison["fields_differing"]}


def main() -> None:
    out: Dict[str, Any] = {
        "question": ("does the trajectory divergence found against the 2026-10-06 "
                     "receipt also occur against a receipt produced by a DIFFERENT "
                     "source state?"),
        "scope": {"arms": list(SCOPE_ARMS), "seeds": "300-309 (10-05) / 500-509 (10-06)",
                  "exposures": [100, 300, 1000, 3000, 10000],
                  "note": "a scope reduction, declared in advance: the other eight arms "
                          "reproduced exactly against the 2026-10-06 receipt and carry "
                          "no information about this question"},
        "receipts": [],
    }
    for label, path, published_name in (
            ("2026-10-06 (full reproduction)", RESULTS / "cadence_bench_reversal_run1.json",
             "confirmation-2026-10-06.json.gz"),
            ("2026-10-05 (scoped reproduction 1)", RESULTS / "cadence_divergence_1005_s1_w11.json",
             "confirmation-2026-10-05.json.gz"),
            ("2026-10-05 (scoped reproduction 2)", RESULTS / "cadence_divergence_1005_s2_w11.json",
             "confirmation-2026-10-05.json.gz")):
        if path.exists():
            out["receipts"].append(summarise(label, path, published_name))
    if len(out["receipts"]) >= 2:
        a, b = out["receipts"][1], out["receipts"][2]
        out["local_reproducibility_10_05"] = {
            "runs": 2,
            "identical_per_arm": a["per_arm"] == b["per_arm"],
            "identical_overall": a["overall"] == b["overall"],
            "gates_identical": a["gates"]["per_exposure"] == b["gates"]["per_exposure"],
            "per_arm": a["per_arm"],
        }
    # the decision rules, applied
    verdicts = []
    for r in out["receipts"]:
        defaults = r["per_arm"].get("defaults", {})
        verdicts.append({
            "receipt": r["published_receipt"],
            "defaults_arm_reproduces_exactly": defaults.get("matches_exactly"),
            "live_arm_reproduces_exactly": r["per_arm"].get("live", {}).get("matches_exactly"),
            "gate_decision_matches": r["gates"]["decision_matches"],
            "gates_identical": r["gates"]["all_exposures_identical"],
        })
    out["verdicts"] = verdicts
    (RESULTS / "cadence_scoped_comparison.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({"receipts": [{"label": r["label"],
                                    "per_arm": r["per_arm"],
                                    "overall": r["overall"],
                                    "gates": {k: r["gates"][k] for k in
                                              ("decision_matches", "all_exposures_identical",
                                               "our_decision_passed", "published_decision_passed")}}
                                   for r in out["receipts"]],
                    "local_reproducibility_10_05": out.get("local_reproducibility_10_05"),
                    "verdicts": verdicts}, indent=1))
    print(f"\nwritten: {RESULTS / 'cadence_scoped_comparison.json'}")


if __name__ == "__main__":
    main()
