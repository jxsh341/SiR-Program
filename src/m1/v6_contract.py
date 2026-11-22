"""V6's execution contract: one plan, three phase records, one fingerprint,
and the twelve integrity checks over the recorded artefacts.

WHAT THIS IS. The rules that make a V6 execution's claims auditable. Every
check reads the execution's OWN record -- the phase records, the event log,
the fingerprints, the verdicts -- and never a declaration.

WHY IT IS ONE MODULE. The executor records the facts and the verifier
checks them; both import THIS module, so a rule cannot be enforced on one
side and forgotten on the other. That is the same discipline as the M1
verifier contract, and it is what makes the mutation check meaningful: a
mutated rule is reached through the PRODUCTION import path.

WHAT IT IS NOT. It is not an experiment, not a preregistration, not a
freeze and not an authorization. It contains no hypothesis, no seed band
and no threshold. The scientific content of V6 is the owner's decision; this
module only fixes the constraint that the design must be OBSERVABLE.

THE TWELVE CHECKS (I1-I12), in the order the requirements list them:

    I1  acquisition_observed        the acquisition really happened
    I2  manipulation_applied         a requested manipulation was applied
    I3  arm_state_distinct           a control is not a copy of what it controls
    I4  verdict_state_identified     every verdict names its state
    I5  measurement_isolation        measurement did not change the state
    I6  handoff_identity_matches     the two sides of a hand-off are the same
    I7  gate_plan_equals_executor_plan  one plan, two readers
    I8  expected_field_canonical     one expected-class field, one form
    I9  denominator_explicit         every rate names its population
    I10 scope_guards_called          a defined guard has a production caller
    I11 instrument_isolation         no instrument without its opt-in
    I12 verdict_provenance           a verdict is derived from its endpoints,
                                     and names a file inside the package
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .verifier_contract import substrate_state_fingerprint


class PlanError(RuntimeError):
    """The plan cannot authorise an execution."""


class DonorError(RuntimeError):
    """The donor state could not be constructed or verified.

    Raised rather than logged-and-skipped: an arm whose manipulation cannot
    be applied is an INVALID arm, not a valid arm with a missing field.
    (F10: `{"requested": "shuffled", "applied": "none"}` was accepted by
    every check, and the arm silently became a duplicate of the intact arm.)
    """


#: The checks that MUST appear in an integrity report. A report that omits
#: one is itself a failure -- a check that cannot fail is worse than no
#: check, because it is trusted.
REQUIRED_CHECKS: Tuple[str, ...] = (
    "I1_acquisition_observed",
    "I2_manipulation_applied",
    "I3_arm_state_distinct",
    "I4_verdict_state_identified",
    "I5_measurement_isolation",
    "I6_handoff_identity_matches",
    "I7_gate_plan_equals_executor_plan",
    "I8_expected_field_canonical",
    "I9_denominator_explicit",
    "I10_scope_guards_called",
    "I11_instrument_isolation",
    "I12_verdict_provenance",
)

#: The fields each phase's record must carry. A missing field is a missing
#: OBSERVATION, not a default.
PHASE_FIELDS: Dict[str, Tuple[str, ...]] = {
    "acquisition": (
        "reached_resource",
        "perceived_cell",
        "n_encode_events",
        "encode_cell",
        "encode_addressing",
        "cue_presented",
        "encode_step",
        "steps",
        "readback_observed_disabled",
        "acquisition_expectation",
        "als_present",
    ),
    "checkpoint": (
        "requested",
        "applied",
        "applied_at_step",
        "state_hash_before",
        "state_hash_after",
        "donor_state_hash",
        "donor_identity",
        "donor_verified",
    ),
    "test": (
        "readback_trace",
        "readback_identity",
        "retrieved_cell",
        "confidence",
        "delay",
        "target_with_readback",
        "target_without_readback",
        "state_hash_final",
    ),
}


# ---------------------------------------------------------------------------
# the plan -- ONE plan, read by both the gate and the executor
# ---------------------------------------------------------------------------


def plan_hash(plan: Mapping[str, Any]) -> str:
    """The canonical hash of a plan, whatever its shape.

    ONE implementation, because a second hash function is a second answer
    that drifts from the first -- and because the gate and the executor
    must be able to compare a hash of the SAME plan.
    """
    payload = json.dumps(dict(plan), sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class V6Plan:
    """The plan, as preregistered.

    It is a value, so the gate and the executor cannot disagree about it by
    accident: they read the same object, or they read two objects with the
    same `plan_sha256`, and check I7 compares those hashes.
    """

    name: str
    acquisition_budget: Optional[int]
    cues: Tuple[str, ...] = ()
    delays: Tuple[int, ...] = ()
    interrupt_after: Optional[int] = None
    thresholds: Mapping[str, Any] = field(default_factory=dict)
    #: The acquisition-plasticity window of the substrate that acquires.
    #: It is PREREGISTERED (V6 freezes window 2), so a plan object that
    #: drops it cannot authorise the execution: the executor would fall
    #: back to the substrate's default and run a configuration the
    #: protocol did not name.
    window_hops: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "acquisition_budget": self.acquisition_budget,
            "cues": list(self.cues),
            "delays": list(self.delays),
            "interrupt_after": self.interrupt_after,
            "thresholds": dict(self.thresholds),
            "window_hops": self.window_hops,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "V6Plan":
        return cls(
            name=str(d.get("name") or ""),
            acquisition_budget=(None if d.get("acquisition_budget") is None
                                else int(d["acquisition_budget"])),
            cues=tuple(d.get("cues") or ()),
            delays=tuple(int(x) for x in (d.get("delays") or ())),
            interrupt_after=(None if d.get("interrupt_after") is None
                             else int(d["interrupt_after"])),
            thresholds=dict(d.get("thresholds") or {}),
            window_hops=(None if d.get("window_hops") is None
                         else int(d["window_hops"])),
        )

    @property
    def plan_sha256(self) -> str:
        return plan_hash(self.to_dict())

    def validate(self) -> None:
        """Fail closed if the plan cannot authorise an execution.

        The acquisition budget must be PRESENT and positive: in v5.1 the
        budget was a literal in the executor (`interrupt_after: 6`) that
        truncated the acquisition before the resource could be reached, and
        the declared `reached_resource: False` was accepted by every check.
        A plan without a budget cannot be executed, and a plan whose
        interrupt point is undefined cannot be shared by the gate and the
        executor (F9: G7 validated `interrupt_after: None` while the
        executor ran `6`).
        """
        if not self.name:
            raise PlanError("the plan has no name")
        if self.acquisition_budget is None:
            raise PlanError(
                "the plan has no acquisition budget: the acquisition phase's "
                "length must come from the preregistration, not from a "
                "literal in the executor")
        if int(self.acquisition_budget) < 1:
            raise PlanError(
                f"the acquisition budget is {self.acquisition_budget!r}: it "
                "must be at least one step")
        if not self.cues:
            raise PlanError("the plan names no cues")
        if self.interrupt_after is None:
            raise PlanError(
                "the plan has no interrupt point: the gate and the executor "
                "must read the same one, so it cannot be undefined")


def load_plan(path: Any) -> V6Plan:
    """Read the plan from the preregistration and validate it."""
    p = json.loads(open(path, "r", encoding="utf-8").read())
    plan = V6Plan.from_dict(p.get("plan") or p)
    plan.validate()
    return plan


# ---------------------------------------------------------------------------
# the phase records
# ---------------------------------------------------------------------------


@dataclass
class PhaseRecord:
    """One phase's recorded facts."""

    phase: str
    fields: Dict[str, Any] = field(default_factory=dict)

    def missing(self) -> List[str]:
        required = PHASE_FIELDS.get(self.phase, ())
        return [name for name in required if name not in self.fields]

    def is_complete(self) -> bool:
        return not self.missing()

    def as_dict(self) -> Dict[str, Any]:
        return {"phase": self.phase, "fields": dict(self.fields)}


# ---------------------------------------------------------------------------
# the check result
# ---------------------------------------------------------------------------


#: The three states a check can be in. A check that could not be EVALUATED
#: is neither passed nor failed: it is pending, and a pending check is
#: reported as pending -- never as passed.
PASS = "PASS"
FAIL = "FAIL"
NOT_EVALUATED = "NOT_EVALUATED"


@dataclass(frozen=True)
class CheckResult:
    check_id: str
    passed: bool
    detail: str
    status: str = PASS

    def as_dict(self) -> Dict[str, Any]:
        return {"check": self.check_id, "passed": self.passed,
                "status": self.status, "detail": self.detail}


def _ok(check_id: str, detail: str) -> CheckResult:
    return CheckResult(check_id, True, detail, PASS)


def _bad(check_id: str, detail: str) -> CheckResult:
    return CheckResult(check_id, False, detail, FAIL)


def _pending(check_id: str, detail: str) -> CheckResult:
    """The check could not be evaluated -- it is NOT a pass."""
    return CheckResult(check_id, False, detail, NOT_EVALUATED)


# ---------------------------------------------------------------------------
# the ONE fingerprint
# ---------------------------------------------------------------------------


def state_fingerprint(loop: Any) -> Dict[str, Any]:
    """The state fingerprint a verdict is measured against.

    It has TWO parts, and both are needed:

    * the M1 contract's `substrate_state_fingerprint` -- the substrate's
      weights, its association registry and its learning configuration.
      There is ONE implementation of that, because a second hash function
      is a second answer that drifts from the first;
    * the ALS's OWN runtime-state digest -- the substrate's own hash of the
      state the read-back is taken from.

    The second part is not optional. A manipulation in V6 changes the ALS's
    runtime state, and the first part alone is blind to it: the first
    implementation of this fingerprint reported the intact arm and the
    shuffled arm as the SAME state, because the weights and the registry
    were unchanged. The state a verdict is measured against is the state
    the read-back comes from.
    """
    base = substrate_state_fingerprint(loop)
    als = getattr(loop, "wm", None)
    runtime_digest = None
    try:
        runtime_digest = als.digest() if als is not None else None
    except Exception:
        runtime_digest = None
    payload = {"substrate": base, "als_runtime_state": runtime_digest}
    sha = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    return {"state_sha256": sha, "domains": payload}


def fingerprint_sha(loop: Any) -> Optional[str]:
    fp = state_fingerprint(loop)
    return fp.get("state_sha256")


# ---------------------------------------------------------------------------
# the donor -- constructed, verified, and never silently skipped
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Donor:
    """A constructed donor state: the content a manipulation installs."""

    identity: Dict[str, Any]
    state_hash: str
    cue: str
    cell: Tuple[int, ...]
    verified: bool = True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "identity": dict(self.identity),
            "state_hash": self.state_hash,
            "cue": self.cue,
            "cell": list(self.cell),
            "verified": self.verified,
        }


def verify_donor(donor: Donor, expected_cue: str,
                 expected_cell: Sequence[int]) -> None:
    """Fail closed unless the donor IS the state that was asked for.

    A donor that does not carry the requested cue and cell is not a donor:
    installing it would silently install something else.
    """
    if donor is None:
        raise DonorError("no donor was constructed")
    if not donor.verified:
        raise DonorError("the donor was not verified")
    if donor.cue != expected_cue:
        raise DonorError(
            f"the donor carries cue {donor.cue!r}, not {expected_cue!r}")
    if list(donor.cell) != list(expected_cell):
        raise DonorError(
            f"the donor carries cell {list(donor.cell)}, not "
            f"{list(expected_cell)}")
    if not donor.state_hash:
        raise DonorError("the donor has no state hash")


# ---------------------------------------------------------------------------
# the gate result -- ONE shape for every gate
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GateResult:
    """The uniform gate result.

    `detail` is ALWAYS a string and `evidence` is ALWAYS a dict, so a
    consumer can read `result["evidence"]["checks"]` for every gate without
    a special case. (F12: G7's `GateResult` had `detail` and `evidence`
    swapped, so a uniform consumer read a string where it expected the
    checks.)
    """

    name: str
    passed: bool
    detail: str
    evidence: Dict[str, Any] = field(default_factory=dict)
    state_sha256: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "detail": self.detail,
            "evidence": dict(self.evidence),
            "state_sha256": self.state_sha256,
        }


def check_gate_result_uniform(results: Sequence[Any]) -> CheckResult:
    """Every gate result has the same shape, and names its state."""
    check_id = "gate_result_uniform"
    if not results:
        return _bad(check_id, "no gate results were recorded")
    for r in results:
        # The RESULT is inspected, not its serialisation: a serialisation
        # that coerces a malformed field into the right shape would hide
        # the defect the check exists to find.
        if hasattr(r, "detail") and hasattr(r, "evidence"):
            name = getattr(r, "name", None)
            detail = r.detail
            evidence = r.evidence
            state = getattr(r, "state_sha256", None)
        else:
            d = r.as_dict() if hasattr(r, "as_dict") else dict(r)
            name = d.get("name")
            detail = d.get("detail")
            evidence = d.get("evidence")
            state = d.get("state_sha256")
        if not isinstance(detail, str):
            return _bad(check_id,
                        f"gate {name!r}: `detail` is "
                        f"{type(detail).__name__}, not a string")
        if not isinstance(evidence, dict):
            return _bad(check_id,
                        f"gate {name!r}: `evidence` is "
                        f"{type(evidence).__name__}, not a dict")
        if "checks" not in evidence:
            return _bad(check_id,
                        f"gate {name!r}: `evidence` carries no `checks`")
        if not state:
            return _bad(check_id,
                        f"gate {name!r}: names no state -- a verdict "
                        "that cannot name its state cannot be audited")
    return _ok(check_id, f"{len(results)} gate results share one shape and "
                         "name their state")


# ---------------------------------------------------------------------------
# the twelve checks
# ---------------------------------------------------------------------------


def _events(artefacts: Mapping[str, Any], phase: Optional[str] = None,
            api: Optional[str] = None) -> List[Dict[str, Any]]:
    events = artefacts.get("events") or []
    out = []
    for e in events:
        if not isinstance(e, Mapping):
            continue
        if phase is not None and e.get("phase") != phase:
            continue
        if api is not None and e.get("api") != api:
            continue
        out.append(dict(e))
    return out


def check_acquisition_observed(artefacts: Mapping[str, Any]) -> CheckResult:
    """I1 -- the acquisition phase really acquired something.

    The facts are RE-DERIVED from the event log, not read from the
    executor's summary: the number of encodes is the number of cue
    presentations the substrate received, and "the read-back was disabled"
    is the absence of a read-back consultation during the acquisition
    phase. A declaration cannot satisfy either.
    """
    check_id = "I1_acquisition_observed"
    rec = artefacts.get("phase_acquisition")
    if not isinstance(rec, Mapping):
        return _bad(check_id, "no acquisition record was written")
    missing = PhaseRecord("acquisition", dict(rec)).missing()
    if missing:
        return _bad(check_id, "the acquisition record is missing: "
                              + ", ".join(missing))
    if _events(artefacts, phase="acquisition", api="read_back_state"):
        return _bad(check_id,
                    "the event log records a read-back consultation during "
                    "the acquisition phase")
    expectation = str(rec.get("acquisition_expectation") or "encode")
    if expectation == "no_als":
        # The arm is DESIGNED to have no ALS. Its precondition is that
        # there was none and that nothing consulted a read-back -- the
        # opposite of the encoding arms', and equally observable.
        if rec.get("als_present"):
            return _bad(check_id,
                        "the no-ALS arm records an ALS: the arm did not test "
                        "what it claims to test")
        if int(rec.get("n_encode_events") or 0) != 0:
            return _bad(check_id,
                        "the no-ALS arm records an encode event")
        if not rec.get("readback_observed_disabled"):
            return _bad(check_id,
                        "the no-ALS arm records a read-back consultation")
        return _ok(check_id, "the no-ALS arm had no ALS and consulted no "
                             "read-back")
    if expectation != "encode":
        return _bad(check_id,
                    f"unknown acquisition expectation {expectation!r}")
    presents = _events(artefacts, phase="acquisition", api="present_cue")
    if not presents:
        return _bad(check_id,
                    "the event log records no cue presentation during the "
                    "acquisition phase: the acquisition did not happen")
    if int(rec.get("n_encode_events") or 0) != len(presents):
        return _bad(check_id,
                    f"the acquisition record claims "
                    f"{rec.get('n_encode_events')} encode events, but the "
                    f"event log records {len(presents)}")
    if not rec.get("readback_observed_disabled"):
        return _bad(check_id,
                    "the read-back was consulted during the acquisition "
                    "phase: the acquisition was not independent of it")
    if rec.get("encode_cell") is None:
        return _bad(check_id, "the acquisition record names no encoded cell")
    if not rec.get("cue_presented"):
        return _bad(check_id, "the acquisition record says no cue was "
                              "presented")
    return _ok(check_id, f"{len(presents)} cue presentation(s) recorded in "
                         "the acquisition phase, with no read-back "
                         "consultation in it")


def check_manipulation_applied(artefacts: Mapping[str, Any]) -> CheckResult:
    """I2 -- a requested manipulation was actually applied."""
    check_id = "I2_manipulation_applied"
    rec = artefacts.get("phase_checkpoint")
    if not isinstance(rec, Mapping):
        return _bad(check_id, "no checkpoint record was written")
    missing = PhaseRecord("checkpoint", dict(rec)).missing()
    if missing:
        return _bad(check_id, "the checkpoint record is missing: "
                              + ", ".join(missing))
    requested = rec.get("requested")
    applied = rec.get("applied")
    if requested != applied:
        return _bad(check_id,
                    f"the manipulation was requested as {requested!r} but "
                    f"recorded as applied {applied!r}")
    if requested not in (None, "none", "blanked", "shuffled"):
        return _bad(check_id, f"unknown manipulation {requested!r}")
    if requested == "shuffled":
        if not rec.get("donor_verified"):
            return _bad(check_id, "the shuffled arm's donor was not verified")
        if not rec.get("donor_state_hash"):
            return _bad(check_id, "the shuffled arm names no donor state")
        if not rec.get("donor_identity"):
            return _bad(check_id, "the shuffled arm records no donor identity")
        if rec.get("state_hash_after") == rec.get("state_hash_before"):
            return _bad(check_id,
                        "the shuffled arm's state is unchanged: the "
                        "manipulation was not applied")
    if requested == "none":
        if rec.get("state_hash_after") != rec.get("state_hash_before"):
            return _bad(check_id,
                        "the unmanipulated arm's state changed: something "
                        "else altered it")
    return _ok(check_id, f"the requested manipulation {requested!r} was "
                         "applied and recorded")


def check_arm_state_distinct(artefacts: Mapping[str, Any]) -> CheckResult:
    """I3 -- a manipulated arm is not a copy of the arm it controls.

    This is the general form of F10: two arms that must differ shared a
    state hash (`619ac4b668b1bc4e`), so the "shuffled" arm was the intact
    arm and its result proved nothing.
    """
    check_id = "I3_arm_state_distinct"
    units = artefacts.get("units") or []
    if not units:
        return _pending(check_id, "no units were recorded")
    by_arm: Dict[str, List[Mapping[str, Any]]] = {}
    for u in units:
        if not isinstance(u, Mapping):
            continue
        by_arm.setdefault(str(u.get("arm")), []).append(u)
    # The reference arm is found BY THE ARM FAMILY, never by a hardcoded
    # legacy name. The V6 arm family names its reference condition
    # "intact"; the v5.1 alias family names it "e2e-md". A check that
    # looked up one name would be permanently PENDING on the other
    # family -- which is exactly what happened: on every V6 set this
    # check could never decide anything.
    reference_arm = next((a for a in sorted(by_arm)
                          if a in REFERENCE_ARMS), None)
    intact = [u for u in by_arm.get(reference_arm, [])] if reference_arm else []
    if not intact:
        # The distinctness check is a SET-level check: it needs the intact
        # arm and the manipulated arm together. A single unit cannot
        # satisfy it, and a single unit cannot fail it either -- so it is
        # PENDING, and a pending check is never reported as a pass.
        return _pending(check_id,
                        "the unit set carries no intact arm to compare "
                        "against: the distinctness check is a set-level "
                        "check")
    manipulated = {arm: group for arm, group in by_arm.items()
                   if arm != reference_arm}
    if not manipulated:
        # An intact arm ALONE trivially shares nothing with anything: that
        # is a vacuous pass, not a result. The check needs the arms
        # together, so it is PENDING until the family is run.
        return _pending(check_id,
                        "the unit set carries no manipulated arm: the "
                        "distinctness check needs the intact arm and the "
                        "manipulated arms together")
    # The comparison is WITHIN A REPLICATE. The arms are paired at the
    # same cell, so a manipulated arm is compared with the reference arm
    # AT ITS OWN REPLICATE -- and the state compared is the CHECKPOINT
    # state, the state the manipulation acts on. The "test"-phase state
    # cannot be used: the executor installs a blank probe during the
    # test phase, so every arm's test-phase state is the same by
    # construction, and comparing it would either fail every legitimate
    # run or pass every forged one.
    def _replicate(u: Mapping[str, Any]) -> Any:
        return u.get("replicate")

    intact_by_replicate: Dict[Any, set] = {}
    for u in intact:
        intact_by_replicate.setdefault(_replicate(u), set()).add(
            u.get("state_sha256"))
    compared = 0
    for arm, group in sorted(manipulated.items()):
        for u in group:
            peers = intact_by_replicate.get(_replicate(u))
            if not peers:
                continue
            compared += 1
            if u.get("state_sha256") in peers:
                return _bad(check_id,
                            f"arm {arm!r} shares the reference arm's state "
                            f"hash {u.get('state_sha256')} at replicate "
                            f"{_replicate(u)!r}: it is a copy of the "
                            "condition it controls")
    if not compared:
        return _pending(check_id,
                        "the arms were not paired within a replicate, so "
                        "the distinctness could not be decided")
    return _ok(check_id,
               f"{len(by_arm)} arms carry distinct states at the checkpoint")


def check_verdict_state_identified(artefacts: Mapping[str, Any]) -> CheckResult:
    """I4 -- every verdict names the state it was measured against."""
    check_id = "I4_verdict_state_identified"
    verdicts = artefacts.get("verdicts") or []
    if not verdicts:
        return _bad(check_id, "no verdicts were recorded")
    phase_hashes = artefacts.get("state_fingerprints") or {}
    for v in verdicts:
        if not isinstance(v, Mapping):
            return _bad(check_id, "a verdict is not a record")
        name = v.get("name")
        sha = v.get("state_sha256")
        if not sha:
            return _bad(check_id,
                        f"verdict {name!r} names no state: it cannot be "
                        "audited")
        phase = v.get("phase")
        expected = phase_hashes.get(phase)
        if expected is not None and sha != expected:
            return _bad(check_id,
                        f"verdict {name!r} names state {sha} but its phase "
                        f"{phase!r} was measured against {expected}")
    return _ok(check_id, f"{len(verdicts)} verdicts name the state they were "
                         "measured against")


def check_measurement_isolation(artefacts: Mapping[str, Any]) -> CheckResult:
    """I5 -- a measurement did not change the state it measured."""
    check_id = "I5_measurement_isolation"
    windows = artefacts.get("measurement_windows") or []
    if not windows:
        acq = artefacts.get("phase_acquisition") or {}
        if str(acq.get("acquisition_expectation") or "") == "no_als":
            # The no-ALS arm has nothing to measure: there is no read-back
            # and no state to isolate. That is a PENDING check, not a pass.
            return _pending(check_id,
                            "the no-ALS arm has no measurement window: there "
                            "is no read-back to isolate")
        return _bad(check_id, "no measurement windows were recorded")
    for w in windows:
        before = w.get("before")
        after = w.get("after")
        if before != after and not w.get("explained"):
            return _bad(check_id,
                        f"the measurement window {w.get('name')!r} changed "
                        f"the state from {before} to {after} with no recorded "
                        "cause")
    return _ok(check_id, f"{len(windows)} measurement window(s) left the "
                         "state unchanged, or recorded the cause")


def check_handoff_identity_matches(artefacts: Mapping[str, Any]) -> CheckResult:
    """I6 -- the read-back the unit USED is the read-back the PROTOCOL names.

    TWO things are checked, and they are not the same thing.

    1. The hand-off record is structurally complete: both sides named and
       equal. On its own this establishes very little, because the executor
       assigns both sides from ONE variable -- so a match is guaranteed by
       construction and proves nothing about the world.
    2. F-AN-2, the substance: the CANONICAL identity of the read-back the
       unit was actually decoded with, MEASURED from the adapter's own
       read-back object, must equal the protocol's read-back identity,
       which an INDEPENDENT party resolved from the pinned G3 record and
       stamped as `protocol_readback_sha256`. The two sides of this
       comparison have different sources, so it can fail -- which is
       exactly what makes it worth having.
    """
    check_id = "I6_handoff_identity_matches"
    handoffs = artefacts.get("handoffs") or []
    if not handoffs:
        return _bad(check_id, "no hand-offs were recorded")
    for h in handoffs:
        sender = h.get("sender_id")
        receiver = h.get("receiver_id")
        if not sender or not receiver:
            return _bad(check_id,
                        f"the hand-off {h.get('name')!r} has an unnamed side")
        if sender != receiver:
            return _bad(check_id,
                        f"the hand-off {h.get('name')!r} passed {sender!r} to "
                        f"{receiver!r}: the receiving side is not the thing "
                        "that was handed over")

    protocol_identity = artefacts.get("protocol_readback_sha256")
    if not protocol_identity:
        return _bad(check_id,
                    "the execution records no protocol read-back identity. "
                    "The binding this check exists to make needs a value "
                    "from OUTSIDE the executor -- resolved from the pinned "
                    "G3 record by the caller -- and a record that omits it "
                    "has not established which read-back it was decoded "
                    "with. Absent is not 'any'.")
    identity = (artefacts.get("phase_test") or {}).get("readback_identity")
    measured = ((identity or {}).get("readback_identity_sha256")
                if isinstance(identity, Mapping) else None)

    if artefacts.get("arm") in NO_READBACK_ARMS:
        # No read-back exists to bind. The record must SAY so, and must not
        # quietly acquire an identity: an identity on a no-read-back arm is
        # a contradiction, not a bonus.
        if measured:
            return _bad(check_id,
                        f"the {artefacts.get('arm')!r} arm has no read-back "
                        f"to consult, yet records the read-back identity "
                        f"{measured}")
        for h in handoffs:
            if h.get("sender_id") != "NO_READ_BACK" or \
                    h.get("receiver_id") != "NO_READ_BACK":
                return _bad(check_id,
                            f"the {artefacts.get('arm')!r} arm has no "
                            "read-back, but its hand-off does not say "
                            "NO_READ_BACK on both sides")
        return _ok(check_id,
                   "no read-back to consult, and the record says so on both "
                   "sides of the hand-off")
    if not measured:
        return _bad(check_id,
                    "the unit does not record WHICH read-back decoded it. "
                    "The identity must be measured from the object the "
                    "decode used; an unmeasured identity is not 'any "
                    "identity', and the hand-off's own two fields cannot "
                    "substitute for it")
    if measured != protocol_identity:
        return _bad(check_id,
                    f"the unit was decoded with read-back {measured} but "
                    f"the protocol's read-back is {protocol_identity}: the "
                    "identity the gate certified is not the identity the "
                    "experiment used")
    return _ok(check_id,
               "the read-back the unit used IS the protocol's read-back: "
               "its identity was measured from the decode and matches the "
               "independently resolved protocol identity")


def check_gate_plan_equals_executor_plan(artefacts: Mapping[str, Any]) -> CheckResult:
    """I7 -- the gate and the executor read the same plan."""
    check_id = "I7_gate_plan_equals_executor_plan"
    executor_sha = artefacts.get("plan_sha256")
    gate_sha = artefacts.get("gate_plan_sha256")
    if not executor_sha:
        return _bad(check_id, "the execution records no plan hash")
    if not gate_sha:
        return _bad(check_id,
                    "no GATE plan hash was recorded. F-AN-3: the executor "
                    "must not supply this value from its own plan object -- "
                    "it is read from the gate's OWN certified result by the "
                    "caller. A record without it has not established that "
                    "the gate and the executor read the same plan, and "
                    "comparing the executor's plan hash with itself would "
                    "be self-certification")
    if executor_sha != gate_sha:
        return _bad(check_id,
                    f"the executor read plan {executor_sha} and the gate read "
                    f"{gate_sha}: the gate certifies a configuration the "
                    "experiment never runs")
    return _ok(check_id, "the gate and the executor read the same plan")


def check_expected_field_canonical(artefacts: Mapping[str, Any]) -> CheckResult:
    """I8 -- one expected-class field, in one representation, non-empty.

    (F13: the expected-class key was missing, and a second key with a
    different name held the value, so every G3 outcome collapsed to
    PREDICTIVE-INCONCLUSIVE regardless of the data.)
    """
    check_id = "I8_expected_field_canonical"
    expected = artefacts.get("expected_class")
    if expected is None:
        return _bad(check_id, "no expected-class field was recorded")
    if isinstance(expected, (str, list, tuple)) and len(expected) == 0:
        return _bad(check_id, "the expected-class field is empty")
    legacy = artefacts.get("expected_cell")
    if legacy is not None and legacy != expected:
        return _bad(check_id,
                    f"the expected-class field is {expected!r} but the legacy "
                    f"field says {legacy!r}: two representations disagree")
    return _ok(check_id, f"the expected class is {expected!r}, in one "
                         "canonical field")


def check_denominator_explicit(artefacts: Mapping[str, Any]) -> CheckResult:
    """I9 -- every rate names the population it is over.

    (F14: the exclusion rate was computed over the executed set while the
    screen's rates came from the package's population denominators, so a
    reader could not tell which population a rate was over.)
    """
    check_id = "I9_denominator_explicit"
    denominators = artefacts.get("denominators") or {}
    if not denominators:
        return _bad(check_id, "no denominators were recorded")
    for name, d in denominators.items():
        if not isinstance(d, Mapping):
            return _bad(check_id, f"denominator {name!r} is not a record")
        for key in ("numerator", "denominator", "population"):
            if key not in d:
                return _bad(check_id,
                            f"denominator {name!r} does not state its {key}")
        if int(d.get("denominator") or 0) <= 0:
            return _bad(check_id,
                        f"denominator {name!r} is {d.get('denominator')!r}")
    return _ok(check_id, f"{len(denominators)} rate(s) name their population")


def check_scope_guards_called(artefacts: Mapping[str, Any]) -> CheckResult:
    """I10 -- every scope guard the protocol defines has a production caller.

    (A10/A11 in the G2/G3 audit: `check_scope` and
    `check_stand_in_substitution` were defined and never called, so the
    guard was theatre.)
    """
    check_id = "I10_scope_guards_called"
    guards = artefacts.get("scope_guards") or {}
    if not guards:
        return _bad(check_id, "no scope guards were declared")
    for name, called in sorted(guards.items()):
        if not called:
            return _bad(check_id,
                        f"the scope guard {name!r} has no production caller")
    return _ok(check_id, f"{len(guards)} scope guard(s) are called")


def check_instrument_isolation(artefacts: Mapping[str, Any]) -> CheckResult:
    """I11 -- no instrument was reachable without its opt-in."""
    check_id = "I11_instrument_isolation"
    instruments = artefacts.get("instruments") or {}
    if not instruments:
        return _bad(check_id, "no instruments were declared")
    for name, used in sorted(instruments.items()):
        if used:
            return _bad(check_id,
                        f"the instrument {name!r} was used in a production "
                        "unit without its opt-in")
    return _ok(check_id, f"{len(instruments)} instrument(s) unused")


def _apply_rule(rule: Any, observed: Any, expected: Any) -> Optional[bool]:
    """Apply a derivation rule to the RECORDED values.

    The rule is applied by the CHECK, over the values the execution
    recorded -- so a verdict cannot be justified by a declaration: if the
    recorded endpoint does not satisfy the rule, the verdict does not
    follow from it.
    """
    if rule == "greater_than_zero":
        try:
            return float(observed) > 0.0
        except (TypeError, ValueError):
            return False
    if rule == "equals":
        return observed == expected
    if rule == "not_equals":
        return observed != expected
    if rule == "is_true":
        return observed is True
    if rule == "is_false":
        return observed is False
    if rule == "is_none":
        return observed is None
    return None


def check_verdict_provenance(artefacts: Mapping[str, Any]) -> CheckResult:
    """I12 -- a verdict is derived from its recorded endpoints, and names a
    file that is inside the authoritative package.

    The second clause is the provenance condition: a verdict may not name a
    file outside the package (the exploratory prototype outputs, the scratch
    probe and the `audit/` working directory are outside it by
    construction).
    """
    check_id = "I12_verdict_provenance"
    derivations = artefacts.get("verdict_derivations") or []
    if not derivations:
        return _bad(check_id, "no verdict derivations were recorded")
    statuses = {}
    for v in artefacts.get("verdicts") or []:
        if isinstance(v, Mapping) and v.get("name"):
            statuses[str(v["name"])] = str(v.get("status"))
    for d in derivations:
        if not isinstance(d, Mapping):
            return _bad(check_id, "a verdict derivation is not a record")
        for key in ("verdict", "endpoint", "observed", "expected", "rule",
                    "source"):
            if key not in d:
                return _bad(check_id,
                            f"the derivation for {d.get('verdict')!r} does not "
                            f"state its {key}")
        holds = _apply_rule(d.get("rule"), d.get("observed"), d.get("expected"))
        if holds is None:
            return _bad(check_id,
                        f"the derivation for {d.get('verdict')!r} states an "
                        f"unknown rule {d.get('rule')!r}")
        name = str(d.get("verdict"))
        status = statuses.get(name)
        if status is None:
            return _bad(check_id,
                        f"the derivation names the verdict {name!r}, which "
                        "was not recorded")
        if (status == "DEMONSTRATED") != bool(holds):
            return _bad(check_id,
                        f"the verdict {name!r} is recorded as {status!r} but "
                        f"its endpoint {d.get('endpoint')!r} does not support "
                        "that")
        source = str(d.get("source"))
        members = artefacts.get("package_members")
        if members is not None and source not in members:
            return _bad(check_id,
                        f"the verdict {d.get('verdict')!r} names {source!r}, "
                        "which is not in the authoritative package")
    return _ok(check_id, f"{len(derivations)} verdict(s) are derived from "
                         "their recorded endpoints")


#: The check functions, in the order the requirements list them.
#: The canonical named value for an arm that must read back NO content.
NO_CONTENT_EXPECTED_CLASS = "NO_CONTENT"

#: What each preregistered arm must read back, and where that class
#: comes from. ONE table: the executor RECORDS this class and the seed
#: manifest ALLOCATES it, and two copies of the rule are two answers
#: that drift apart -- which is exactly what had happened: the manifest
#: allocated the ENCODED cell for the two no-content arms while the
#: executor recorded NO_CONTENT for them, under one field name.
EXPECTED_READBACK_BY_ARM = {
    "intact": "encoded_cell",
    "shuffled": "donor_cell",
    "blanked": "no_content",
    "no-als": "no_content",
}


def expected_readback_class(arm: str,
                            encoded_cell: Optional[Sequence[int]],
                            donor_cell: Optional[Sequence[int]]
                            ) -> Optional[Any]:
    """The read-back class an arm must produce, or None if unknown.

    None means "this is not a preregistered arm": the historical v5.1
    alias family keeps the executor's own rule, and the seed manifest
    never allocates an alias arm, so the two cannot disagree.
    """
    kind = EXPECTED_READBACK_BY_ARM.get(arm)
    if kind == "donor_cell":
        return list(donor_cell or [])
    if kind == "encoded_cell":
        return list(encoded_cell or [])
    if kind == "no_content":
        return NO_CONTENT_EXPECTED_CLASS
    return None


#: The arms with NO read-back to consult. ONE definition, two readers: the
#: executor builds `with_als` from it, and I6 reads it to decide whether an
#: absent measured identity is legitimate. Note that "blanked" is NOT in
#: this set -- the blanked arm still decodes, against a blank state, so it
#: still has a read-back whose identity must be bound.
NO_READBACK_ARMS = ("no-als",)

#: The arms that are the REFERENCE condition -- the arm the others are
#: compared against. The V6 family names it "intact"; the historical
#: v5.1 alias family names it "e2e-md". Both are reference conditions,
#: so a check that names only one of them is blind on the other.
REFERENCE_ARMS = ("intact", "e2e-md")

#: The state a set-level comparison must use: the checkpoint state --
#: the state the manipulation acts on and the state the verdicts are
#: measured against. The test-phase state is NOT usable: the executor
#: installs a blank probe during the test phase, so every arm's
#: test-phase state is identical by construction.
STATE_PHASE_FOR_SET_COMPARISON = "checkpoint"

CHECK_FUNCTIONS = (
    ("I1_acquisition_observed", check_acquisition_observed),
    ("I2_manipulation_applied", check_manipulation_applied),
    ("I3_arm_state_distinct", check_arm_state_distinct),
    ("I4_verdict_state_identified", check_verdict_state_identified),
    ("I5_measurement_isolation", check_measurement_isolation),
    ("I6_handoff_identity_matches", check_handoff_identity_matches),
    ("I7_gate_plan_equals_executor_plan",
     check_gate_plan_equals_executor_plan),
    ("I8_expected_field_canonical", check_expected_field_canonical),
    ("I9_denominator_explicit", check_denominator_explicit),
    ("I10_scope_guards_called", check_scope_guards_called),
    ("I11_instrument_isolation", check_instrument_isolation),
    ("I12_verdict_provenance", check_verdict_provenance),
)


def run_integrity_checks(artefacts: Mapping[str, Any]) -> Dict[str, Any]:
    """Run every check over the recorded artefacts.

    A check that raises is a FAILING check, not a missing one: an exception
    inside a check means the check could not establish its property, and a
    property that could not be established did not hold.
    """
    results: List[Dict[str, Any]] = []
    for check_id, fn in CHECK_FUNCTIONS:
        try:
            r = fn(artefacts)
        except Exception as exc:  # a check that cannot decide has failed
            r = _bad(check_id, f"the check raised {type(exc).__name__}: {exc}")
        results.append(r.as_dict())
    names = {r["check"] for r in results}
    missing = [c for c in REQUIRED_CHECKS if c not in names]
    for c in missing:
        results.append({"check": c, "passed": False,
                        "detail": "the check did not run: a check that "
                                  "cannot fail is worse than no check"})
    passed = sum(1 for r in results if r.get("status") == PASS)
    failed = sum(1 for r in results if r.get("status") == FAIL)
    pending = sum(1 for r in results if r.get("status") == NOT_EVALUATED)
    return {
        "checks": results,
        "n_checks": len(results),
        "n_passed": passed,
        "n_failed": failed,
        "n_not_evaluated": pending,
        "all_passed": failed == 0 and pending == 0,
        "missing_checks": missing,
    }
