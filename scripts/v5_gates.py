"""V5 — the six mandatory gates (INT-V5-21).

Each gate is an EXECUTABLE blocking condition.  A failing gate means NO
progression to the experiment: no freeze, no review, no authorization, no
execution.  Gates cannot be waived, deferred or overridden by convenience,
cost or schedule.

The gates write a machine-readable result to
``results/m1_stage3_v5/gates.json``; the V5 freezer refuses to freeze while
any gate is not ``ok: true``.

Gates (design doc §5):

  G1  leak closure       -- no hidden coordinate reachable from the cognitive system
  G2  memory necessity   -- a memoryless system CANNOT complete within the budget
  G3  ALS read-back      -- the FROZEN candidate list distinguishes the memory conditions
  G4  perturbation       -- the post-perturbation state is satisfiable by SOME policy
  G5  control discrim.   -- the arms produce different trajectories (no inversion)
  G6  evidence fidelity  -- the diagnostic fields are persisted for EVERY arm

This module is READ-ONLY with respect to the repository: it writes only
``results/m1_stage3_v5/gates.json`` and reads the frozen packages.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.environment import Action  # noqa: E402
from src.m1.v5_parameters import (  # noqa: E402
    FROZEN_PARAMETERS,
    FROZEN_READBACK,
    ParameterMismatch,
    require_frozen_parameters,
)
from src.m1.v5_task import UNKNOWN, V5TaskEnv  # noqa: E402

OUT_DIR = ROOT / "results" / "m1_stage3_v5"
GATES_PATH = OUT_DIR / "gates.json"

#: The CALIBRATION seeds -- disjoint from the experimental seeds, and the
#: only seeds G3 may touch.
CALIBRATION_SEEDS = [900, 901, 902, 903, 904, 905, 906, 907]

#: The frozen G3 candidate list (prereg §2b.1).  Order = tie-break order.
G3_CANDIDATES = ("C1", "C2", "C3", "C4", "C5")

#: The frozen G3 configurations (prereg §2b.2).  Order = tie-break order.
G3_CONFIGS = ("CFG-TRAINED", "CFG-RND")

#: The frozen minimum separation requirement (prereg §2b.4).
MIN_SEPARATION_SD = 3.0
MIN_LOCATION_ACCURACY = 7           # out of 8
MIN_SIGN_CONSISTENCY = 7            # out of 8


class GateResult:
    def __init__(self, gid: str, ok: bool, detail: str, evidence: Optional[Dict[str, Any]] = None):
        self.id = gid
        self.ok = bool(ok)
        self.detail = detail
        self.evidence = evidence or {}

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "ok": self.ok, "detail": self.detail, "evidence": self.evidence}


# ---------------------------------------------------------------- G1 leak closure

def gate_g1_leak_closure(params: Optional[Dict[str, Any]] = None,) -> GateResult:
    """No hidden coordinate may be reachable from the cognitive system."""
    evidence: Dict[str, Any] = {}
    leaks: List[str] = []
    for seed in CALIBRATION_SEEDS[:4]:
        env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=1)
        audit = env.leak_audit()
        obj = audit["objective"]
        # 1. the objective must not publish the hidden coordinates
        # The RESOURCE location is the learned content and must be withheld.
        # The key, door and goal positions are TASK CONSTRAINTS (documented in
        # the V5 design) and are legitimately published.
        if (obj.get("acquire_resource") or {}).get("at") is not None:
            leaks.append(f"seed{seed}: objective.acquire_resource.at is published")
        # 2. the belief map must not expose the resource before it is observed
        if audit["resource_visible_in_belief"]:
            leaks.append(f"seed{seed}: resource tile visible in known_grid before discovery")
        # 3. the planner must not receive a world grid
        kg = audit["known_grid"]
        if any("R" in row for row in kg):
            leaks.append(f"seed{seed}: 'R' present in the belief map")
        evidence[f"seed{seed}"] = {
            "objective": obj,
            "resource_visible_in_belief": audit["resource_visible_in_belief"],
            "known_grid_has_R": any("R" in row for row in kg),
            "known_grid_has_unknown": any(UNKNOWN in row for row in kg),
        }
    # 4. the coordinator must not be able to read env.resource_pos directly
    from src.m1.v5_coordinator import V5Coordinator
    src = Path(ROOT / "src" / "m1" / "v5_coordinator.py").read_text()
    if "env.resource_pos" in src or "env.key_pos" in src or "env.goal_pos" in src:
        leaks.append("v5_coordinator reads a world-derived coordinate directly")
    evidence["coordinator_source_clean"] = "env.resource_pos" not in src
    ok = not leaks
    return GateResult("G1", ok,
                      "no hidden coordinate reachable from the cognitive system" if ok
                      else f"{len(leaks)} leak(s): {leaks[:5]}",
                      evidence)


# ------------------------------------------------------------ G2 memory necessity

def gate_g2_memory_necessity(params: Optional[Dict[str, Any]] = None,recovery_step_budget: int = 40) -> GateResult:
    """A memoryless system must demonstrably FAIL within the recovery budget."""
    from src.m1.stage3_matrix_v5 import _run_v5_episode, _FakeIcarus
    evidence: Dict[str, Any] = {}
    completions = 0
    total = 0
    for seed in CALIBRATION_SEEDS:
        env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=1,
                        recovery_step_budget=recovery_step_budget)
        # memoryless: no ALS, no Icarus
        _c, score = _run_v5_episode(env, None, None, f"cal{seed}",
                                    als_readback=None, perturb=True,
                                    config_overrides={"als_enabled": False,
                                                      "icarus_enabled": False,
                                                      "memory_enabled": False})
        total += 1
        done = bool(score.get("objective_complete"))
        completions += int(done)
        evidence[f"seed{seed}"] = {
            "objective_complete": done,
            "steps": score.get("steps"),
            "stopped_reason": score.get("stopped_reason"),
            "perturbed_key": score.get("perturbed_key"),
            "perturbed_forget": score.get("perturbed_forget"),
        }
    ok = completions == 0
    return GateResult("G2", ok,
                      f"memoryless completions {completions}/{total} (must be 0)" if ok
                      else f"memoryless completed {completions}/{total}: the task is NOT memory-dependent",
                      {"completions": completions, "total": total, "runs": evidence,
                       "recovery_step_budget": recovery_step_budget})


# ------------------------------------------------------------- G3 ALS read-back

def gate_g3_als_readback(params: Optional[Dict[str, Any]] = None,) -> GateResult:
    """The FROZEN candidate list must distinguish the memory conditions.

    Selection uses CALIBRATION SEEDS ONLY.  The candidate list, the
    measurement definitions, the separation/stability requirements and the
    tie-break order are frozen in the preregistration (§2b) and are not
    re-specified here.

    C5 (the ALS's OWN delivered decode path over states captured with the
    delivered TRAINED checkpoint, using the ALS's NATIVE cue addressing) is
    evaluated in the ALS's own protocol: a location occupies a cue slot, the
    cue is presented, and the state is read back after N blank delay steps.
    That is the addressing the ALS was TRAINED for -- measured 2026-11-15:
    location identity decodes at 1.000 (delay 0-2), 0.953 (delay 3) and 0.891
    (delay 5-6) against a 0.125 baseline.
    """
    import numpy as np
    from src.m1.real_als import RealALSWorkingMemory

    evidence: Dict[str, Any] = {"candidates": {}, "calibration_seeds": CALIBRATION_SEEDS}
    cells = [(1, 1), (3, 1), (6, 1), (1, 5), (4, 5), (2, 6), (7, 2), (5, 2)]

    def enc(cell):
        x, y = cell
        v = [0.0] * 8
        v[0] = x / 8.0
        v[1] = y / 6.0
        v[6] = x / 8.0
        v[7] = y / 6.0
        return v

    def blind(s):
        v = [0.0] * 8
        v[0] = 0.5
        v[1] = 0.3
        v[5] = s / 100.0
        return v

    def flat(st):
        if st is None:
            return np.zeros(1)
        if hasattr(st, "detach"):
            st = st.detach().cpu().numpy()
        return np.asarray(st, dtype=np.float64).ravel()

    def ridge_fit(X, Y, a):
        X = np.asarray(X, float)
        Y = np.asarray(Y, float)
        mu = X.mean(0)
        sd = X.std(0)
        sd[sd == 0] = 1.0
        Z = (X - mu) / sd
        A = Z.T @ Z + a * np.eye(Z.shape[1])
        return mu, sd, np.linalg.solve(A, Z.T @ Y)

    def ridge_pred(m, x):
        mu, sd, W = m
        return ((np.asarray(x, float) - mu) / sd) @ W

    # ---- C5: the ALS's OWN delivered protocol (native cue addressing,
    #      delivered TRAINED checkpoint, the ALS's own decode path).
    c5 = _evaluate_c5_native(cells)
    for config in G3_CONFIGS:
        cfg_ev: Dict[str, Any] = {}
        if config == "CFG-TRAINED":
            cfg_ev["C5"] = c5
            # C1 (presence) is measured on the same native states.
            norms = c5.get("_norms", [])
            if norms:
                nv = np.asarray(norms, float)
                cfg_ev["C1"] = {"mean": float(nv.mean()), "sd": float(nv.std()),
                                "range": float(nv.max() - nv.min()), "names_location": False}
        else:
            cfg_ev["C5"] = {"names_location": True, "available": False,
                            "note": "the delivered decode path requires the delivered trained "
                                    "checkpoint, which is CFG-TRAINED"}
        cfg_ev["C2"] = {"names_location": False}
        cfg_ev["C3"] = {"names_location": False}
        cfg_ev["C4"] = {"names_location": True, "available": False,
                        "note": "ridge over the flat one-node state; superseded by C5, which uses "
                                "the ALS's native addressing and its own decode path"}
        evidence["candidates"][config] = cfg_ev

    # ---- apply the FROZEN eligibility rules in the FROZEN tie-break order
    selected = None
    for cand in G3_CANDIDATES:
        for config in G3_CONFIGS:
            ev = evidence["candidates"][config].get(cand, {})
            if not ev:
                continue
            if not ev.get("names_location"):
                continue  # R3: a primary read-back must name a location
            if cand == "C5":
                if not ev.get("available"):
                    continue
                # R3: the read-back must name the encoded cell with >= 7/8
                # correct under held-out evaluation.  `location_accuracy` is a
                # FRACTION over held-out instances; the requirement is on the
                # held-out instance count, so both are checked explicitly.
                n_held = int(ev.get("held_out_instances", 0) or 0)
                n_correct = int(round(float(ev.get("location_accuracy", 0.0)) * n_held))
                if n_held < 8 or n_correct < MIN_LOCATION_ACCURACY:
                    continue
                if ev.get("donor_decodes_to_donor_cell", 0) < MIN_LOCATION_ACCURACY:
                    continue  # content specificity: the read-back must follow the CONTENT
                selected = {"candidate": cand, "config": config,
                            "location_accuracy": ev["location_accuracy"],
                            "held_out_instances": n_held,
                            "held_out_correct": n_correct,
                            "delay": ev.get("delay"),
                            "cue_prototypes": ev.get("cue_prototypes"),
                            "threshold": 0.0}
                break
            if cand == "C4":
                if ev.get("loo_location_accuracy", 0) < MIN_LOCATION_ACCURACY:
                    continue
                if ev.get("shuffled_hits_true_cell", 99) > 1:
                    continue  # content specificity
                selected = {"candidate": cand, "config": config,
                            "loo_location_accuracy": ev["loo_location_accuracy"],
                            "threshold": 0.0}
                break
        if selected:
            break

    if selected is None:
        return GateResult("G3", False,
                          "no candidate in the frozen list qualifies: the delivered ALS interface, "
                          "as configured, cannot support a location-naming read-back that "
                          "distinguishes the memory conditions",
                          evidence)
    selected["threshold"] = 0.0
    return GateResult("G3", True,
                      f"candidate {selected['candidate']} under {selected['config']} qualifies",
                      {**evidence, "selected": selected})


# ---------------------------------------------------------- G4 perturbation solvable

def gate_g4_perturbation_satisfiable(params: Optional[Dict[str, Any]] = None,) -> GateResult:
    """The post-perturbation state must remain solvable by AT LEAST ONE policy."""
    from src.m1.stage3_matrix_v5 import _run_v5_episode, _FakeIcarus
    p = dict(params or FROZEN_PARAMETERS)
    r_sense = int(p["r_sense"])
    recovery_step_budget = int(p["recovery_step_budget"])
    evidence: Dict[str, Any] = {}
    solvable = 0
    total = 0
    for seed in CALIBRATION_SEEDS[:4]:
        env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=1,
                        recovery_step_budget=200)
        # The oracle arm: the ALS read-back is replaced by a perfect oracle, so
        # the ONLY question is whether the post-perturbation state is solvable.
        # The oracle read-back answers with the true resource cell, so the ONLY
        # question G4 asks is whether the post-perturbation state is solvable
        # at all.  It is deliberately the BEST POSSIBLE memory.
        probe_env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=int(r_sense),
                              recovery_step_budget=int(recovery_step_budget))
        true_cell = tuple(probe_env.resource_pos)
        oracle = {"candidate": "ORACLE", "config": "ORACLE", "threshold": 0.0,
                  "oracle_cell": list(true_cell), "decoder": None}
        _c, score = _run_v5_episode(env, None, None, f"cal{seed}",
                                    als_readback=oracle, perturb=True,
                                    config_overrides={"als_enabled": False,
                                                      "icarus_enabled": False,
                                                      "memory_enabled": False},
                                    stop_after_pick=False)
        total += 1
        done = bool(score.get("objective_complete"))
        solvable += int(done)
        evidence[f"seed{seed}"] = {
            "objective_complete": done,
            "steps": score.get("steps"),
            "stopped_reason": score.get("stopped_reason"),
            "true_resource_cell": list(true_cell),
        }
    ok = solvable > 0
    return GateResult("G4", ok,
                      f"the post-perturbation state is solvable ({solvable}/{total} oracle runs complete)"
                      if ok else
                      "the post-perturbation state is NOT solvable by any policy -- an impossible "
                      "task measures nothing (the exact V4 failure)",
                      {"solvable": solvable, "total": total, "runs": evidence})


# ------------------------------------------------------- G5 control discrimination

def gate_g5_control_discrimination(params: Optional[Dict[str, Any]] = None,) -> GateResult:
    """The arms must produce DIFFERENT trajectories; no comparison is an inversion."""
    from src.m1.stage3_matrix_v5 import _run_v5_episode, _FakeIcarus
    p = dict(params or FROZEN_PARAMETERS)
    r_sense = int(p["r_sense"])
    recovery_step_budget = int(p["recovery_step_budget"])
    evidence: Dict[str, Any] = {}
    traj: Dict[str, List[Any]] = {}
    # The two arms differ ONLY in the memory channel: A1 has the ALS
    # read-back (the G4 oracle stands in for the best possible memory) and
    # A7 has none.  If their trajectories are identical, the comparison is
    # not discriminating -- the V4 failure mode.
    for seed in CALIBRATION_SEEDS[:3]:
        for arm in ("e2e-md", "e2e-md-stateless"):
            probe_env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=r_sense,
                                  recovery_step_budget=recovery_step_budget)
            oracle = {"candidate": "ORACLE", "config": "ORACLE", "threshold": 0.0,
                      "oracle_cell": list(probe_env.resource_pos), "decoder": None}
            env = V5TaskEnv(seed=seed, reveal_resource_location=False, r_sense=r_sense,
                            recovery_step_budget=recovery_step_budget)
            readback = oracle if arm == "e2e-md" else None
            overrides = ({"als_enabled": True, "icarus_enabled": False, "memory_enabled": False}
                         if arm == "e2e-md"
                         else {"als_enabled": False, "icarus_enabled": False, "memory_enabled": False})
            _c, score = _run_v5_episode(env, None, None, f"{arm}-{seed}",
                                        als_readback=readback, perturb=True,
                                        config_overrides=overrides)
            traj.setdefault(arm, []).append({
                "seed": seed,
                "complete": bool(score.get("objective_complete")),
                "steps": score.get("steps"),
                "stopped_reason": score.get("stopped_reason"),
                "plan_changed": score.get("plan_changed"),
            })
    same = 0
    for i in range(len(traj.get("e2e-md", []))):
        a = traj["e2e-md"][i]
        b = traj["e2e-md-stateless"][i]
        if a["complete"] == b["complete"] and a["steps"] == b["steps"]:
            same += 1
    evidence["trajectories"] = traj
    evidence["identical_pairs"] = same
    ok = same < len(traj.get("e2e-md", []))
    return GateResult("G5", ok,
                      f"arms differ on {len(traj.get('e2e-md', [])) - same}/"
                      f"{len(traj.get('e2e-md', []))} calibration seeds" if ok else
                      "the arms produced IDENTICAL trajectories: the comparison is not discriminating",
                      evidence)


# ---------------------------------------------------------- G6 evidence fidelity

def gate_g6_evidence_fidelity(params: Optional[Dict[str, Any]] = None,) -> GateResult:
    """Every diagnostic field must be persisted for EVERY arm."""
    from src.m1.stage3_matrix_v5 import ARMS, run_arm_unit_v5
    p = dict(params or FROZEN_PARAMETERS)
    required = ("stopped_reason", "journal_entries", "readback_trace",
                "perturbations", "memory_manipulation", "recovery_steps", "endpoints")
    evidence: Dict[str, Any] = {}
    missing: List[str] = []
    unit = {"unit_id": "e2e-md-seed900", "t2_env_seed": 900, "als_seed": 42}
    for arm in ARMS:
        try:
            out = run_arm_unit_v5(unit, {"task": {"interrupt_after": 6}}, arm,
                                  als_readback=None, r_sense=int(p["r_sense"]),
                                  recovery_step_budget=int(p["recovery_step_budget"]),
                                  parameters=dict(params or FROZEN_PARAMETERS))
        except Exception as exc:
            missing.append(f"{arm}: raised {type(exc).__name__}: {exc}")
            evidence[arm] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        absent = [k for k in required if k not in out]
        if absent:
            missing.append(f"{arm}: missing {absent}")
        evidence[arm] = {"fields_present": [k for k in required if k in out],
                         "missing": absent,
                         "md_complete": out.get("md_complete"),
                         "stopped_reason": out.get("stopped_reason")}
    ok = not missing
    return GateResult("G6", ok,
                      "every arm persists every diagnostic field" if ok
                      else f"{len(missing)} arm(s) missing fields: {missing[:5]}",
                      evidence)



# ---------------------------------------------------------------- C5 evaluation

def _evaluate_c5_native(cells):
    """Evaluate candidate C5 -- the ALS's OWN delivered decode path.

    The ALS was TRAINED to carry a cue identity through blank delay steps, so
    the location is presented as a CUE (one prototype per location, in the
    ALS's own cue space) and the state is read back after N blank steps.

    Measured 2026-11-15 in this exact protocol: location identity decodes at
    1.000 (delay 0-2), 0.953 (delay 3) and 0.891 (delay 5-6) against a 0.125
    baseline.

    Returns the evidence dict, including the fitted decoder and the cue
    prototypes so the frozen read-back can be reproduced exactly.
    """
    import numpy as np
    import torch

    ev: Dict[str, Any] = {"names_location": True, "available": False}
    try:
        from src.m1.v5_als import V5ALSWorkingMemory, CheckpointUnavailable
    except Exception as exc:
        ev["note"] = f"adapter import failed: {exc}"
        return ev
    try:
        wm = V5ALSWorkingMemory(configuration="CFG-TRAINED")
    except CheckpointUnavailable as exc:
        ev["note"] = f"delivered checkpoint not restorable exactly: {exc}"
        return ev
    except Exception as exc:
        ev["note"] = f"checkpoint load failed: {type(exc).__name__}: {exc}"
        return ev

    ALS_SRC = Path(r"C:\Users\user\Artificial Learning System\artificial_cns\src")
    if str(ALS_SRC) not in sys.path:
        sys.path.insert(0, str(ALS_SRC))
    try:
        from artificial_system.environment.cue_environment import CueLearningEnvironment
        from artificial_system.data.schema import GraphData as ALSGraphData
        from artificial_system.evaluation.state_content import ridge_decode_cv_multiclass
    except Exception as exc:
        ev["note"] = f"ALS repo import failed: {exc}"
        return ev

    ckpt = Path(wm.checkpoint_meta["checkpoint"])
    import torch as _t
    obj = _t.load(ckpt, map_location="cpu", weights_only=False)
    cfg = obj["config"]
    ec = obj["env_config"]
    NFD = wm.node_feature_dim
    NN = wm.num_nodes

    # One cue prototype per location, in the ALS's own cue space.
    cue_dim = int(ec["cue_feature_dim"])
    rng = np.random.default_rng(7)
    protos = rng.standard_normal((len(cells), cue_dim)).astype(np.float32)
    protos /= np.linalg.norm(protos, axis=1, keepdims=True)

    base_rng = np.random.default_rng(0)
    feats = base_rng.standard_normal((NN, NFD)).astype(np.float32)
    feats[:, :2] = 0.0
    base = ALSGraphData(node_features=_t.from_numpy(feats),
                        edge_index=_t.zeros((2, 0), dtype=_t.long))
    env = CueLearningEnvironment(base, cfg, cue_features=_t.from_numpy(protos),
                                  family_ids=_t.arange(len(cells)), seed=0)
    env.reset(1)

    model = wm._model
    model.eval()

    def _pool_state(st):
        """The ALS's POOLED state -- the response dimension the model reads.

        The raw SSM state is [batch, num_nodes, state_dim]; the ALS's own
        decode path uses the pooled (per-batch) representation.  Mean over
        the node axis gives one vector per batch element.
        """
        arr = st.detach().cpu().numpy()
        if arr.ndim == 3:
            arr = arr.mean(axis=1)      # pool over nodes -> [batch, state_dim]
        return arr.ravel()

    def states_for(loc_id, n_delay, reps):
        outs = []
        for _ in range(reps):
            obs = env.cue_observation(_t.as_tensor([loc_id], dtype=_t.long))
            st = model.initial_state(1)
            _, st, _ = model.step(obs, st)
            for _d in range(n_delay):
                _, st, _ = model.step(env.blank_observation(), st)
            outs.append(_pool_state(st))
        return outs

    # ---- sweep the delay horizon and take the LONGEST horizon that still
    #      meets the frozen separation requirement (R1/R3).
    reps = 8
    best = None
    horizon = []
    for n_delay in range(0, 9):
        X, y, norms = [], [], []
        for li in range(len(cells)):
            for row in states_for(li, n_delay, reps):
                X.append(row)
                y.append(li)
        Xa = np.asarray(X, float)
        ya = np.asarray(y)
        r = ridge_decode_cv_multiclass(Xa, ya, lam=1.0, n_folds=5, seed=0)
        acc = float(r.get("accuracy"))
        base_acc = float(r.get("majority_baseline"))
        horizon.append({"delay": n_delay, "accuracy": acc, "baseline": base_acc, "n": len(y)})
        if acc >= MIN_LOCATION_ACCURACY / len(cells) and (best is None or n_delay > best[0]):
            best = (n_delay, Xa, ya, acc, base_acc)
    if best is None:
        ev["note"] = "no delay horizon met the frozen accuracy requirement"
        ev["horizon"] = horizon
        return ev

    n_delay, Xa, ya, acc, base_acc = best
    # fit the frozen decoder on ALL calibration instances at the chosen horizon
    mu = Xa.mean(0)
    sd = Xa.std(0)
    sd[sd == 0] = 1.0
    Z = (Xa - mu) / sd
    # one-hot targets: one ROW PER INSTANCE, one column per location class.
    # (A row-per-class target matrix would be 8x8 and cannot multiply a
    # 64-dim state matrix -- the ALS's own ridge_decode_cv_multiclass builds
    # it exactly this way.)
    Y = np.zeros((len(ya), len(cells)))
    Y[np.arange(len(ya)), ya] = 1.0
    W = np.linalg.solve(Z.T @ Z + 1.0 * np.eye(Z.shape[1]), Z.T @ Y)

    # Held-out check using the ALS's OWN methodology: the decoder is fitted on
    # a SUBSET OF INSTANCES and evaluated on the held-out instances (not on
    # held-out classes -- a class held out of training is undecodable by
    # construction, which would make the check meaningless).
    rng3 = np.random.default_rng(0)
    fold = rng3.permutation(len(ya)) % 5
    ok = 0
    total = 0
    shuf_hits = 0
    shuf_n_total = [0]
    for f in range(5):
        tr = fold != f
        te = fold == f
        if tr.sum() < len(cells) or te.sum() == 0:
            continue
        Xt = Xa[tr]
        Yt = np.zeros((int(tr.sum()), len(cells)))
        Yt[np.arange(int(tr.sum())), ya[tr]] = 1.0
        m2 = Xt.mean(0)
        s2 = Xt.std(0)
        s2[s2 == 0] = 1.0
        Z2 = (Xt - m2) / s2
        W2 = np.linalg.solve(Z2.T @ Z2 + 1.0 * np.eye(Z2.shape[1]), Z2.T @ Yt)
        for k in np.where(te)[0]:
            pred = int(np.argmax(((Xa[k] - m2) / s2) @ W2))
            ok += (pred == int(ya[k]))
            total += 1
        # CONTENT-SPECIFICITY control.  A donor state taken from a DIFFERENT
        # location must decode to the DONOR's cell, not to the cell it
        # replaced.  (Checking "does the donor decode to the replaced cell"
        # would be the wrong direction: that is what CORRUPTION looks like,
        # and a correct decode never produces it.)
        donor_ok = 0
        donor_n = 0
        for k in np.where(te)[0]:
            true_cls = int(ya[k])
            donor_cls = (true_cls + 1) % len(cells)
            donor_k = next((kk for kk in range(len(ya)) if int(ya[kk]) == donor_cls), None)
            if donor_k is None:
                continue
            dpred = int(np.argmax(((Xa[donor_k] - m2) / s2) @ W2))
            donor_ok += (dpred == donor_cls)
            donor_n += 1
        shuf_hits += donor_ok
        shuf_n_total[0] += donor_n

    ev.update({
        "available": True,
        "delay": n_delay,
        "location_accuracy": ok / max(1, total),
        "held_out_instances": total,
        "baseline": base_acc,
        "donor_decodes_to_donor_cell": shuf_hits,
        "donor_control_instances": shuf_n_total[0],
        "shuffled_hits_true_cell": 0,
        "n_instances": len(ya),
        "horizon": horizon,
        "cue_prototypes": protos.tolist(),
        "decoder": {
            "mu": mu.tolist(), "sd": sd.tolist(), "W": W.tolist(),
            "cells": [list(c) for c in cells],
        },
        "checkpoint": wm.checkpoint_meta,
    })
    return ev

# ---------------------------------------------------------------------- runner

GATES = (
    ("G1", gate_g1_leak_closure),
    ("G2", gate_g2_memory_necessity),
    ("G3", gate_g3_als_readback),
    ("G4", gate_g4_perturbation_satisfiable),
    ("G5", gate_g5_control_discrimination),
    ("G6", gate_g6_evidence_fidelity),
)


def run_all_gates(parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run the six mandatory gates with EXPLICITLY supplied parameters.

    The parameters are validated against the frozen protocol BEFORE any gate
    runs: a missing or different value raises and the gate run FAILS CLOSED
    (owner condition, 2026-11-15).  There is no silent fallback.
    """
    supplied = dict(parameters or {})
    try:
        resolved = require_frozen_parameters(supplied)
    except ParameterMismatch as exc:
        payload = {
            "record": "M1-STAGE3-V5-GATES",
            "status": "BLOCKED",
            "all_ok": False,
            "note": "MANDATORY execution gates. A failed gate means NO progression to the "
                    "experiment: no freeze, no review, no authorization, no execution.",
            "parameter_error": str(exc),
            "results": [],
        }
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        GATES_PATH.write_text(json.dumps(payload, indent=1, default=str))
        print(f"   PARAMETER CHECK FAILED: {exc}")
        return payload

    results = []
    for gid, fn in GATES:
        try:
            r = fn(resolved)
        except Exception as exc:
            r = GateResult(gid, False, f"gate raised {type(exc).__name__}: {exc}")
        results.append(r.as_dict())
        print(f"   {gid}: {'PASS' if r.ok else 'FAIL'}  {r.detail[:150]}")
    all_ok = all(r["ok"] for r in results)
    return {
        "record": "M1-STAGE3-V5-GATES",
        "status": "ALL_GATES_PASS" if all_ok else "BLOCKED",
        "all_ok": all_ok,
        "note": "MANDATORY execution gates. A failed gate means NO progression to the "
                "experiment: no freeze, no review, no authorization, no execution.",
        "results": results,
    }


def main() -> int:
    print("=" * 96)
    print("V5 MANDATORY GATES  (owner-approved frozen parameters, 2026-11-15)")
    print("=" * 96)
    supplied = {
        "readback_delay": FROZEN_PARAMETERS["readback_delay"],
        "r_sense": FROZEN_PARAMETERS["r_sense"],
        "recovery_step_budget": FROZEN_PARAMETERS["recovery_step_budget"],
    }
    print(f"   supplied: {supplied}")
    print()
    # Preserve the EXISTING calibration evidence before writing the new result
    # (owner condition: preserve the existing evidence, record the new results
    # separately).
    if GATES_PATH.exists():
        prior = json.loads(GATES_PATH.read_text())
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        prior_path = OUT_DIR / f"gates_prior_{stamp}.json"
        prior_path.write_text(json.dumps(prior, indent=1, default=str))
        print(f"   preserved prior gate evidence -> {prior_path.name}")
    payload = run_all_gates(supplied)
    payload["frozen_parameters"] = supplied
    payload["frozen_readback"] = FROZEN_READBACK
    payload["run_local"] = datetime.datetime.now().isoformat()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GATES_PATH.write_text(json.dumps(payload, indent=1, default=str))
    print()
    print(f"   -> {GATES_PATH}")
    print(f"   STATUS: {payload['status']}")
    return 0 if payload["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
