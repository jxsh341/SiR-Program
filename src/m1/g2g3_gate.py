"""The G2/G3 gate path, corrected -- and ONE verification architecture.

THE THREE DEFECTS THIS REPLACES, AND WHERE EACH ONE LIVES.

**F9 -- the hand-off substitution.** The frozen runner
(`src/m1/stage3_matrix_v51.py`) ignores the read-back its caller passes
and loads one from the on-disk `gates.json` instead::

    als_readback = load_frozen_readback(gates_path or GATES_PATH)

and `load_frozen_readback` reads G3's selection OUT OF THAT FILE. During a
gate run the file is the PREVIOUS run's record -- it is written only after
all the gates complete -- so the runner validated one decoder while the
gate certified another. The recorded G3 selection carries NO identity
(`decoder.sha256` is null in the frozen record), so the substitution was
not merely unnoticed: it was UNDETECTABLE.

**F12 -- the result structure.** G7 is the only gate whose `detail` is a
dict and whose `evidence` is a string: the two fields are swapped in the
frozen record itself (`results/m1_stage3_v51/gates.json`, G7).

**The plan divergence.** The frozen G7 builds
`{"task": {"interrupt_after": None}}` while the executor runs
`{"task": {"interrupt_after": 6, ...}}` (`scripts/v51_execute.py:232`). The
gate certifies a configuration the experiment never runs.

WHAT THIS MODULE IS. The corrected successor, built on the V6 contract so
that there is ONE verification architecture rather than two. It consumes no
seed, executes nothing, freezes nothing and authorizes nothing: the gate's
probe -- the part that runs a unit -- is supplied by the caller, at
authorization time.

WHAT IT IS NOT. A fix to the frozen package. The v5.1 package is closed
and immutable; its defects are documented in
`docs/M1_STAGE3_V51_CLAIM_NARROWING.md`, and a historical artefact is not
edited. This is the code that will run next.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .v6_contract import (GateResult, PlanError, check_gate_result_uniform,
                          plan_hash)


class GateRefusal(RuntimeError):
    """The gate cannot certify what it was given.

    Raised rather than logged-and-continued: a gate that cannot establish
    its own preconditions must not produce a verdict.
    """


# ---------------------------------------------------------------------------
# the identity the frozen selection lacked
# ---------------------------------------------------------------------------


def selection_identity(selection: Mapping[str, Any]) -> str:
    """A content hash of a decoder selection.

    The frozen G3 selection carries no identity: its `decoder.sha256` is
    null in the recorded package, and its identity is computed only when
    the read-back is LOADED -- which is after the hand-off has already
    happened. Without an identity on the selection itself, a substituted
    decoder cannot be detected, let alone prevented.

    The hash covers everything that makes the selection what it is: the
    decoder, the cue prototypes, the cells, the delay, the threshold, the
    candidate and the configuration.
    """
    payload = {
        "candidate": selection.get("candidate"),
        "config": selection.get("config"),
        "delay": selection.get("delay"),
        "threshold": selection.get("threshold"),
        "decoder": selection.get("decoder"),
        "cue_prototypes": selection.get("cue_prototypes"),
        "cue_cells": selection.get("cue_cells"),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def readback_identity(readback: Mapping[str, Any]) -> Optional[str]:
    """The identity of a read-back, however it was obtained."""
    if not isinstance(readback, Mapping):
        return None
    pinned = readback.get("decoder_sha256")
    if pinned:
        return str(pinned)
    if not readback.get("decoder"):
        return None
    return selection_identity(readback)


# ---------------------------------------------------------------------------
# the read-back -- resolved from the IN-RUN selection, and only from it
# ---------------------------------------------------------------------------


def resolve_readback(selection: Mapping[str, Any]) -> Dict[str, Any]:
    """Build the read-back from the selection the gate was handed.

    There is NO PATH ARGUMENT. The frozen defect was possible because the
    runner could reach for a file; here it cannot, because there is
    nothing to reach for. The selection must carry a decoder, the cue
    prototypes and the cells.
    """
    if not isinstance(selection, Mapping) or not selection:
        raise GateRefusal("the gate was given no decoder selection")
    decoder = selection.get("decoder")
    if not decoder:
        raise GateRefusal("the selection carries no decoder")
    prototypes = selection.get("cue_prototypes")
    if not prototypes:
        raise GateRefusal("the selection carries no cue prototypes")
    cells = selection.get("cue_cells") or (decoder or {}).get("cells") or []
    if not cells:
        raise GateRefusal("the selection carries no cue cells")
    out = {
        "candidate": selection.get("candidate"),
        "config": selection.get("config"),
        "decoder": decoder,
        "cue_prototypes": list(prototypes),
        "cue_cells": list(cells),
        "delay": selection.get("delay"),
        "threshold": selection.get("threshold"),
        "decoder_sha256": selection_identity(selection),
    }
    # ADDITIVE: the canonical identity of the read-back as it is actually
    # applied, computed by the ONE function both sides now share. The legacy
    # `decoder_sha256` above is unchanged -- it is the hash of the raw
    # selection, in which cue_cells is absent, and V6-G3's frozen detail
    # names it. This second field is what the execution record is bound to.
    from .m1_als_readback import canonical_readback_identity
    out["readback_identity_sha256"] = canonical_readback_identity(out)
    return out


# ---------------------------------------------------------------------------
# the plan -- from the preregistration, and only from it
# ---------------------------------------------------------------------------


def plan_from_preregistration(prereg: Mapping[str, Any]) -> Tuple[Dict[str, Any], str]:
    """The plan the gate certifies, read from the preregistration.

    The frozen G7 built its own plan, with `interrupt_after: None`, while
    the executor ran the preregistered `6`. A gate that builds its own plan
    certifies a configuration the experiment never runs.

    A preregistration that carries NO plan cannot certify one: the gate
    refuses, rather than inventing a plan.
    """
    if not isinstance(prereg, Mapping):
        raise GateRefusal("the preregistration is not a record")
    plan = prereg.get("plan")
    if plan is None:
        scope = prereg.get("scope")
        if isinstance(scope, Mapping):
            plan = scope.get("plan")
    if not isinstance(plan, Mapping) or not plan:
        raise GateRefusal(
            "the preregistration carries no plan: the gate cannot certify a "
            "configuration the experiment never runs")
    task = plan.get("task")
    if not isinstance(task, Mapping) or task.get("interrupt_after") is None:
        raise GateRefusal(
            "the preregistered plan has no interrupt point: the gate and the "
            "executor would not be reading the same plan")
    return dict(plan), plan_hash(plan)


# ---------------------------------------------------------------------------
# the gate
# ---------------------------------------------------------------------------


def run_gate(gid: str,
             selection: Mapping[str, Any],
             executor_readback: Optional[Mapping[str, Any]],
             prereg: Mapping[str, Any],
             probe: Callable[[Dict[str, Any], Dict[str, Any]], List[Dict[str, Any]]],
             executor_plan: Optional[Mapping[str, Any]] = None,
             state_sha256: Optional[str] = None,
             ) -> GateResult:
    """Run a G2/G3 gate on the V6 contract's uniform result.

    The order is deliberate. The gate establishes its preconditions FIRST
    -- the read-back it will use, the hand-off identity, the plan -- and
    only then runs the probe. A gate that discovers after the fact that it
    was handed the wrong decoder has already run the experiment on it.
    """
    # ---- 1: the read-back, resolved from the in-run selection ------------
    try:
        readback = resolve_readback(selection)
    except GateRefusal as exc:
        return GateResult(gid, False, str(exc),
                          {"checks": [{"check": "readback_resolved",
                                       "ok": False, "detail": str(exc)}]},
                          certified_state)
    used_identity = readback["decoder_sha256"]
    # The gate names the state it certified. For a gate whose verdict is
    # about a decoder and its pathway, that state IS the selection's
    # identity -- and a verdict that cannot name its state cannot be
    # audited. A caller that evaluates a substrate state names that one
    # instead.
    certified_state = state_sha256 or used_identity

    # ---- 2: the hand-off ------------------------------------------------
    # The executor's read-back MUST be the one this gate resolved. If it
    # is not, the gate refuses: this is the F9 substitution, made visible
    # and made fatal.
    sender_identity = used_identity
    receiver_identity = readback_identity(executor_readback or {})
    handoff_ok = bool(receiver_identity) and receiver_identity == sender_identity
    if not handoff_ok:
        detail = (
            f"the executor's read-back is {receiver_identity or 'unnamed'} and "
            f"the gate's selection is {sender_identity}: the gate would "
            "certify a decoder the executor does not use")
        return GateResult(gid, False, detail,
                          {"checks": [{"check": "handoff_identity_matches",
                                       "ok": False, "detail": detail}],
                           "handoff": {"name": f"{gid}_readback",
                                       "sender_id": sender_identity,
                                       "receiver_id": receiver_identity}},
                          certified_state)

    # ---- 3: the plan ----------------------------------------------------
    try:
        plan, plan_sha = plan_from_preregistration(prereg)
    except GateRefusal as exc:
        return GateResult(gid, False, str(exc),
                          {"checks": [{"check": "plan_resolved",
                                       "ok": False, "detail": str(exc)}]},
                          certified_state)
    executor_plan_sha = (plan_hash(executor_plan)
                         if isinstance(executor_plan, Mapping) else None)
    if executor_plan_sha is not None and executor_plan_sha != plan_sha:
        detail = (
            f"the executor's plan hashes to {executor_plan_sha} and the "
            f"preregistered plan to {plan_sha}: the gate would certify a "
            "configuration the experiment never runs")
        return GateResult(gid, False, detail,
                          {"checks": [{"check": "gate_plan_equals_executor_plan",
                                       "ok": False, "detail": detail}],
                           "plan_sha256": plan_sha,
                           "executor_plan_sha256": executor_plan_sha},
                          certified_state)

    # ---- 4: the probe ---------------------------------------------------
    checks = list(probe(readback, plan) or [])
    ok = all(bool(c.get("ok")) for c in checks) if checks else False
    return GateResult(
        gid, ok,
        (f"{sum(1 for c in checks if c.get('ok'))}/{len(checks)} checks "
         f"passed") if checks else "the probe recorded no checks",
        {"checks": checks,
         "handoff": {"name": f"{gid}_readback",
                     "sender_id": sender_identity,
                     "receiver_id": receiver_identity},
         "readback_identity": used_identity,
         "plan_sha256": plan_sha,
         "executor_plan_sha256": executor_plan_sha},
        certified_state,
    )


def check_gate_uniformity(results: Sequence[Any]) -> Any:
    """The V6 contract's uniform-result check, applied to a gate's results.

    The V6 contract is the enforcement mechanism here: the same rule that
    catches F12 in the corrected path is the rule that refuses the frozen
    path's shape.
    """
    return check_gate_result_uniform(results)
