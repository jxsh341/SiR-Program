"""V5.1 — the FROZEN protocol parameters.

Owner-approved 2026-11-15.  These values are the protocol: the runner MUST
receive them explicitly and MUST refuse a missing or different value rather
than silently falling back to a default (the owner's condition before
freezing).  A default that silently differs from the frozen value is the
classic way a frozen protocol stops meaning what it says.

  readback_delay         6  -- the longest ALS memory horizon that meets the
                                 frozen G3 accuracy requirement (measured:
                                 1.000 at delay 0-2, 0.953 at 3, 0.891 at 5-6,
                                 against a 0.125 baseline).  It makes the
                                 encode->retrieval interval an EXPLICIT
                                 experimental condition: the experiment must
                                 not test ALS memory beyond its demonstrated
                                 operating horizon.
  r_sense                1  -- the sensing radius used in the passing gates.
  recovery_step_budget  40  -- the post-perturbation recovery window used in
                                 the passing gates.

These are the values the seven mandatory gates are re-run against, and the
values the V5.1 package will be frozen with.

V5.1 corrects the wiring defects found in the V5 execution report
(``docs/M1_STAGE3_V5_EXECUTION_REPORT.md``):

  D1  the runner must instantiate ``V51ALSWorkingMemory("CFG-TRAINED")`` -- the
      V5 run loaded the UNTRAINED frozen adapter, so the ALS carried nothing;
  D2  the G3-fitted decoder must be ATTACHED to every read-back (V5 passed no
      decoder, so no read-back could ever name a cell);
  D3  the acquisition phase must DISCOVER the resource through the task's own
      sensing action (the agent scans its BELIEF map for the ``"R"`` tile), so
      discovery never depends on the memory it is supposed to create;
  G7  a new mandatory end-to-end WIRING probe, on a calibration seed, that
      asserts the complete encode -> retrieve -> decide -> verify pathway.

The scientific design is UNCHANGED: seven arms, n=8, 56 units, the same
parameters, the same endpoints, the same statistics and decision rules.
"""

from __future__ import annotations

from typing import Any, Dict

#: The frozen parameter values (owner-approved 2026-11-15).
FROZEN_PARAMETERS: Dict[str, int] = {
    "readback_delay": 6,
    "r_sense": 1,
    "recovery_step_budget": 40,
}

#: The G3 selection outcome, frozen with the parameters.
FROZEN_READBACK: Dict[str, Any] = {
    "candidate": "C5",
    "config": "CFG-TRAINED",
    "delay": 6,
    "threshold": 0.0,
}

#: The ALS's DELIVERED TRAINED checkpoint, bound by hash (D1).  The V5.1
#: runner MUST load exactly this checkpoint -- no other, and never the
#: randomly initialised frozen adapter.
FROZEN_CHECKPOINT: Dict[str, Any] = {
    "path": r"C:\Users\user\Artificial Learning System\artificial_cns\results\base\seed_000\checkpoint.pt",
    "sha256": "75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483",
    "node_feature_dim": 16,
    "num_nodes": 100,
    "edge_feature_dim": 4,
}

#: The G7 wiring probe must confirm the decoder is attached and operational.
REQUIRED_READBACK_KEYS = ("candidate", "config", "delay", "threshold", "decoder")


class ParameterMismatch(RuntimeError):
    """Raised when a supplied parameter is missing or differs from the frozen
    value.  The runner must fail closed, never fall back."""


def require_frozen_parameters(supplied: Dict[str, Any]) -> Dict[str, int]:
    """Validate the supplied parameters against the frozen values.

    Raises ``ParameterMismatch`` when a parameter is missing or differs.  The
    caller MUST NOT catch it and continue with a default.
    """
    problems = []
    for name, frozen in FROZEN_PARAMETERS.items():
        if name not in supplied or supplied[name] is None:
            problems.append(f"{name}: MISSING (frozen value {frozen})")
            continue
        try:
            got = int(supplied[name])
        except (TypeError, ValueError):
            problems.append(f"{name}: not an integer ({supplied[name]!r}; frozen value {frozen})")
            continue
        if got != frozen:
            problems.append(f"{name}: {got} != frozen {frozen}")
    if problems:
        raise ParameterMismatch(
            "the supplied V5 parameters do not match the frozen protocol: "
            + "; ".join(problems))
    return dict(FROZEN_PARAMETERS)
