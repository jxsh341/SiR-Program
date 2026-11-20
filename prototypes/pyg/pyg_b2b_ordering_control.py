"""PyG G2b — ordering-agreement CONTROL (diagnostic; does NOT amend the G2 verdict).

Why this exists
---------------
The provisional G2 execution recorded `numerical_suitability: FAIL`, triggered by
node-state ORDERING agreement < 1.0 at the scale7800 point (0.999824 mean / 0.999840
sum), while the max-abs-difference rule passed at every point. The G2 rule as
preregistered asks whether PyG preserves node-state ordering against the float64 NumPy
reference. That FAIL is **recorded and is not amended by this script**.

What the G2 record does not say is whether the disagreement is a PyG defect or an
artefact of comparing a float32 argsort against a float64 reference. This control
measures the same quantity for the ALS engine (the incumbent), for PyG against the ALS
engine directly, and the numeric gap between the node states whose order differs. The
decision-relevant contrast is:

    ordering agreement PyG-vs-ALS  (engine vs engine, same precision)

If that is 1.0 at every point, then PyG and the ALS layer produce the SAME node-state
ordering, and the recorded FAIL reflects float32-vs-float64 tie ordering at near-equal
node states — a property of the comparison, not of the candidate library.

Scope: read-only. It imports the ALS repo read-only, changes nothing in ALS, Icarus or
the hybrid prototype, writes only its own result file, and emits NO G2 verdict. It is
a diagnostic companion to the preregistered G2 rule (the BrainPy study used the same
structure: a failed rule retained as recorded, plus an explicit crossover measurement).

Run: .venvs/pyg-recon/Scripts/python.exe prototypes/pyg/pyg_b2b_ordering_control.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg"))

from pyg_b2 import SCALE_POINTS, engine_als_torch, engine_pyg, make_graph, numpy_reference  # noqa: E402

OUT = ROOT / "prototypes" / "results"


def order_agreement(a: np.ndarray, b: np.ndarray) -> float:
    """Fraction of node-state positions whose argsort rank agrees."""
    if a.size == 0:
        return 1.0
    return float((np.argsort(a, axis=0) == np.argsort(b, axis=0)).mean())


def max_rank_gap(a: np.ndarray, b: np.ndarray) -> int:
    """Largest rank displacement between the two orderings (0 = identical)."""
    if a.size == 0:
        return 0
    ra = np.argsort(a, axis=0)
    rb = np.argsort(b, axis=0)
    inv_a = np.argsort(ra, axis=0)
    inv_b = np.argsort(rb, axis=0)
    return int(np.abs(inv_a - inv_b).max())


def tied_value_gap(a: np.ndarray, b: np.ndarray) -> float:
    """Largest ABSOLUTE value difference at the positions whose ORDER differs.

    A value gap at or below float32 eps (~1.2e-07 relative) at every disagreeing
    position means the two orderings disagree only about numerically tied states.
    """
    if a.size == 0:
        return 0.0
    fa = np.sort(a, axis=0)
    fb = np.sort(b, axis=0)
    return float(np.max(np.abs(fa - fb)))


def main() -> int:
    rows = []
    for label, n_nodes, n_edges in SCALE_POINTS:
        for reduce in ("mean", "sum"):
            x32, src, dst = make_graph(n_nodes, n_edges, seed=11)
            ref = numpy_reference(x32, src, dst, n_nodes, reduce)
            row = {"point": label, "n_nodes": n_nodes, "n_edges": n_edges,
                   "aggregation": reduce}
            for dtype, np_dtype in (("float32", np.float32), ("float64", np.float64)):
                x = x32.astype(np_dtype)
                als = engine_als_torch(x, src, dst, n_nodes, reduce)["out"]
                pyg = engine_pyg(x, src, dst, n_nodes, reduce)["out"]
                row[f"ordering_agreement_als_vs_ref_{dtype}"] = order_agreement(als, ref)
                row[f"ordering_agreement_pyg_vs_ref_{dtype}"] = order_agreement(pyg, ref)
                row[f"ordering_agreement_pyg_vs_als_{dtype}"] = order_agreement(pyg, als)
                row[f"max_rank_gap_pyg_vs_als_{dtype}"] = max_rank_gap(pyg, als)
                row[f"max_rank_gap_pyg_vs_ref_{dtype}"] = max_rank_gap(pyg, ref)
                row[f"max_value_gap_pyg_vs_als_{dtype}"] = tied_value_gap(pyg, als)
                row[f"max_abs_diff_pyg_vs_als_{dtype}"] = float(np.max(np.abs(pyg - als)))
            rows.append(row)
            print(f"{label:11s} {reduce:4s} "
                  f"pyg_vs_als f32={row['ordering_agreement_pyg_vs_als_float32']:.6f} "
                  f"f64={row['ordering_agreement_pyg_vs_als_float64']:.6f} | "
                  f"als_vs_ref f32={row['ordering_agreement_als_vs_ref_float32']:.6f} "
                  f"f64={row['ordering_agreement_als_vs_ref_float64']:.6f} | "
                  f"pyg_vs_ref f32={row['ordering_agreement_pyg_vs_ref_float32']:.6f} | "
                  f"rank_gap(pyg,als) f32={row['max_rank_gap_pyg_vs_als_float32']} "
                  f"value_gap f32={row['max_value_gap_pyg_vs_als_float32']:.3e}",
                  flush=True)

    engine_identical = all(r["ordering_agreement_pyg_vs_als_float32"] == 1.0
                           and r["ordering_agreement_pyg_vs_als_float64"] == 1.0
                           for r in rows)
    incumbent_same_fail = all(
        (r["ordering_agreement_als_vs_ref_float32"] == 1.0)
        == (r["ordering_agreement_pyg_vs_ref_float32"] == 1.0) for r in rows)

    rec = {
        "gate": "G2b",
        "kind": "diagnostic control (does NOT amend the preregistered G2 verdict)",
        "preregistered_rule_retained": "docs/PYG_RECONNAISSANCE.md §4 — numerical suitability "
                                       "remains FAIL as recorded; this script emits no verdict",
        "rows": rows,
        "pyg_and_als_produce_identical_node_ordering_everywhere": engine_identical,
        "incumbent_shows_the_same_ordering_disagreement_as_pyg": incumbent_same_fail,
        "interpretation_rule": (
            "if pyg_and_als_produce_identical_node_ordering_everywhere is true AND "
            "incumbent_shows_the_same_ordering_disagreement_as_pyg is true, then the recorded "
            "G2 numerical FAIL is attributable to float32-vs-float64 tie ordering at near-equal "
            "node states and is NOT specific to the candidate library; it remains recorded as "
            "FAIL and is not amended."),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "pyg_G2b_ordering_control.json"
    path.write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps({k: rec[k] for k in
                      ("pyg_and_als_produce_identical_node_ordering_everywhere",
                       "incumbent_shows_the_same_ordering_disagreement_as_pyg")}, indent=1))
    print(f"written: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
