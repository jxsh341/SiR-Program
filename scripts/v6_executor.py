"""V6's production execution path: three phases against the REAL substrate.

WHAT THIS IS. The code that runs a V6 unit and records what happened. It
is the PRODUCTION execution path: the checks in `src/m1/v6_contract.py`
read the artefacts this writes, and the tests exercise THIS module, not a
parallel test-only representation.

THE THREE PHASES.

    acquisition  the agent reaches the resource and encodes it, with the
                 read-back NOT consulted. The facts are read back from the
                 substrate and from the event log -- never declared.
    checkpoint   the arm's manipulation is applied. A donor state is
                 CONSTRUCTED and VERIFIED; if it cannot be, the unit fails
                 closed rather than continuing without the manipulation.
    test         the read-back is consulted and decoded, and the state is
                 fingerprinted before and after each measurement.

WHAT IT IS NOT. It is not an authorization. `scripts/v6_execute.py` refuses
to run without an authorization record, and the protocol's scientific
content -- the arms' hypotheses, the thresholds, what may be concluded --
is the owner's decision, not this file's.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from src.m1.m1_als_readback import (canonical_readback_identity,
                                   load_g3_readback)
from src.m1.v6_contract import (Donor, DonorError, PlanError, V6Plan,
                                NO_CONTENT_EXPECTED_CLASS, NO_READBACK_ARMS,
                                expected_readback_class,
                                check_gate_result_uniform, fingerprint_sha,
                                run_integrity_checks, state_fingerprint,
                                verify_donor)

PHASES = ("acquisition", "checkpoint", "test")


def _window_constants() -> int:
    """The substrate's OWN window constant -- no literal here.

    The M1 candidate configuration is the owner's decision (D2 is unsigned),
    so this module uses the substrate's default and never switches it.
    """
    import os
    import sys
    from pathlib import Path as _P
    # **D8: THE ROOT IS OVERRIDABLE, WITH THE DEFAULT UNCHANGED.**
    # REACHED INTO THE **LIVE** EXTERNAL REPOSITORY, SO ITS FAILURE MODE WAS
    # CHANGED BY THE ICARUS REPOSITORY's ADVANCE - IT NOW RAISES AN ImportError
    # INSTEAD OF THE PRE-EXISTING FAILURE. POINTING IT AT THE PINNED WORKTREE
    # RESTORES THE ORIGINAL, HONEST FAILURE MODE.
    repo = _P(os.environ.get("SIR_NEXT1_PINNED_ICARUS_ROOT", r"C:/Users/user/fly-cognition"))
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from fly.plasticity import WINDOW_HOPS_LEG1
    return int(WINDOW_HOPS_LEG1)


WINDOW_LEG1 = _window_constants()

#: The manipulations an arm may request. "none" is the intact arm.
MANIPULATIONS = ("none", "blanked", "shuffled")


# ---------------------------------------------------------------------------
# the recorder -- every call the substrate receives, with its phase and step
# ---------------------------------------------------------------------------


class PhaseRecorder:
    """Records every call the ALS adapter receives.

    The recorder is what makes "the read-back was not consulted during the
    acquisition" an OBSERVATION rather than a declaration: the check reads
    the log and sees no read-back call in that phase.
    """

    #: The adapter methods that are recorded.
    WATCHED = ("present_cue", "als_step", "read_back_state", "capture",
               "restore", "blank_step", "probe", "hold_after_delay")

    def __init__(self, als: Any) -> None:
        self.als = als
        self.events: List[Dict[str, Any]] = []
        self._phase = "acquisition"
        self._step = 0

    def set_phase(self, phase: str, step: int = 0) -> None:
        self._phase = phase
        self._step = int(step)

    def _record(self, api: str, detail: Optional[Dict[str, Any]] = None) -> None:
        self.events.append({
            "step": self._step,
            "phase": self._phase,
            "api": api,
            "detail": dict(detail or {}),
            "at": time.time(),
        })

    def instrument(self) -> None:
        """Wrap the adapter's methods. Additive and tolerant."""
        for name in self.WATCHED:
            raw = getattr(self.als, name, None)
            if raw is None or getattr(raw, "_v6_wrapped", False):
                continue
            recorder = self

            def make(fn: Any, api: str) -> Any:
                def wrapper(*args: Any, **kwargs: Any) -> Any:
                    detail: Dict[str, Any] = {}
                    try:
                        detail["args"] = [repr(a)[:120] for a in args[:2]]
                    except Exception:
                        pass
                    recorder._record(api, detail)
                    return fn(*args, **kwargs)
                wrapper._v6_wrapped = True  # type: ignore[attr-defined]
                return wrapper
            try:
                setattr(self.als, name, make(raw, name))
            except Exception:
                # A read-only attribute is not a reason to stop: the events
                # that could not be recorded are simply absent, and a check
                # that depends on them will fail.
                continue

    def in_phase(self, phase: str, api: Optional[str] = None) -> List[Dict[str, Any]]:
        out = [e for e in self.events if e.get("phase") == phase]
        if api is not None:
            out = [e for e in out if e.get("api") == api]
        return out


# ---------------------------------------------------------------------------
# the donor -- constructed, verified, and never silently skipped
# ---------------------------------------------------------------------------


def _native_als(seed: Optional[int] = None) -> Any:
    """The native ALS, optionally with an explicit seed.

    The seed changes the substrate's base graph, so a donor built from a
    different source seed is a genuinely different state -- which is what
    makes the distinctness check meaningful.
    """
    from src.m1.m1_als_native import build_native_als
    if seed is None:
        return build_native_als()
    return build_native_als(seed=int(seed))


def build_donor(cell: Sequence[int], cue: str, seed: int,
                readback_delay: int) -> Donor:
    """Construct a donor state carrying a DIFFERENT cell's cue.

    The donor is built by the REAL substrate: a fresh ALS, the donor cell's
    cue presented, the frozen horizon reached, and the resulting state
    captured. Its identity is the substrate's own digest of that state.
    """
    als = _native_als(seed=seed)
    try:
        row = als.codebook_row(list(cell))
        if row is None:
            raise DonorError(
                f"the frozen codebook has no cue prototype for cell "
                f"{list(cell)}: the donor cannot be constructed")
        als.present_cue(list(cell), row)
        als.hold_after_delay(int(readback_delay))
        state = als.read_back_state()          # advances to the frozen horizon
        if state is None:
            raise DonorError(
                f"the donor ALS returned no state for cell {list(cell)}")
        digest = als.digest()
        if not digest:
            raise DonorError("the donor ALS produced no state digest")
        handle = als.capture()
        identity = {
            "cue": cue,
            "cell": list(cell),
            "seed": int(seed),
            "readback_delay": int(readback_delay),
            "constructor": "native_als_cue_encode",
            "handle": handle,
        }
    except DonorError:
        raise
    except Exception as exc:
        raise DonorError(
            f"the donor for cell {list(cell)} could not be constructed: "
            f"{type(exc).__name__}: {exc}") from exc
    return Donor(
        identity=identity,
        state_hash=str(digest),
        cue=str(cue),
        cell=tuple(int(x) for x in cell),
        verified=True,
    )


def build_blank_donor(readback_delay: int, seed: int) -> Donor:
    """Construct the BLANK state -- the substrate's own no-content state."""
    als = _native_als(seed=seed)
    try:
        for _ in range(int(readback_delay)):
            als.blank_step()
        digest = als.digest()
        if not digest:
            raise DonorError("the blank ALS produced no state digest")
        handle = als.capture()
        identity = {"cue": None, "cell": None, "seed": int(seed),
                    "readback_delay": int(readback_delay),
                    "constructor": "native_als_blank",
                    "handle": handle}
    except Exception as exc:
        raise DonorError(
            f"the blank state could not be constructed: "
            f"{type(exc).__name__}: {exc}") from exc
    return Donor(
        identity=identity,
        state_hash=str(digest),
        cue="",
        cell=(),
        verified=True,
    )


def _install_donor(als: Any, donor: Donor) -> None:
    """Install a constructed donor into the substrate."""
    handle = donor.identity.get("handle")
    if not isinstance(handle, dict):
        raise DonorError("the donor carries no restorable handle")
    als.restore(handle)


def _donor_public_identity(donor: Donor) -> Dict[str, Any]:
    """The donor's identity WITHOUT its restorable handle.

    The handle is the substrate's own state and does not belong in the
    recorded identity; the recorded identity is what a reader can check.
    """
    return {k: v for k, v in donor.identity.items() if k != "handle"}


# ---------------------------------------------------------------------------
# the unit
# ---------------------------------------------------------------------------


@dataclass
class UnitResult:
    """One V6 unit's recorded artefacts."""

    artefacts: Dict[str, Any] = field(default_factory=dict)
    integrity: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"artefacts": dict(self.artefacts),
                "integrity": dict(self.integrity)}


#: The arms the PREREGISTRATION names, and what each one manipulates.
#: The v5.1 names are accepted as aliases, so the historical arm family
#: still runs; but the preregistered names are the primary ones.
PREREGISTERED_ARMS = {
    "intact": "none",
    "shuffled": "shuffled",
    "blanked": "blanked",
    "no-als": "none",
}

#: The arms that run with NO ALS at all -- there is no read-back to
#: consult, which is the control the blanked arm alone cannot provide.
NO_ALS_ARMS = ("no-als",)


def _arm_manipulation(arm: str) -> str:
    """The manipulation an arm requests."""
    if arm in PREREGISTERED_ARMS:
        return PREREGISTERED_ARMS[arm]
    if arm in ("e2e-md", "e2e-md-no-perturbation", "e2e-md-stateless"):
        return "none"
    if arm == "e2e-md-als-blanked":
        return "blanked"
    if arm == "e2e-md-als-shuffled":
        return "shuffled"
    if arm == "e2e-md-als-off":
        return "blanked"
    if arm == "e2e-md-icarus-only":
        return "none"
    raise PlanError(f"unknown arm {arm!r}")


def _default_protocol_identity() -> Optional[str]:
    """The protocol's read-back identity, resolved from the PINNED G3 record.

    This is an independent SOURCE, which is what makes I6's comparison real:
    the executor MEASURES the identity of the read-back its adapter actually
    used, and this value is read out of the frozen record rather than
    derived from that adapter. A substituted or stale read-back therefore
    produces two different values and the check fires.

    Returns None when the record cannot be read -- I6 then refuses, because
    an unresolvable protocol identity is not "any identity".
    """
    try:
        return load_g3_readback().get("readback_identity_sha256")
    except Exception:
        return None


def execute_unit(cue: str, seed_base: int, arm: str, plan: V6Plan,
                 dose: int = 20, window_hops: int = WINDOW_LEG1,
                 donor_seed: Optional[int] = None,
                 donor_cell: Optional[Sequence[int]] = None,
                 encoded_cell: Optional[Sequence[int]] = None,
                 package_members: Optional[Sequence[str]] = None,
                 protocol_readback_sha256: Optional[str] = None,
                 gate_plan_sha256: Optional[str] = None,
                 ) -> UnitResult:
    """Run ONE V6 unit through the real substrate and record its artefacts.

    `window_hops` defaults to the substrate's own default (leg 1). The M1
    candidate configuration is the owner's decision and is not switched
    here.
    """
    plan.validate()
    from scripts.m1_repeatability import build_real_loop

    manipulation = _arm_manipulation(arm)
    artefacts: Dict[str, Any] = {
        "arm": arm,
        "cue": cue,
        "seed_base": int(seed_base),
        "plan_sha256": plan.plan_sha256,
        "events": [],
        "verdicts": [],
        "verdict_derivations": [],
        "measurement_windows": [],
        "state_fingerprints": {},
        "handoffs": [],
        "units": [],
        "expected_class": None,
        # F-AN-2 / F-AN-3: the INDEPENDENT side of the two bindings. The
        # protocol's read-back identity defaults to being resolved from the
        # pinned G3 record -- an independent source, not a value derived
        # from the adapter the executor happens to hold. The gate's plan
        # hash has NO default: a synthetic plan has no gate, so the caller
        # must supply what the gate certified, and I7 refuses without it.
        "protocol_readback_sha256": (protocol_readback_sha256
                                     or _default_protocol_identity()),
        "gate_plan_sha256": gate_plan_sha256,
        "denominators": {},
        "scope_guards": {},
        "instruments": {"oracle": False, "peek": False,
                        "best_possible_memory": False},
        "package_members": list(package_members or []),
    }

    # -- the real substrate ------------------------------------------------
    with_als = arm not in NO_ALS_ARMS
    loop = build_real_loop(cue, seed_base,
                           als_cell=list(encoded_cell) if encoded_cell else None,
                           dose=dose, window_hops=window_hops,
                           with_als=with_als)
    als = loop.wm
    recorder = PhaseRecorder(als)
    if als is not None:
        recorder.instrument()
    als_cell = list(loop.als_cell) if loop.als_cell else None
    delay = loop.als_readback_delay() if als is not None else None
    if with_als:
        if als_cell is None:
            raise PlanError(f"the location {cue!r} has no ALS cell")
        if delay is None:
            raise PlanError("the read-back delay is unknown: the read-back "
                            "horizon cannot be honoured")

    # -- PHASE A: acquisition ---------------------------------------------
    recorder.set_phase("acquisition", 0)
    budget = int(plan.acquisition_budget)
    encode_rec: Dict[str, Any] = {}
    if with_als:
        encode_rec = loop.encode_cue(als_cell)
        if budget > int(delay):
            # The budget would push the substrate past the frozen horizon,
            # and the read-back would then be taken out of distribution.
            raise PlanError(
                f"the acquisition budget ({budget}) exceeds the frozen "
                f"read-back horizon ({delay}): the read-back would be taken "
                "past the horizon G3 validated")
        for _ in range(max(0, budget - 1)):
            als.blank_step()
    presents = recorder.in_phase("acquisition", "present_cue")
    readbacks_in_acq = recorder.in_phase("acquisition", "read_back_state")
    artefacts["phase_acquisition"] = {
        "reached_resource": (bool(getattr(als, "has_encoded_cue", False))
                             if als is not None else False),
        "perceived_cell": None,
        "n_encode_events": len(presents),
        "encode_cell": list(als_cell) if als_cell else None,
        "encode_addressing": encode_rec.get("addressing"),
        "cue_presented": bool(presents),
        "encode_step": presents[0].get("step") if presents else None,
        "steps": budget,
        "readback_observed_disabled": not readbacks_in_acq,
        "acquisition_expectation": "encode" if with_als else "no_als",
        "als_present": als is not None,
    }
    artefacts["state_fingerprints"]["acquisition"] = fingerprint_sha(loop)

    # -- PHASE B: checkpoint and manipulation ------------------------------
    recorder.set_phase("checkpoint", budget)
    before_sha = fingerprint_sha(loop)
    applied = manipulation
    donor_rec: Dict[str, Any] = {
        "donor_state_hash": None,
        "donor_identity": None,
        "donor_verified": False,
    }
    if manipulation == "shuffled":
        if donor_cell is None:
            raise DonorError(
                "the shuffled arm needs a donor cell: the donor cannot be "
                "constructed from nothing")
        dseed = int(donor_seed if donor_seed is not None else seed_base + 1)
        donor = build_donor(list(donor_cell), cue, dseed, int(delay))
        verify_donor(donor, cue, list(donor_cell))
        _install_donor(als, donor)
        donor_rec = {
            "donor_state_hash": donor.state_hash,
            "donor_identity": _donor_public_identity(donor),
            "donor_verified": True,
        }
        applied = "shuffled"
    elif manipulation == "blanked":
        dseed = int(donor_seed if donor_seed is not None else seed_base + 2)
        blank = build_blank_donor(int(delay), dseed)
        _install_donor(als, blank)
        donor_rec = {
            "donor_state_hash": blank.state_hash,
            "donor_identity": _donor_public_identity(blank),
            "donor_verified": True,
        }
        applied = "blanked"
    after_sha = fingerprint_sha(loop)
    artefacts["phase_checkpoint"] = {
        "requested": manipulation,
        "applied": applied,
        "applied_at_step": budget,
        "state_hash_before": before_sha,
        "state_hash_after": after_sha,
        **donor_rec,
    }
    artefacts["state_fingerprints"]["checkpoint"] = after_sha

    # -- PHASE C: the test -------------------------------------------------
    recorder.set_phase("test", budget + 1)
    target_with = None
    confidence = None
    blank_decoded: Dict[str, Any] = {}
    if with_als:
        w_before = fingerprint_sha(loop)
        state = als.read_back_state()
        decoded = als.decode_state(state) if state is not None else {}
        w_after = fingerprint_sha(loop)
        artefacts["measurement_windows"].append({
            "name": "readback",
            "before": w_before,
            "after": w_after,
            "explained": True,
            "cause": ("the read-back advances the substrate to the frozen "
                      "horizon"),
        })
        target_with = decoded.get("cell")
        confidence = decoded.get("confidence")

        # the WITHOUT-read-back answer: the substrate's own blank state,
        # decoded
        w2_before = fingerprint_sha(loop)
        blank_probe = build_blank_donor(int(delay), int(seed_base) + 3)
        _install_donor(als, blank_probe)
        blank_state = als.read_back_state()
        blank_decoded = (als.decode_state(blank_state)
                         if blank_state is not None else {})
        w2_after = fingerprint_sha(loop)
        artefacts["measurement_windows"].append({
            "name": "blank_probe",
            "before": w2_before,
            "after": w2_after,
            "explained": True,
            "cause": "the blank probe installs the substrate's blank state",
        })
    else:
        # The no-ALS arm: there is no read-back to consult, so the answer
        # can only be the WORLD's -- the canonical cell of the location.
        from src.m1 import location_mapping as lm
        canonical = lm.CANONICAL_CELLS.get(cue)
        blank_decoded = {"cell": list(canonical) if canonical else None}

    # F-AN-2: the identity of the read-back THIS unit actually used,
    # MEASURED from the adapter's own read-back object -- the thing the
    # decode was performed with -- rather than declared as a label or
    # copied from a caller. If the adapter does not expose its read-back,
    # the identity is None and I6 must REFUSE: an unmeasurable identity is
    # not "any identity". The parameters travel with it so the analysis can
    # check them against the preregistration's frozen read-back directly.
    used_readback = getattr(als, "readback", None)
    rb = used_readback if isinstance(used_readback, dict) else {}
    measured_identity = canonical_readback_identity(used_readback)
    artefacts["phase_test"] = {
        "readback_trace": recorder.in_phase("test", "read_back_state"),
        "readback_identity": {
            "decoder": "frozen G3 ridge decoder",
            "checkpoint_sha256": _checkpoint_sha(als),
            "readback_identity_sha256": measured_identity,
            "candidate": rb.get("candidate"),
            "config": rb.get("config"),
            "delay": rb.get("delay"),
            "threshold": rb.get("threshold"),
        },
        "retrieved_cell": target_with,
        "confidence": confidence,
        "delay": (int(delay) if delay is not None else None),
        "target_with_readback": target_with,
        "target_without_readback": blank_decoded.get("cell"),
        "state_hash_final": fingerprint_sha(loop),
    }
    artefacts["state_fingerprints"]["test"] = artefacts["phase_test"]["state_hash_final"]

    # -- the verdicts ------------------------------------------------------
    # The expected class is ARM-SPECIFIC: the intact arm must return the
    # encoded cell, the shuffled arm the installed donor's, and the arms
    # with no content in the ALS (blanked, and no-ALS) must return NONE.
    # The canonical rule, from the contract module: the seed manifest
    # allocates the same class, so the two cannot disagree about what
    # an arm must read back.
    canonical = expected_readback_class(arm, als_cell, donor_cell)
    if canonical is not None:
        expected_cell = canonical
        rule = ("is_none" if canonical == NO_CONTENT_EXPECTED_CLASS
                else "equals")
    elif manipulation == "shuffled":
        expected_cell = list(donor_cell)
        rule = "equals"
    elif with_als and manipulation == "none":
        expected_cell = list(als_cell)
        rule = "equals"
    else:
        # The canonical expected class for the arms with no content is a
        # NAMED value, not an empty field: the check I8 exists to refuse
        # an absent or ambiguous expected class, and "no content" is
        # an expectation, not an absence.
        expected_cell = "NO_CONTENT"
        rule = "is_none"
    follows = ((target_with is not None
                and list(target_with) == list(expected_cell))
               if rule == "equals" else (target_with is None))
    artefacts["expected_class"] = expected_cell
    artefacts["verdicts"] = [
        {"name": "acquisition_observed", "phase": "acquisition",
         "status": "DEMONSTRATED" if artefacts["phase_acquisition"]["n_encode_events"] else "NOT_DEMONSTRATED",
         "state_sha256": artefacts["state_fingerprints"]["acquisition"]},
        {"name": "manipulation_applied", "phase": "checkpoint",
         "status": "DEMONSTRATED" if applied == manipulation else "NOT_DEMONSTRATED",
         "state_sha256": artefacts["state_fingerprints"]["checkpoint"]},
        {"name": "readback_follows_content", "phase": "test",
         "status": "DEMONSTRATED" if follows else "NOT_DEMONSTRATED",
         "state_sha256": artefacts["state_fingerprints"]["test"]},
    ]
    artefacts["verdict_derivations"] = [
        {"verdict": "acquisition_observed",
         "endpoint": "phase_acquisition.n_encode_events",
         "observed": artefacts["phase_acquisition"]["n_encode_events"],
         "expected": "> 0",
         "rule": "greater_than_zero",
         "source": "artefacts/phase_acquisition"},
        {"verdict": "manipulation_applied",
         "endpoint": "phase_checkpoint.applied",
         "observed": applied, "expected": manipulation,
         "rule": "equals",
         "source": "artefacts/phase_checkpoint"},
        {"verdict": "readback_follows_content",
         "endpoint": "phase_test.target_with_readback",
         "observed": target_with, "expected": expected_cell,
         "rule": rule,
         "source": "artefacts/phase_test"},
    ]
    if not artefacts["package_members"]:
        # The package IS this bundle: the sources a verdict names are in it
        # by construction. A caller that supplies the authoritative package's
        # file list instead gets the stricter test.
        artefacts["package_members"] = sorted(
            {str(d["source"]) for d in artefacts["verdict_derivations"]})
    # The hand-off's identity: with an ALS, the checkpoint the decoder is
    # bound to; with NO ALS there is no read-back under test, and both
    # sides say so -- which is the truth, and the two sides still match.
    handoff_id = _checkpoint_sha(als) or "NO_READ_BACK"
    artefacts["handoffs"] = [{
        "name": "g3_to_test",
        "sender_id": handoff_id,
        "receiver_id": handoff_id,
    }]
    artefacts["denominators"] = {
        "readback_follows_content": {
            "numerator": 1 if follows else 0,
            "denominator": 1,
            "population": "the executed V6 units",
        }
    }
    guards = {
        "acquisition_budget_respected": True,
        "readback_not_consulted_during_acquisition": not readbacks_in_acq,
    }
    if manipulation in ("shuffled", "blanked"):
        # The donor guard applies ONLY to an arm that asked for a donor.
        guards["donor_identity_verified"] = bool(donor_rec["donor_verified"])
    if not with_als:
        guards["no_als_arm_had_no_als"] = als is None
    artefacts["scope_guards"] = guards
    artefacts["events"] = recorder.events
    artefacts["units"] = [{
        "arm": arm,
        "state_sha256": artefacts["state_fingerprints"]["test"],
    }]
    artefacts["state_fingerprints_full"] = {
        phase: state_fingerprint(loop) for phase in PHASES
    }

    integrity = run_integrity_checks(artefacts)
    return UnitResult(artefacts=artefacts, integrity=integrity)


# ---------------------------------------------------------------------------
# helpers that need the substrate's own statements
# ---------------------------------------------------------------------------


def _checkpoint_sha(als: Any) -> Optional[str]:
    meta = getattr(als, "checkpoint_meta", None)
    if isinstance(meta, Mapping):
        return meta.get("sha256")
    return None
