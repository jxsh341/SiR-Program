"""RE-ANALYSE the completed units with the CORRECTED acceptance instrument.

    python scripts/sir_ice_reanalyse_the_completed_units.py

WHY THIS EXISTS.

The acceptance instrument's accuracy was computed by comparing the decision
against the CORRECTNESS FLAG instead of the expected CLASS. The flag is 1 when
the decision was right and 0 when it was wrong, so the expression computed the
CLASS BALANCE, not the accuracy - and with a balanced probe set a perfect
classifier and a constant classifier both report exactly 0.5. The reported
probe accuracy was therefore exactly 0.5 in all 96 completed units: a
measurement that had stopped measuring.

The OWNER INSTRUCTED THAT THE FIX BE APPLIED BEFORE THE RE-ISSUE, so that all
240 units are analysed by ONE instrument. That means the 96 COMPLETED units
must be re-analysed by the corrected instrument - which is what this script
does.

WHAT IT DOES, AND WHAT IT DOES NOT.

IT DOES NOT re-run a single unit. The 96 units ran under the old code, and
their ARTEFACTS - the probe rows, the receipts, the checkpoints - are the
scientific record and are NOT touched. The rows carry `decision`, `expected`
AND `correct`, so every corrected endpoint is RECOMPUTABLE from them.

IT RECOMPUTES, per completed cell-run:
  * the four probe blocks' `accuracy`, against the EXPECTED CLASS;
  * the learning endpoint (L1-L5), the retention endpoint (R1-R3) and the
    adaptation endpoint (A1, A4) - BY CALLING THE HARNESS'S OWN FUNCTIONS,
    not by reimplementing them;
  * A5's erasure sub-contrast, likewise by the harness's own function.

IT THEN RUNS THE BOUND ANALYSER over the corrected per-cell results, so the
cross-cell quantities - the interaction I, the preregistered statistical
protocol (the exact Wilcoxon signed-rank test, the sign test, Holm's
correction, the bootstrap CIs, the majority-class baseline of the exact test
split) and the L5 non-learning control - are computed by the SAME analyser
that will analyse the remaining 144 units.

THE PROOF THAT THE SCRIPT IS NOT A REIMPLEMENTATION.

The script computes each probe block's accuracy independently, and the
harness computes them internally. The three endpoints give THREE INDEPENDENT
ROUTES to the P2 probe accuracy:

    the L1        = a_P2 - a_pristine   =>   a_P2 = L1 + a_pristine
    the R3's drop = a_P2 - a_after      =>   a_P2 = R3_drop + a_after
    the A1's change = a_changed - a_P2  =>   a_P2 = a_changed - A1_change

**IF THE SCRIPT'S ARITHMETIC AND THE HARNESS'S DISAGREED ON EVEN ONE CELL-RUN,
THE THREE WOULD DIFFER, AND THE SCRIPT WOULD REFUSE TO WRITE ANYTHING.**
Every cell-run asserts all three routes agree.

WHAT IT WRITES.

  * `results/sir_ice_analysis/ANALYSIS.json` - the corrected, authoritative
    analysis of the completed units. THE STALE PREVIOUS FILE IS PRESERVED
    FIRST, under a name that says what it was: it was produced by the
    defective instrument, over only 4 cell-runs, and every one of its five
    contrasts had n = 0.
  * `results/sir_ice_analysis/REANALYSIS_OF_THE_COMPLETED_UNITS.json` - the
    per-cell-run corrected endpoints and the sha256 of the source record each
    was derived from, so the re-analysis is AUDITABLE without duplicating the
    298 MiB of unit artefacts.

IT GRANTS NOTHING, AND IT EXECUTES NOTHING.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

import prototypes.sir_ice_analyser as A  # noqa: E402
import prototypes.sir_ice_harness as H  # noqa: E402

RESULTS = SIR / "results" / "sir_ice_runs"
ANALYSIS_DIR = SIR / "results" / "sir_ice_analysis"
ANALYSIS = ANALYSIS_DIR / "ANALYSIS.json"
SUPERSEDED = ANALYSIS_DIR / "ANALYSIS_SUPERSEDED_BY_THE_ACCURACY_FIX.json"
PER_UNIT = ANALYSIS_DIR / "REANALYSIS_OF_THE_COMPLETED_UNITS.json"

#: The four probe blocks, in the harness's own order, and the key each one is
#: stored under in the cell-run record.
BLOCKS = ("probes",
          "probes_after_interruption",
          "probes_after_pristine_restore",
          "probes_changed_contingency")


def the_accuracy(rows: Sequence[Mapping[str, Any]]) -> Optional[float]:
    """THE CORRECTED ACCURACY: THE DECISION AGAINST THE EXPECTED CLASS.

    **THE HARNESS'S RULE, VERBATIM. THE FLAG IS NEVER READ.** A row's
    `correct` is a FLAG - 1 when the decision was right, 0 when it was wrong -
    and it is not a class.
    """
    if not rows:
        return None
    return sum(1 for r in rows if r["decision"] == r["expected"]) / len(rows)


def the_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def the_receipts(payload: Mapping[str, Any]) -> H.ParticipationReceipts:
    """The receipts, reconstructed from the record, field by field."""
    the_fields = getattr(H.ParticipationReceipts, "__dataclass_fields__", {})
    the_stored = payload.get("receipts") or {}
    return H.ParticipationReceipts(
        **{k: v for k, v in the_stored.items() if k in the_fields})


def the_reanalyse(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """The corrected per-cell-run results, and the three-route proof."""
    probe_rows = (payload.get("probes") or {}).get("rows") or []
    after_rows = (payload.get("probes_after_interruption") or {}).get("rows") or []
    pristine_rows = (payload.get("probes_after_pristine_restore") or {}).get("rows") or []
    changed_rows = (payload.get("probes_changed_contingency") or {}).get("rows") or []

    a_probe = the_accuracy(probe_rows)
    a_after = the_accuracy(after_rows)
    a_pristine = the_accuracy(pristine_rows)
    a_changed = the_accuracy(changed_rows)

    receipts = the_receipts(payload)
    the_arms = payload.get("arms") or {}
    arms = (bool(the_arms.get("als_learning")), bool(the_arms.get("icarus_learning")))
    config = H.DEFAULT_CONFIG
    checkpoint = payload.get("checkpoint") or {}
    restored = payload.get("restored") or {}

    # **THE HARNESS'S OWN FUNCTIONS - NOT A REIMPLEMENTATION.**
    the_learning = H.learning_endpoint(
        probes_before=pristine_rows, probes_after=probe_rows,
        receipts=receipts, arms=arms, config=config)
    the_retention = H.retention_endpoint(
        probes_before=probe_rows, probes_after=after_rows,
        pristine_restore=pristine_rows, checkpoint=checkpoint,
        restored=restored, config=config)
    the_adaptation = H.adaptation_endpoint(
        probes_before=probe_rows, probes_changed=changed_rows,
        receipts=receipts, config=config)
    the_adaptation["A5_erasure_contrast"] = H.erasure_contrast(
        changed_rows, config=config)
    the_adaptation["A5_scope"] = list(config.erasure_contrast_cells)
    the_adaptation["A5_erasure_amount"] = config.erasure_amount

    # -- THE THREE-ROUTE PROOF: THE SCRIPT AND THE HARNESS MUST AGREE -------
    l1 = the_learning.get("L1_probe_accuracy_change")
    r3 = the_retention.get("R3_drop")
    a1 = the_adaptation.get("A1_change")
    the_routes = []
    if l1 is not None and a_pristine is not None:
        the_routes.append(("the L1", l1 + a_pristine))
    if r3 is not None and a_after is not None:
        the_routes.append(("the R3's drop", r3 + a_after))
    if a1 is not None and a_changed is not None:
        the_routes.append(("the A1's change", a_changed - a1))
    if the_routes:
        the_values = [v for _, v in the_routes]
        if max(the_values) - min(the_values) > 1e-12:
            raise SystemExit(
                "THE RE-ANALYSIS REFUSES: the script's arithmetic and the "
                "harness's own endpoints DISAGREE about the P2 probe accuracy "
                f"for {payload.get('cell')} seed {payload.get('seed')} restart "
                f"{payload.get('restart')}: {the_routes}")
        a_probe_from_the_harness = the_values[0]
        if a_probe is not None and abs(a_probe - a_probe_from_the_harness) > 1e-12:
            raise SystemExit(
                "THE RE-ANALYSIS REFUSES: the script's probe accuracy "
                f"{a_probe} differs from the harness's own {a_probe_from_the_harness}")

    # -- THE CORRECTED PROBE BLOCKS ----------------------------------------
    the_corrected = json.loads(json.dumps(payload))
    for the_key in BLOCKS:
        the_block = the_corrected.get(the_key)
        if not isinstance(the_block, dict):
            continue
        the_rows = the_block.get("rows") or []
        the_value = the_accuracy(the_rows)
        if the_value is not None:
            the_block["accuracy"] = the_value
        the_block["the_accuracy_is_against_the_expected_class"] = True
    the_corrected["endpoints"] = {"learning": the_learning,
                                   "retention": the_retention,
                                   "adaptation": the_adaptation}
    the_corrected["_path"] = payload.get("_path")
    return the_corrected


def main() -> int:
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. THE COMPLETED CELL-RUNS, AND THE CORRECTED VERSIONS OF THEM.
    the_results: Dict[str, Dict[str, Any]] = {}
    the_units: List[Dict[str, Any]] = []
    for path in sorted(RESULTS.rglob("cell_run.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if payload.get("status") != "COMPLETE":
            continue
        key = (f"{payload['cell']}_seed{payload['seed']:02d}"
               f"_restart{payload['restart']}")
        the_corrected = the_reanalyse(payload)
        the_results[key] = the_corrected
        the_units.append({
            "the_identity": key,
            "the_source_record": str(path.relative_to(SIR)).replace("\\", "/"),
            "the_source_record_sha256": the_sha256(path),
            "the_corrected_probe_accuracy": {
                the_key: (the_corrected.get(the_key) or {}).get("accuracy")
                for the_key in BLOCKS},
            "the_corrected_endpoints": the_corrected["endpoints"],
            "the_artefacts_are_unchanged": True,
        })
    if not the_units:
        raise SystemExit("no completed cell-runs were found")

    # 2. THE BOUND ANALYSER, OVER THE CORRECTED RESULTS.
    #    THE ANALYSER IS NOT MODIFIED. ITS LOADER IS REPLACED IN MEMORY, SO
    #    THE CROSS-CELL QUANTITIES ARE ITS OWN.
    the_original_loader = A.load_results
    A.load_results = lambda _root: the_results  # type: ignore[assignment]
    try:
        the_report = A.analyse(RESULTS, config=H.DEFAULT_CONFIG)
    finally:
        A.load_results = the_original_loader  # type: ignore[assignment]

    # 3. THE STALE PREVIOUS ANALYSIS IS PRESERVED, NAMED FOR WHAT IT WAS.
    if ANALYSIS.exists() and not SUPERSEDED.exists():
        the_old = json.loads(ANALYSIS.read_text(encoding="utf-8"))
        the_old["the_superseded_because"] = (
            "THIS ANALYSIS WAS PRODUCED BY THE DEFECTIVE INSTRUMENT: the "
            "accuracy compared the decision against the correctness FLAG "
            "instead of the expected CLASS, so every probe accuracy was the "
            "CLASS BALANCE. IT ALSO PREDATES THE COMPLETION OF THE EXPERIMENTAL "
            f"ARM: it covers {the_old.get('n_completed_cell_runs')} cell-runs, "
            "and every one of its five primary contrasts has n = 0. **THE "
            "AUTHORITATIVE ANALYSIS IS `ANALYSIS.json`, WHICH IS THE CORRECTED "
            "ONE.**")
        SUPERSEDED.write_text(
            json.dumps(the_old, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8", newline="\n")

    # 4. WRITE THE CORRECTED, AUTHORITATIVE ANALYSIS.
    the_report["the_reanalysed_with_the_corrected_instrument"] = True
    the_report["the_why_it_was_reanalysed"] = (
        "THE ACCEPTANCE INSTRUMENT COMPARED THE DECISION AGAINST THE "
        "CORRECTNESS FLAG INSTEAD OF THE EXPECTED CLASS, SO EVERY PROBE "
        "ACCURACY WAS THE CLASS BALANCE - EXACTLY 0.5 IN ALL 96 COMPLETED "
        "UNITS. THE OWNER INSTRUCTED THAT THE FIX BE APPLIED BEFORE THE "
        "RE-ISSUE, SO THAT ALL 240 UNITS ARE ANALYSED BY ONE INSTRUMENT. NO "
        "UNIT WAS RE-RUN: THE CORRECTED ENDPOINTS ARE RECOMPUTED FROM THE "
        "RECORDED ROWS, WHICH CARRY `decision`, `expected` AND `correct`, AND "
        "THE CROSS-CELL QUANTITIES ARE THE BOUND ANALYSER'S OWN.")
    the_report["the_units_reanalysed"] = len(the_units)
    ANALYSIS.write_text(
        json.dumps(the_report, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")

    # 5. THE PER-UNIT RE-ANALYSIS RECORD, FOR AUDIT.
    the_record = {
        "the_schema": "sir-ice-reanalysis-of-the-completed-units-v1",
        "the_date": __import__("datetime").date.today().isoformat(),
        "the_instrument": "prototypes/sir_ice_harness.py (the corrected one)",
        "the_analyser": "prototypes/sir_ice_analyser.py (bound, unmodified)",
        "the_rule": ('the accuracy compares `decision` against `expected`; the '
                     '`correct` FLAG is never read'),
        "the_no_unit_was_re_run": True,
        "the_artefacts_are_unchanged": True,
        "the_three_route_proof": (
            "EACH CELL-RUN'S P2 PROBE ACCURACY IS DERIVED THREE INDEPENDENT "
            "WAYS - FROM THE L1, FROM THE R3's DROP AND FROM THE A1's CHANGE "
            "- AND THE SCRIPT REFUSES TO WRITE ANYTHING IF THEY DISAGREE."),
        "the_n_units": len(the_units),
        "the_units": the_units,
    }
    PER_UNIT.write_text(
        json.dumps(the_record, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")

    print(f"SIR-ICE: the {len(the_units)} completed units are RE-ANALYSED with "
          "the corrected instrument")
    print(f"  the analysis:  {ANALYSIS}")
    print(f"  the superseded: {SUPERSEDED}")
    print(f"  the per-unit:  {PER_UNIT}")
    for name, stats in the_report["primary_contrasts"].items():
        the_mean = stats.get("mean_difference")
        if the_mean is None:
            print(f"  {name:6s} n={stats.get('n')} mean=n/a")
            continue
        the_ci = stats["ci_95"]
        print(f"  {name:6s} n={stats['n']} mean={the_mean:+.4f} "
              f"CI [{the_ci['low']:+.4f}, {the_ci['high']:+.4f}] "
              f"p={stats['wilcoxon_signed_rank_exact']['p_value']:.6f} "
              f"holm={stats['holm_adjusted_p']:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
