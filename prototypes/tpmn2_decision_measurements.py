"""THE TPMN2 DECISION MEASUREMENTS.

    python prototypes/tpmn2_decision_measurements.py --out <path> [--duration 180] [--trials 15]

Why these measurements exist
----------------------------
The owner has selected TPMN2 as the PREFERRED successor-design direction for the
second outcome population, subject to a properly specified amendment, and has
stated the governing caution: "simultaneous retrieval is encouraging evidence of
accessibility, not yet proof of the full causal learning mechanism".

Three facts make that caution load-bearing here:

1. The WP3 pilot measured TPMN2 over TEN frozen seeds
   (fly-cognition/results/phase2/wp3_pilot/batch2_probe.jsonl):
       cue_alone    1, 1, 1, 1, 1, 3, 3, 4, 25, 32 Hz   (median ~2.5)
       cue_cosugar  85, 87, 87, 88, 89, 89, 90, 90, 90, 92 Hz (median ~89)
   So TPMN2 is SILENT alone and strongly drives MN9_L ONLY WHEN THE SUGAR DRIVE
   IS ALSO PRESENT. It is a sugar-gated population.

2. The cue proposed for the second leg, body 514197, has an INNATE baseline of
   38.9 Hz at MN9_L - 94% of the 41.5 Hz retrieval threshold. A cue whose
   baseline nearly reaches the threshold is a weak discriminative baseline for a
   retrieval claim.

3. Therefore "cue B + TPMN2 -> 55.6 Hz, retrieved True" does not, by itself,
   establish that the TPMN2 OUTCOME reaches the readout. The 55.6 Hz could be
   cue B's own innate drive plus a small association contribution.

The DISCRIMINATING controls below separate "the outcome reaches the readout"
from "the cue's own drive reaches the readout". They are the controls the
preregistration already has - A5 erasure and cue specificity - applied to the
successor candidate, so the amendment's measurement criteria are specified
BEFORE any confirmatory execution.

M1  TPMN2 driven ALONE          -> must be BELOW the 41.5 Hz threshold
M2  cue A (L_A)  + TPMN2        -> retrieved?
M3  cue B (514197) + TPMN2      -> retrieved?
M4  cue B (L_B)   + TPMN2       -> retrieved?  (L_B's baseline is 0.0 Hz)
M5  THE CO-HELD CONTINGENCY     -> A+sugar AND B+TPMN2 acquired together, then
                                   BOTH cues probed. Both must retrieve. This
                                   is the preregistered contingency itself.
M6  THE ERASURE CONTROL (A5)    -> erase the cue-B -> TPMN2 association, then
                                   re-probe cue B. It MUST return to baseline.
                                   If it does NOT, the 55.6 Hz was cue B's own
                                   drive and the leg is a confound.
M7  CUE SPECIFICITY             -> after the cue-B -> TPMN2 acquisition, probe
                                   an UNRELATED cue (L_C). It must NOT retrieve.
                                   If it does, the rise is outcome-general
                                   rather than cue-specific.

Every measurement is isolated: it builds its OWN substrate, and a failure in
one is recorded as a result rather than killing the set.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import traceback
from typing import Any, Dict, List, Tuple

SIR = pathlib.Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from src.integration.icarus_real import load_real_icarus  # noqa: E402
from src.m1.location_mapping import LOCATION_CUES  # noqa: E402
from src.m1.real_icarus import characterized_drive_bodies  # noqa: E402

#: the preregistered retrieval threshold at MN9_L.
RETRIEVAL_THRESHOLD_HZ = 41.5


def _tpmn2_bodies() -> Tuple[int, ...]:
    """TPMN2's 11 bodies, from the frozen run-007 snapshot's own metadata."""
    import json as _json
    base = pathlib.Path(r"C:\Users\user\fly-cognition\data\processed"
                        r"\neuprint_snapshots\run-007")
    bodies: List[int] = []
    for path in sorted(base.glob("neurons_batch_*.json")):
        for rec in _json.loads(path.read_text(encoding="utf-8")):
            # the frozen E1 rule is CHOLINERGIC type-groups; run-007's TPMN2
            # has 12 bodies, of which 463048's predictedNt is "unclear", so
            # the population is the 11 cholinergic ones.
            if (rec.get("type") == "TPMN2"
                    and rec.get("predictedNt") == "acetylcholine"):
                bodies.append(int(rec["bodyId"]))
    return tuple(sorted(set(bodies)))


def _emit(out: pathlib.Path, record: Dict[str, Any]) -> None:
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def _probe(integrator, cue: Tuple[int, ...], duration: float, seed: int) -> Dict[str, Any]:
    result = integrator.substrate.present_cue(cue, seed=seed, duration_ms=duration)
    return {"hz": result["readout_hz"], "retrieved": bool(result["retrieved"])}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=180.0)
    parser.add_argument("--trials", type=int, default=15)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = float(args.duration)
    n = int(args.trials)

    tpmn2 = _tpmn2_bodies()
    sugar = characterized_drive_bodies()
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])
    L_C = tuple(LOCATION_CUES["L_C"][1])
    CUE_514197 = (514197,)

    _emit(out, {"measurement": "SETUP", "duration_ms": dur, "acquisition_trials": n,
                "tpmn2_bodies": list(tpmn2), "tpmn2_n": len(tpmn2),
                "sugar_n": len(sugar), "retrieval_threshold_hz": RETRIEVAL_THRESHOLD_HZ})

    def fresh():
        integ = load_real_icarus(run=args.run, seed=args.seed, trial_duration_ms=dur)
        integ.arm_learning()
        return integ

    def measure(name: str, fn) -> None:
        record: Dict[str, Any] = {"measurement": name, "duration_ms": dur,
                                   "acquisition_trials": n}
        try:
            record.update(fn())
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["traceback"] = traceback.format_exc()[-400:]
        _emit(out, record)
        print(json.dumps(record, sort_keys=True), flush=True)

    # ---- M1: the outcome alone -------------------------------------------
    def m1():
        integ = fresh()
        p = _probe(integ, tpmn2, dur, seed=11)
        p["below_threshold"] = p["hz"] < RETRIEVAL_THRESHOLD_HZ
        return p
    measure("M1 TPMN2 driven alone", m1)

    # ---- M2/M3/M4: each cue with the outcome, in isolation ----------------
    def leg(cue, cue_name):
        def inner():
            integ = fresh()
            integ.acquire(cue, tpmn2, n_trials=n, seed_base=3_300_000, duration_ms=dur)
            p = _probe(integ, cue, dur, seed=42)
            p["edges"] = integ.edge_count()
            p["association_ids"] = integ.association_ids()
            return p
        measure(f"leg {cue_name} + TPMN2 (isolated)", inner)
    leg(L_A, "L_A")
    leg(CUE_514197, "514197")
    leg(L_B, "L_B")

    # ---- M5: THE CO-HELD CONTINGENCY -------------------------------------
    def m5():
        integ = fresh()
        integ.acquire(L_A, sugar, n_trials=n, seed_base=3_300_000, duration_ms=dur)
        integ.acquire(CUE_514197, tpmn2, n_trials=n, seed_base=3_400_000, duration_ms=dur)
        a = _probe(integ, L_A, dur, seed=43)
        b = _probe(integ, CUE_514197, dur, seed=43)
        return {"cue_A": a, "cue_B": b,
                "both_retrieved": bool(a["retrieved"] and b["retrieved"])}
    measure("M5 THE CO-HELD CONTINGENCY (A+sugar and B+TPMN2)", m5)

    # ---- M6: THE ERASURE CONTROL (A5) on the TPMN2 leg -------------------
    def m6():
        integ = fresh()
        integ.acquire(CUE_514197, tpmn2, n_trials=n, seed_base=3_300_000, duration_ms=dur)
        before = _probe(integ, CUE_514197, dur, seed=44)
        ids = integ.association_ids()
        erased = {}
        for assoc_id in ids:
            erased[assoc_id] = integ.erase(assoc_id, 1.0, seed=45)
        after = _probe(integ, CUE_514197, dur, seed=44)
        return {"before": before, "after": after,
                "erasure": {k: {kk: vv for kk, vv in v.items()
                                if kk in ("cycles", "f_meas", "erased_edges")}
                            for k, v in erased.items()},
                "association_ids": ids,
                "returned_to_baseline": after["hz"] < before["hz"]}
    measure("M6 THE ERASURE CONTROL on the TPMN2 leg", m6)

    # ---- M7: CUE SPECIFICITY ---------------------------------------------
    def m7():
        integ = fresh()
        integ.acquire(CUE_514197, tpmn2, n_trials=n, seed_base=3_300_000, duration_ms=dur)
        b = _probe(integ, CUE_514197, dur, seed=46)
        c = _probe(integ, L_C, dur, seed=46)
        return {"cue_B": b, "unrelated_cue_L_C": c,
                "cue_specific": bool(b["retrieved"] and not c["retrieved"])}
    measure("M7 CUE SPECIFICITY (an unrelated cue must not retrieve)", m7)

    _emit(out, {"measurement": "DONE", "duration_ms": dur, "acquisition_trials": n})
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
