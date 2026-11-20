"""The M1 verifier contract: state ownership, reuse, acquisition and
measurement isolation.

WHY THIS EXISTS
---------------
A capability verifier is not a passive observer. It runs an *arrangement* --
setup steps that can change the substrate -- and then measures. When two
verifiers both arrange the same state, the second arrangement silently
MODIFIES the experimental condition between the two measurements, and the
verdicts are then taken on different substrates. That happened here: the
coordination verifier re-acquired an association the learning verifier had
already registered, and the redundant acquisition (a) broke the comparison
between the two verdicts and (b) was the sole cause of two apparent
stability failures at the higher dose. The verifier had become an
additional experimental intervention.

This module makes that impossible to do by accident. It states the contract
explicitly and enforces it, so that a verifier's interaction with the
system it measures is declared, bounded and recorded.

THE CONTRACT (five rules)
--------------------------
R1  STATE OWNERSHIP. Every capability declares the state it PRODUCES
    (``owns``) and the state it REQUIRES to measure (``requires``). A
    capability that consumes state it does not own must not create it.

R2  REUSE WHEN PRESENT, ACQUIRE ONLY WHEN ABSENT. A capability resolves
    each required state through a handler: first a PROBE (is it there?),
    and only if it is absent, and only if the contract permits acquisition
    (``may_acquire``), an ACQUISITION. The decision is made by the
    enforcer, not hidden inside a closure, so it is inspectable.

R3  THE BRANCH IS RECORDED, NOT ASSUMED. Every resolution records which
    branch was taken -- ``reused``, ``acquired``, or
    ``absent_not_acquirable`` -- together with the probe's own result.

R4  MEASUREMENT ISOLATION. The experimental state must not change between
    the start and the end of a measurement except through a DECLARED
    transition (an acquisition, or a checkpoint restore). The state is
    fingerprinted before and after each measurement; an unexplained change
    is a recorded violation, not a silent one.

R5  THE VERDICT IS TIED TO A STATE IDENTITY. Every capability's evidence
    carries the fingerprint of the substrate state it was measured against,
    so a reader can establish WHICH substrate state each verdict belongs
    to.

WHAT THE FINGERPRINT COVERS
---------------------------
The substrate's own WEIGHT hash, its ASSOCIATION registry and its LEARNING
configuration -- the experimental condition. It deliberately does NOT cover
runtime bookkeeping (trial counters, body state), because a read-only probe
advances those and including them would make the isolation detector fire on
every measurement. The fingerprint is therefore exactly the state an
acquisition is supposed to change, which is what the contract is about.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

#: The status that means "never exercised". Spelled here rather than
#: imported, so the contract module does not depend on the loop module:
#: the loop is the thing the contract governs.
NOT_EVALUATED = "NOT EVALUATED"

__all__ = [
    "CapabilityContract",
    "wilson_interval",
    "end_to_end_view",
    "StateHandler",
    "ContractLedger",
    "ContractEnforcer",
    "association_present",
    "association_handler",
    "m1_contracts",
    "substrate_state_fingerprint",
]


# ---------------------------------------------------------------------------
# the contract itself
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapabilityContract:
    """What one capability owns, requires, and is permitted to create.

    ``owns``     -- the state keys this capability produces.
    ``establishes`` -- the state keys this capability must CREATE if they
                    are absent (the state it owns). An owner establishes;
                    it does not merely consume.
    ``requires`` -- the state keys this capability needs in order to
                    measure, and which it did NOT produce.
    ``may_acquire`` -- whether this capability is permitted to CREATE a
                    required state that is absent. A consumer that is not
                    permitted to acquire can only ever REUSE: if the state
                    is missing, the capability is NOT EVALUATED.
    """

    capability: str
    owns: Tuple[str, ...] = ()
    establishes: Tuple[str, ...] = ()
    requires: Tuple[str, ...] = ()
    may_acquire: bool = False

    @property
    def needed(self) -> Tuple[str, ...]:
        """Every state key this capability must resolve, in a stable order."""
        seen: List[str] = []
        for key in list(self.establishes) + list(self.requires):
            if key not in seen:
                seen.append(key)
        return tuple(seen)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "capability": self.capability,
            "owns": list(self.owns),
            "establishes": list(self.establishes),
            "requires": list(self.requires),
            "may_acquire": self.may_acquire,
        }


@dataclass
class StateHandler:
    """How one piece of state is probed for and, if permitted, created.

    ``probe``    -- "is this state present?" -- a FACT, measured read-only.
    ``acquire``  -- "make this state present" -- called by the enforcer
                    ONLY when the state is absent AND the capability's
                    contract permits acquisition.
    ``association_ids`` -- the substrate's CURRENT association ids for this
                    state, when the state is IDENTIFIED BY an association.
    ``identified_by_association_id`` -- whether presence means "the
                    substrate holds an association THIS RUN established".
    """

    key: str
    probe: Callable[[Any], bool]
    acquire: Optional[Callable[[Any], Dict[str, Any]]] = None
    probe_name: str = "probe"
    association_ids: Optional[Callable[[Any], List[str]]] = None
    identified_by_association_id: bool = False


# ---------------------------------------------------------------------------
# the ledger
# ---------------------------------------------------------------------------


class ContractLedger:
    """The append-only record of what the verifiers did to the substrate.

    Every acquisition, every state resolution, every measurement bracket and
    every violation is recorded here. Nothing is overwritten: a second
    acquisition of the same object must not hide the first.
    """

    def __init__(self) -> None:
        self.resolutions: List[Dict[str, Any]] = []
        self.measurements: List[Dict[str, Any]] = []
        self.acquisitions: List[Dict[str, Any]] = []
        self.transitions: List[Dict[str, Any]] = []
        self.violations: List[Dict[str, Any]] = []

    def record_violation(self, kind: str, capability: Optional[str],
                         **detail: Any) -> Dict[str, Any]:
        entry = {"kind": kind, "capability": capability, "detail": detail}
        self.violations.append(entry)
        return entry

    def as_dict(self) -> Dict[str, Any]:
        return {
            "resolutions": list(self.resolutions),
            "measurements": list(self.measurements),
            "acquisitions": list(self.acquisitions),
            "transitions": list(self.transitions),
            "violations": list(self.violations),
            "violation_count": len(self.violations),
        }


# ---------------------------------------------------------------------------
# the state fingerprint
# ---------------------------------------------------------------------------


def _weight_hash(matrix: Any) -> Optional[str]:
    """The SUBSTRATE's own weight hash, from the substrate's own module.

    A restated hash function would be a second implementation that drifts
    from the one the substrate uses for its own integrity checks.
    """
    try:
        from fly.training import weight_matrix_hash
    except Exception:
        return None
    try:
        return weight_matrix_hash(matrix)
    except Exception:
        return None


def _substrate_of(adapter: Any) -> Any:
    for attr in ("_substrate", "substrate"):
        obj = getattr(adapter, attr, None)
        if obj is not None:
            return obj
    return None


def substrate_state_fingerprint(loop: Any) -> Dict[str, Any]:
    """A stable identity for the substrate state a verdict is measured against.

    Covers the experimental condition only: the substrate's own weight hash,
    its association registry and its learning configuration. See the module
    docstring for why runtime bookkeeping is excluded.
    """
    am = getattr(loop, "am", None)
    sub = _substrate_of(am) if am is not None else None
    if sub is None and am is not None and hasattr(am, "_load"):
        # The substrate has not been loaded yet. Loading it here would be a
        # SIDE EFFECT of taking a fingerprint, so the state is reported as
        # "not loaded" instead -- which is the truth: there is no substrate
        # state to fingerprint yet.
        return {"state_sha256": None,
                "domains": {"substrate": "not_loaded"}}
    if sub is not None:
        matrix = getattr(sub, "matrix", None)
        weight_sha = _weight_hash(matrix) if matrix is not None else None
        associations = getattr(sub, "associations", None) or {}
        learning = getattr(sub, "learning", None)
        try:
            learning_cfg = learning.to_dict() if learning is not None else None
        except Exception:
            learning_cfg = None
        registry = {
            str(aid): {
                "cue": list(rec.get("cue") or []),
                "footprint_sha256": rec.get("footprint_sha256"),
                "n_trials": rec.get("n_trials"),
            }
            for aid, rec in sorted(associations.items())
        }
        payload = {
            "weight_sha256": weight_sha,
            "associations": registry,
            "learning": learning_cfg,
        }
        sha = hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        return {"state_sha256": sha, "domains": payload}

    # Fallback for an adapter without a substrate handle (e.g. the synthetic
    # double): hash whatever the adapter's own snapshot returns.
    try:
        snap = am.snapshot() if am is not None else None
    except Exception:
        snap = None
    payload = {"snapshot": snap}
    sha = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    return {"state_sha256": sha, "domains": payload}


# ---------------------------------------------------------------------------
# the enforcer
# ---------------------------------------------------------------------------


class ContractEnforcer:
    """Enforces the contract and records what it observed."""

    def __init__(self, loop: Any, contracts: Sequence[CapabilityContract],
                 ledger: Optional[ContractLedger] = None,
                 fingerprint: Optional[Callable[[Any], Dict[str, Any]]] = None) -> None:
        self.loop = loop
        self.contracts = {c.capability: c for c in contracts}
        self.ledger = ledger if ledger is not None else ContractLedger()
        self.fingerprint = fingerprint or substrate_state_fingerprint
        self._active: Optional[str] = None
        self._before: Optional[Dict[str, Any]] = None
        self._acq_at_start = 0
        self._trans_at_start = 0
        self._instrumented = False
        #: True while the enforcer is performing a contract acquisition, so
        #: the adapter instrumentation does not record it a second time.
        self._acquiring = False

    # -- R1 ---------------------------------------------------------------

    def established_ids(self) -> List[str]:
        """The association ids THIS RUN established, from the ledger.

        An association that was already in the substrate when the run
        started (an innate one) is NOT in this set: the state belongs to
        the run that created it.
        """
        seen: List[str] = []
        for a in self.ledger.acquisitions:
            aid = a.get("id")
            if aid and aid not in seen:
                seen.append(aid)
        return seen

    def contract_of(self, capability: str) -> CapabilityContract:
        c = self.contracts.get(capability)
        if c is None:
            self.ledger.record_violation("capability_without_contract", capability)
            return CapabilityContract(capability)
        return c

    # -- R2, R3 -----------------------------------------------------------

    def resolve(self, capability: str,
                handlers: Sequence[StateHandler]) -> Dict[str, Any]:
        """Resolve every state the capability requires.

        Each required key is PROBED first. If it is present the state is
        REUSED and the substrate is not touched. If it is absent the state
        is ACQUIRED only if the capability's contract permits it; otherwise
        the capability is NOT EVALUATED and the reason is recorded.
        """
        contract = self.contract_of(capability)
        by_key = {h.key: h for h in handlers}
        resolutions: List[Dict[str, Any]] = []
        for key in contract.needed:
            handler = by_key.get(key)
            if handler is None:
                self.ledger.record_violation("required_state_unhandled",
                                             capability, state_key=key)
                resolutions.append({"key": key, "present": False,
                                    "action": "unhandled", "probe": None,
                                    "detail": {}})
                continue
            present = False
            probe_error = None
            try:
                present = bool(handler.probe(self.loop))
            except Exception as exc:  # a probe that cannot be driven is a fact
                probe_error = f"{type(exc).__name__}: {exc}"
            detail: Dict[str, Any] = {}
            if handler.identified_by_association_id:
                # PRESENCE IS NOT OWNERSHIP. The characterized substrate
                # ships with INNATE associations for the location cues, so
                # "the substrate holds an association for this cue" is
                # true from the start and cannot mean "the state this
                # capability owns exists". The owned state is the
                # association THIS RUN established, identified by its id:
                # it is present only if the substrate still holds an
                # association whose id is in the run's established set.
                current = set()
                if handler.association_ids is not None:
                    try:
                        current = set(handler.association_ids(self.loop) or [])
                    except Exception as exc:
                        probe_error = probe_error or f"{type(exc).__name__}: {exc}"
                established = set(self.established_ids())
                detail["association_ids_now"] = sorted(current)
                detail["established_ids"] = sorted(established)
                present = bool(current & established)
            if probe_error:
                self.ledger.record_violation("state_probe_failed", capability,
                                             state_key=key, error=probe_error)
            if present:
                action = "reused"
            elif not contract.may_acquire:
                action = "absent_not_acquirable"
                self.ledger.record_violation("required_state_absent",
                                             capability, state_key=key,
                                             may_acquire=False)
            elif handler.acquire is None:
                action = "absent_not_acquirable"
                self.ledger.record_violation("required_state_absent",
                                             capability, state_key=key,
                                             may_acquire=True,
                                             reason="no_acquisition_handler")
            else:
                action = "acquired"
                self._acquiring = True
                try:
                    acquired = dict(handler.acquire(self.loop) or {})
                finally:
                    self._acquiring = False
                # MERGE, do not replace: the detail already carries the
                # association ids the substrate held and the ids the run
                # had established, and those are the evidence for the
                # ownership rule. The acquisition record is added to them.
                detail.update(acquired)
                # The enforcer records the acquisition IT performed. The
                # state a capability owns is the state the CONTRACT
                # established, so this must not depend on the adapter
                # instrumentation being installed.
                self.ledger.acquisitions.append({
                    "api": "contract_resolver",
                    "capability": capability,
                    "id": detail.get("id"),
                    "n_edges": detail.get("n_edges"),
                })
            entry = {
                "key": key,
                "present": present,
                "action": action,
                "probe": handler.probe_name,
                "detail": detail,
            }
            if probe_error:
                entry["probe_error"] = probe_error
            resolutions.append(entry)
            self.ledger.resolutions.append({
                "capability": capability, **entry,
            })
        unresolved = [r["key"] for r in resolutions
                      if r["action"] in ("absent_not_acquirable", "unhandled")]
        return {
            "capability": capability,
            "resolutions": resolutions,
            "all_present": all(r["present"] for r in resolutions),
            "unresolved": unresolved,
            "evaluated": not unresolved,
        }

    # -- R4, R5 -----------------------------------------------------------

    def begin_measurement(self, capability: str) -> Dict[str, Any]:
        """Open the measurement window and fingerprint the state."""
        self._active = capability
        self._before = self.fingerprint(self.loop)
        self._acq_at_start = len(self.ledger.acquisitions)
        self._trans_at_start = len(self.ledger.transitions)
        return {"state_sha256": self._before.get("state_sha256")}

    def end_measurement(self, capability: str) -> Dict[str, Any]:
        """Close the window: was the state changed without a declaration?"""
        after = self.fingerprint(self.loop)
        before_sha = (self._before or {}).get("state_sha256")
        after_sha = after.get("state_sha256")
        n_acq = len(self.ledger.acquisitions) - self._acq_at_start
        n_trans = len(self.ledger.transitions) - self._trans_at_start
        changed = before_sha != after_sha
        explained = (n_acq > 0) or (n_trans > 0)
        rec = {
            "capability": capability,
            "state_sha256_before": before_sha,
            "state_sha256_after": after_sha,
            "state_changed": changed,
            "acquisitions_during": n_acq,
            "transitions_during": n_trans,
            "change_explained": explained,
        }
        if changed and not explained:
            self.ledger.record_violation("measurement_isolation", capability,
                                         state_sha256_before=before_sha,
                                         state_sha256_after=after_sha)
            rec["violation"] = "measurement_isolation"
        self.ledger.measurements.append(rec)
        self._active = None
        self._before = None
        return rec

    def declare_transition(self, kind: str, detail: Optional[Dict[str, Any]] = None) -> None:
        """Record a declared state transition (e.g. a checkpoint restore)."""
        self.ledger.transitions.append({
            "kind": kind,
            "capability": self._active,
            "detail": dict(detail or {}),
        })

    # -- instrumentation --------------------------------------------------

    def instrument(self, am: Any) -> None:
        """Record every acquisition and every restore the adapter performs.

        The wrapper is additive and tolerant: it wraps whatever is already
        there, so it composes with the harness's own mechanism
        instrumentation instead of replacing it.
        """
        if am is None or self._instrumented:
            return

        ledger = self.ledger
        enforcer = self

        raw_acquire = getattr(am, "acquire", None)
        if raw_acquire is not None and not getattr(raw_acquire, "_contract_wrapped", False):
            def acquire(*args: Any, **kwargs: Any) -> Any:
                out = raw_acquire(*args, **kwargs)
                if not enforcer._acquiring:
                    # An acquisition the CONTRACT did not make -- e.g. one a
                    # legacy arrangement performed. It is recorded so that
                    # the state it created is visible, and it is recorded
                    # with the capability that was running.
                    ledger.acquisitions.append({
                        "api": "acquire",
                        "capability": enforcer._active,
                        "id": (out or {}).get("id") if isinstance(out, dict) else None,
                        "n_edges": (out or {}).get("n_edges") if isinstance(out, dict) else None,
                    })
                return out
            acquire._contract_wrapped = True  # type: ignore[attr-defined]
            am.acquire = acquire

        raw_acq_loc = getattr(am, "acquire_location", None)
        if raw_acq_loc is not None and not getattr(raw_acq_loc, "_contract_wrapped", False):
            def acquire_location(*args: Any, **kwargs: Any) -> Any:
                out = raw_acq_loc(*args, **kwargs)
                if not enforcer._acquiring:
                    ledger.acquisitions.append({
                        "api": "acquire_location",
                        "capability": enforcer._active,
                        "id": (out or {}).get("id") if isinstance(out, dict) else None,
                        "n_edges": (out or {}).get("n_edges") if isinstance(out, dict) else None,
                    })
                return out
            acquire_location._contract_wrapped = True  # type: ignore[attr-defined]
            am.acquire_location = acquire_location

        raw_restore = getattr(am, "restore", None)
        if raw_restore is not None and not getattr(raw_restore, "_contract_wrapped", False):
            def restore(*args: Any, **kwargs: Any) -> Any:
                out = raw_restore(*args, **kwargs)
                enforcer.declare_transition("restore")
                return out
            restore._contract_wrapped = True  # type: ignore[attr-defined]
            am.restore = restore

        self._instrumented = True

    # -- the evidence -----------------------------------------------------

    def evidence(self) -> Dict[str, Any]:
        out = self.ledger.as_dict()
        out["contracts"] = {k: v.as_dict() for k, v in self.contracts.items()}
        out["isolation_clean"] = not any(
            v["kind"] == "measurement_isolation" for v in self.ledger.violations)
        return out


# ---------------------------------------------------------------------------
# the two views of a run: capability-level evaluability and end-to-end
# task success
# ---------------------------------------------------------------------------


def wilson_interval(k: int, n: int,
                    z: float = 1.959963984540054) -> List[Optional[float]]:
    """A Wilson score interval on a success proportion.

    One implementation, shared: a second copy would drift from the first and
    the two intervals would disagree about the same data.
    """
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = (z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)) / d
    return [max(0.0, centre - half), min(1.0, centre + half)]


def end_to_end_view(runs: Sequence[Dict[str, Any]],
                    capabilities: Sequence[str]) -> Dict[str, Any]:
    """The END-TO-END view of a set of runs.

    The capability-level view lets a capability whose prerequisite was
    ABSENT leave the denominator -- that is right for DIAGNOSTIC reporting
    ("this capability was never exercised here"), and it is WRONG for an
    acceptance metric: a system must not be able to look more capable
    because difficult cases were excluded. So BOTH views are preserved.

    A run is an end-to-end success only if EVERY capability was
    DEMONSTRATED in it. A run whose prerequisite was missing (NOT
    EVALUATED), or that never reached a capability, or that raised, stays
    in the denominator and does NOT count as a success.
    """
    out: Dict[str, Any] = {
        "runs": 0,
        "all_capabilities_demonstrated": 0,
        "runs_with_a_missing_prerequisite": 0,
        "runs_that_raised": 0,
        "statuses": [],
        "definition": (
            "A run is an end-to-end success only if every capability in "
            f"{list(capabilities)} was DEMONSTRATED in it. A run whose "
            "prerequisite was absent (NOT EVALUATED) or that never reached "
            "a capability stays in the denominator and is NOT a success. "
            "This view exists so that the capability-level view's "
            "evaluability rule cannot make a system look more capable by "
            "excluding difficult cases."),
    }
    for r in runs:
        statuses = dict(r.get("capability_status") or {})
        err = r.get("error")
        if not statuses and not err:
            # A run that produced no status at all is not a measurement.
            continue
        out["runs"] += 1
        if err:
            out["runs_that_raised"] += 1
        if NOT_EVALUATED in statuses.values():
            out["runs_with_a_missing_prerequisite"] += 1
        ok = all(statuses.get(c) == "DEMONSTRATED" for c in capabilities)
        out["statuses"].append("DEMONSTRATED" if ok else "NOT_DEMONSTRATED")
        if ok:
            out["all_capabilities_demonstrated"] += 1
    k, n = out["all_capabilities_demonstrated"], out["runs"]
    out["success_rate"] = (k / n) if n else None
    out["wilson_95"] = wilson_interval(k, n)
    out["all_demonstrated"] = (n > 0 and k == n)
    return out


# ---------------------------------------------------------------------------
# the standard M1 contracts and handlers
# ---------------------------------------------------------------------------


def m1_contracts(cue: str) -> Tuple[CapabilityContract, ...]:
    """The canonical M1 capability contracts for one cue.

    The Icarus association is OWNED by ``learning_and_adaptation``. The
    continuity and coordination capabilities REQUIRE it -- they measure what
    the learned state does, they do not create it. Neither may acquire.
    """
    assoc = f"icarus_association:{cue}"
    return (
        CapabilityContract("memory_across_tasks", owns=("als_memory",)),
        CapabilityContract("multi_step_reasoning"),
        CapabilityContract("goal_directed_planning"),
        CapabilityContract("learning_and_adaptation", owns=(assoc,),
                           establishes=(assoc,), may_acquire=True),
        CapabilityContract("continuity_and_recovery", requires=(assoc,)),
        CapabilityContract("coordination", requires=(assoc,)),
    )


def association_present(am: Any, cue: str) -> bool:
    """Does the substrate ALREADY carry an association for this cue?

    Measured through the adapter's own read-only statements -- this is a
    FACT, not an assumption. The probe is consulted first (the real adapter
    reports ``n_associations`` and the synthetic double reports
    ``registered``); if neither says, the adapter's own retrieval API is
    asked, because that is the substrate's direct statement of what it
    carries. A probe that cannot be driven is NOT evidence of absence, but
    it is also not evidence of presence: the fallback exists so that a
    different adapter's reporting shape cannot silently turn a present
    association into an absent one.
    """
    out = None
    try:
        out = am.probe(cue)
    except Exception:
        out = None
    if isinstance(out, dict):
        try:
            if int(out.get("n_associations") or 0) > 0:
                return True
        except (TypeError, ValueError):
            pass
        if out.get("registered"):
            return True
    try:
        if hasattr(am, "present_cue"):
            res = am.present_cue(cue)
            if getattr(res, "associations", None):
                return True
        if hasattr(am, "retrieve_location"):
            r = am.retrieve_location(cue) or {}
            # NOTE: `supported` means the LOCATION IS KNOWN to the mapping,
            # NOT that an association exists -- it is True for every known
            # location whether or not anything has been learned for it.
            # Reading it as evidence of an association is a false positive
            # that would make an unlearned cue look already learned.
            if r.get("associations") or []:
                return True
    except Exception:
        pass
    return False


def association_ids(am: Any, cue: str) -> List[str]:
    """The association ids the substrate CURRENTLY holds for this cue.

    Read through the adapter's own read-only retrieval APIs. This is a
    FACT about the substrate's state, and it is what makes "the state this
    run owns is still present" checkable.
    """
    try:
        if hasattr(am, "retrieve_location"):
            r = am.retrieve_location(cue) or {}
            ids = list(r.get("associations") or [])
            if ids:
                return [str(i) for i in ids]
    except Exception:
        pass
    try:
        if hasattr(am, "present_cue"):
            res = am.present_cue(cue)
            return [str(a.get("id")) for a in (getattr(res, "associations", None) or [])
                    if isinstance(a, dict) and a.get("id")]
    except Exception:
        pass
    return []


def association_handler(loop: Any, cue: str, n_trials: int,
                        seed_base: int,
                        acquire_fn: Optional[Callable[[Any], Dict[str, Any]]] = None,
                        enable_acquire: bool = True) -> StateHandler:
    """The handler for ``icarus_association:<cue>``.

    The probe is read-only. The acquisition, if the contract permits it,
    goes through the adapter's RAW cue API with the cue's own value, and its
    record is returned so the evidence states what the substrate was
    actually driven with.
    """

    def probe(loop_: Any) -> bool:
        return association_present(loop_.am, cue)

    def ids(loop_: Any) -> List[str]:
        return association_ids(loop_.am, cue)

    def acquire(loop_: Any) -> Dict[str, Any]:
        if acquire_fn is not None:
            rec = acquire_fn(loop_)
        else:
            rec = loop_.am.acquire(cue, {"value": [cue]}, n_trials=n_trials,
                                   seed_base=seed_base)
        rec = rec or {}
        return {
            "id": rec.get("id"),
            "n_edges": rec.get("n_edges"),
            "footprint_sha256": rec.get("footprint_sha256"),
            "n_trials": n_trials,
            "seed_base": seed_base,
            # THE SUBSTRATE'S OWN RECORD of what it was driven with -- not
            # the harness's intent. The evidence must be able to say what the
            # substrate actually received.
            "substrate_record": dict(rec),
        }

    return StateHandler(key=f"icarus_association:{cue}", probe=probe,
                         acquire=acquire if enable_acquire else None,
                         probe_name="icarus_association_probe",
                         association_ids=ids,
                         identified_by_association_id=True)
