"""The V6 gate suite: what must hold BEFORE V6 is authorized to run.

This is the successor to the v5.1 gate suite, and it answers a different
question. The v5.1 suite asked whether the COMPONENTS worked; it passed,
and the experiment still failed, because nothing in it asked whether the
package would execute the SCIENTIFIC DESIGN. This suite asks that.

It gates the PROTOCOL and its EXECUTION READINESS:

  V6-G1  the preregistration is complete -- every required element is
         present, so there is nothing left to decide after the run;
  V6-G2  the plan is valid and SINGLE-SOURCED -- the gate and the
         executor read the same plan, and the plan has an acquisition
         budget and an interrupt point (F11 and the plan divergence);
  V6-G3  the read-back resolves from the recorded G3 selection, and its
         identity is pinned -- the identity the frozen record lacked
         (F9);
  V6-G4  the twelve integrity checks are implemented and covered;
  V6-G5  the seed band is disjoint from every other protocol's;
  V6-G6  no instrument is reachable without its opt-in;
  V6-G7  the decision rule and the claim vocabulary are pinned, so the
         permitted conclusions are fixed before the run;
  V6-G8  the replicates are DISTINCT cells and every donor differs from
         its encoded cell -- the determinism finding, made structural.

WHAT THIS SUITE DOES NOT DO. It consumes no seed, runs no experiment,
freezes nothing and authorizes nothing. It reads the preregistration and
the frozen gate record, and it reports.

THE ENFORCEMENT MECHANISM IS THE V6 CONTRACT. Every result here is the
contract's uniform `GateResult`, and the suite's own results are checked
with the contract's uniform-result check -- the same rule that refuses
the frozen v5.1 G7's swapped fields.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .g2g3_gate import resolve_readback, selection_identity
from .v6_contract import (CHECK_FUNCTIONS, REQUIRED_CHECKS, GateResult,
                          V6Plan, check_gate_result_uniform, plan_hash)

def _project_root() -> Path:
    """The project root, found by LOOKING for the package's artefacts.

    Not by counting parents from `__file__`: the mutation check loads a
    scratch COPY of this module from outside the package, and a
    parent-count would resolve the artefacts to the scratch directory.
    The control run caught exactly that -- the suite's own tests, which
    import the module in place, could not see it.
    """
    marker = Path("results") / "m1_stage3_v51" / "gates.json"
    for start in (Path(__file__).resolve().parent, Path.cwd()):
        for parent in [start, *start.parents]:
            if (parent / marker).exists():
                return parent
    return Path(__file__).resolve().parents[2]


ROOT = _project_root()
GATES_PATH = ROOT / "results" / "m1_stage3_v51" / "gates.json"
PREREG_PATH = ROOT / "results" / "m1_stage3_v6" / "preregistration.json"

#: The elements the preregistration must carry before anything can be
#: authorized. A missing element is a missing DECISION, and a decision
#: made after the run is not a preregistration.
REQUIRED_ELEMENTS = (
    "question",
    "hypotheses",
    "arms",
    "design",
    "seed_band",
    "plan",
    "endpoints",
    "thresholds",
    "decision_rule",
    "conclusions",
    "constraints",
    "checks",
    "frozen_readback",
    "known_limitations",
)


def _result(gid: str, ok: bool, detail: str,
            evidence: Optional[Dict[str, Any]] = None,
            state_sha256: Optional[str] = None) -> GateResult:
    return GateResult(gid, bool(ok), str(detail),
                      dict(evidence or {"checks": []}), state_sha256)


def _checks(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    return {"checks": [dict(r) for r in records]}


# ---------------------------------------------------------------------------
# the gates
# ---------------------------------------------------------------------------


def gate_v6_g1_preregistration_complete(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G1 -- every required element is present."""
    missing = [k for k in REQUIRED_ELEMENTS if k not in prereg]
    if missing:
        return _result("V6-G1", False,
                       "the preregistration is missing: " + ", ".join(missing),
                       _checks([{"check": "elements_present", "ok": False,
                                 "detail": missing}]))
    if prereg.get("execution_authorized") is True:
        return _result("V6-G1", False,
                       "the preregistration claims an authorization: the "
                       "authorization is a separate, later decision",
                       _checks([{"check": "not_authorized", "ok": False,
                                 "detail": "execution_authorized is true"}]))
    return _result("V6-G1", True,
                   f"all {len(REQUIRED_ELEMENTS)} required elements are "
                   "present, and the protocol claims no authorization",
                   _checks([{"check": "elements_present", "ok": True,
                             "detail": list(REQUIRED_ELEMENTS)},
                            {"check": "not_authorized", "ok": True,
                             "detail": "execution_authorized is false"}]))


def gate_v6_g2_plan_single_sourced(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G2 -- the plan is valid and there is exactly one of it."""
    plan = prereg.get("plan") or {}
    try:
        v6plan = V6Plan.from_dict(plan)
        v6plan.validate()
    except Exception as exc:
        return _result("V6-G2", False,
                       f"the preregistered plan is not valid: {exc}",
                       _checks([{"check": "plan_valid", "ok": False,
                                 "detail": str(exc)}]))
    # The plan's identity is the hash of the NORMALISED V6Plan projection
    # -- the same value the executor stamps on every unit and the same
    # value the analysis expects. Hashing the raw preregistration dict
    # here gave a SECOND answer for the same plan: the raw dict carries
    # keys V6Plan does not model (arm_order, window_hops_note), so the
    # gate and the executor computed different hashes for one plan, and
    # the gate's "single-sourced" claim was about a hash nothing else
    # used. ONE plan, ONE hash.
    sha = v6plan.plan_sha256
    if plan.get("plan_sha256") and plan["plan_sha256"] != sha:
        return _result("V6-G2", False,
                       "the preregistration records a plan hash that does not "
                       "match its own plan",
                       _checks([{"check": "plan_hash_matches", "ok": False,
                                 "detail": sha}]))
    return _result("V6-G2", True,
                   f"the plan is valid and single-sourced (sha {sha[:16]})",
                   _checks([{"check": "plan_valid", "ok": True,
                             "detail": v6plan.to_dict()},
                            {"check": "plan_hash_matches", "ok": True,
                             "detail": sha}]),
                   state_sha256=sha)


def gate_v6_g3_readback_resolves(prereg: Mapping[str, Any],
                                 gates_record: Mapping[str, Any]) -> GateResult:
    """V6-G3 -- the read-back resolves from the recorded selection, and its
    identity is pinned.

    The frozen v5.1 record carries no decoder identity (`sha256` is null),
    so a substituted decoder could not be detected. The identity is
    computed here and pinned.
    """
    g3 = next((r for r in gates_record.get("results", [])
               if r.get("id") == "G3"), None)
    selection = ((g3 or {}).get("evidence") or {}).get("selected") or {}
    try:
        readback = resolve_readback(selection)
    except Exception as exc:
        return _result("V6-G3", False,
                       f"the read-back does not resolve from the recorded "
                       f"G3 selection: {exc}",
                       _checks([{"check": "readback_resolves", "ok": False,
                                 "detail": str(exc)}]))
    declared = (prereg.get("frozen_readback") or {})
    for key in ("candidate", "config", "delay", "threshold"):
        if key in declared and declared[key] != readback.get(key):
            return _result("V6-G3", False,
                           f"the preregistration's read-back {key} "
                           f"({declared[key]!r}) does not match the recorded "
                           f"selection ({readback.get(key)!r})",
                           _checks([{"check": "readback_matches_prereg",
                                     "ok": False, "detail": key}]))
    identity = readback["decoder_sha256"]
    return _result("V6-G3", True,
                   f"the read-back resolves from the recorded selection and "
                   f"carries the identity the frozen record lacked "
                   f"({identity[:16]})",
                   _checks([{"check": "readback_resolves", "ok": True,
                             "detail": identity},
                            {"check": "readback_matches_prereg", "ok": True,
                             "detail": "candidate, config, delay and threshold"}]),
                   state_sha256=identity)


def gate_v6_g4_checks_implemented(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G4 -- the twelve checks are implemented and the preregistration
    names exactly them."""
    declared = list(prereg.get("checks") or [])
    missing = [c for c in REQUIRED_CHECKS if c not in declared]
    extra = [c for c in declared if c not in REQUIRED_CHECKS]
    implemented = {cid for cid, _ in CHECK_FUNCTIONS}
    not_implemented = [c for c in REQUIRED_CHECKS if c not in implemented]
    if missing or extra or not_implemented:
        detail = []
        if missing:
            detail.append("not declared: " + ", ".join(missing))
        if extra:
            detail.append("declared but unknown: " + ", ".join(extra))
        if not_implemented:
            detail.append("not implemented: " + ", ".join(not_implemented))
        return _result("V6-G4", False, "; ".join(detail),
                       _checks([{"check": "checks_agree", "ok": False,
                                 "detail": detail}]))
    return _result("V6-G4", True,
                   f"all {len(REQUIRED_CHECKS)} checks are declared and "
                   "implemented",
                   _checks([{"check": "checks_agree", "ok": True,
                             "detail": list(REQUIRED_CHECKS)}]))


def gate_v6_g5_seed_band_disjoint(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G5 -- the seed band collides with no other protocol's."""
    band = prereg.get("seed_band") or {}
    excl = band.get("exclusions") or {}
    start = band.get("start")
    step = band.get("step")
    n = band.get("n_replicates")
    if not isinstance(start, int) or not isinstance(step, int) \
            or not isinstance(n, int):
        return _result("V6-G5", False,
                       "the seed band is not fully specified (start, step and "
                       "n_replicates are required)",
                       _checks([{"check": "band_specified", "ok": False,
                                 "detail": band}]))
    used = list(range(int(start), int(start) + int(step) * int(n), int(step)))
    collisions = []
    unknown = []
    for name, rule in excl.items():
        # An exclusion states WHAT KIND of space it is. A band START is not
        # a band END: the M1 harness's grid bands occupy 7,200,000 upward,
        # so excluding "up to 7,200,000" would exclude nothing of theirs.
        # The draft of this preregistration made exactly that mistake --
        # it used 9,000,000, which is the `definition` grid's band start.
        if not isinstance(rule, Mapping):
            unknown.append(name)
            continue
        kind = rule.get("kind")
        if kind == "at_or_below":
            if any(u <= int(rule["value"]) for u in used):
                collisions.append(name)
        elif kind == "range":
            lo, hi = int(rule["start"]), int(rule["end"])
            if any(lo <= u <= hi for u in used):
                collisions.append(name)
        else:
            unknown.append(name)
    if unknown:
        return _result("V6-G5", False,
                       "the exclusions state no recognised kind: "
                       + ", ".join(unknown),
                       _checks([{"check": "band_disjoint", "ok": False,
                                 "detail": unknown}]))
    if collisions:
        return _result("V6-G5", False,
                       "the seed band collides with: " + ", ".join(collisions),
                       _checks([{"check": "band_disjoint", "ok": False,
                                 "detail": collisions}]))
    return _result("V6-G5", True,
                   f"the band {used[0]}-{used[-1]} is disjoint from "
                   f"{len(excl)} other protocols' spaces",
                   _checks([{"check": "band_disjoint", "ok": True,
                             "detail": used}]))


def gate_v6_g6_no_instrument(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G6 -- no instrument is reachable without its opt-in."""
    from .v6_contract import check_instrument_isolation
    declared = prereg.get("instruments")
    if declared:
        return _result("V6-G6", False,
                       "the preregistration declares an instrument: the "
                       "production path must not have one",
                       _checks([{"check": "no_instruments", "ok": False,
                                 "detail": declared}]))
    result = check_instrument_isolation({"instruments": {
        "oracle": False, "peek": False, "best_possible_memory": False}})
    if not result.passed:
        return _result("V6-G6", False, result.detail,
                       _checks([{"check": "no_instruments", "ok": False,
                                 "detail": result.detail}]))
    return _result("V6-G6", True,
                   "no instrument is declared and none is reachable",
                   _checks([{"check": "no_instruments", "ok": True,
                             "detail": "oracle, peek, best_possible_memory"}]))


def gate_v6_g7_claim_vocabulary(prereg: Mapping[str, Any]) -> GateResult:
    """V6-G7 -- the decision rule and the permitted conclusions are pinned."""
    rule = prereg.get("decision_rule") or {}
    conclusions = prereg.get("conclusions") or {}
    problems = []
    for key in ("test", "chance_rate", "alpha", "demonstrated",
                "not_demonstrated", "inconclusive"):
        if key not in rule:
            problems.append(f"the decision rule has no {key}")
    for branch in ("positive", "negative", "inconclusive"):
        block = conclusions.get(branch)
        if not isinstance(block, Mapping):
            problems.append(f"the conclusions have no {branch} branch")
            continue
        if not block.get("may_say"):
            problems.append(f"the {branch} branch states no permitted claim")
    if problems:
        return _result("V6-G7", False, "; ".join(problems),
                       _checks([{"check": "rule_and_vocabulary", "ok": False,
                                 "detail": problems}]))
    return _result("V6-G7", True,
                   "the decision rule and all three conclusion branches are "
                   "pinned",
                   _checks([{"check": "rule_and_vocabulary", "ok": True,
                             "detail": sorted(conclusions)}]))


def gate_v6_g8_replicates_distinct(prereg: Mapping[str, Any],
                                   codebook: Sequence[Sequence[int]]) -> GateResult:
    """V6-G8 -- the replicates are DISTINCT cells and every donor differs.

    The ALS's read-back is deterministic given (cell, delay, budget), so
    eight replicates of one cell would be one observation counted eight
    times. This gate makes the distinctness structural.
    """
    design = prereg.get("design") or {}
    reps = list(design.get("replicates") or [])
    if not reps:
        return _result("V6-G8", False, "no replicates are declared",
                       _checks([{"check": "replicates_distinct", "ok": False,
                                 "detail": "no replicates"}]))
    encoded = [tuple(r.get("encoded_cell") or ()) for r in reps]
    donors = [tuple(r.get("donor_cell") or ()) for r in reps]
    problems = []
    if len(set(encoded)) != len(encoded):
        problems.append("the encoded cells are not distinct")
    for r, e, d in zip(reps, encoded, donors):
        if e == d:
            problems.append(f"replicate {r.get('replicate')}: the donor "
                            f"equals the encoded cell")
    cb = {tuple(c) for c in codebook}
    for r, e, d in zip(reps, encoded, donors):
        if e not in cb:
            problems.append(f"replicate {r.get('replicate')}: the encoded "
                            f"cell {list(e)} is not in the frozen codebook")
        if d and d not in cb:
            problems.append(f"replicate {r.get('replicate')}: the donor cell "
                            f"{list(d)} is not in the frozen codebook")
    if problems:
        return _result("V6-G8", False, "; ".join(problems),
                       _checks([{"check": "replicates_distinct", "ok": False,
                                 "detail": problems}]))
    return _result("V6-G8", True,
                   f"{len(reps)} distinct encoded cells, each with a donor "
                   "that differs from it",
                   _checks([{"check": "replicates_distinct", "ok": True,
                             "detail": [list(e) for e in encoded]}]))


# ---------------------------------------------------------------------------
# the suite
# ---------------------------------------------------------------------------


def run_v6_gates(prereg_path: Path = PREREG_PATH,
                 gates_path: Path = GATES_PATH) -> Dict[str, Any]:
    """Run the V6 gate suite. Reads the preregistration and the frozen gate
    record; executes nothing."""
    prereg = json.loads(Path(prereg_path).read_text(encoding="utf-8"))
    gates_record = json.loads(Path(gates_path).read_text(encoding="utf-8"))
    g3 = next((r for r in gates_record.get("results", [])
               if r.get("id") == "G3"), None)
    selection = ((g3 or {}).get("evidence") or {}).get("selected") or {}
    codebook = selection.get("cue_cells") or \
        (selection.get("decoder") or {}).get("cells") or []

    results: List[GateResult] = [
        gate_v6_g1_preregistration_complete(prereg),
        gate_v6_g2_plan_single_sourced(prereg),
        gate_v6_g3_readback_resolves(prereg, gates_record),
        gate_v6_g4_checks_implemented(prereg),
        gate_v6_g5_seed_band_disjoint(prereg),
        gate_v6_g6_no_instrument(prereg),
        gate_v6_g7_claim_vocabulary(prereg),
        gate_v6_g8_replicates_distinct(prereg, codebook),
    ]
    # EVERY gate verdict names the state it audited. A gate that audits the
    # protocol names the protocol's hash; a gate that audits a specific
    # state -- the plan, the decoder -- names that one. A verdict that
    # names neither cannot be audited, and the V6 contract says so.
    prereg_sha = _file_sha256(prereg_path)
    results = [
        r if r.state_sha256 else
        GateResult(r.name, r.passed, r.detail, r.evidence, prereg_sha)
        for r in results
    ]
    uniform = check_gate_result_uniform(results)
    payload = [r.as_dict() for r in results]
    return {
        "gates": payload,
        "n_gates": len(payload),
        "n_passed": sum(1 for r in payload if r["passed"]),
        "all_ok": all(r["passed"] for r in payload) and uniform.passed,
        "uniform_result_check": uniform.as_dict(),
        "preregistration_sha256": _file_sha256(prereg_path),
        "gates_record_sha256": _file_sha256(gates_path),
    }


def _file_sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
