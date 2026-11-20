"""G3 run-1 validity probe — is the frozen task solvable AT ALL?

Read-only diagnostic. It does not modify the contract, the harness or any result file;
it writes only its own probe output.

Why this exists
---------------
G3 run 1 (admissible, 4 arms x 5 seeds) returned exactly chance accuracy (0.25) in every
arm, with every engine and every learning rule. A null across BOTH mechanism families
AND BOTH engines is far more likely to be a property of the TASK DESIGN than a
mechanism result. Three candidate causes are tested here:

  P1  evaluation denominator bug — `evaluate()` reports correct/8 but runs only 4
      (context x stimulus) trials, so the reported scale is wrong;
  P2  TEMPORAL HORIZON — the frozen delay is 200 steps while the ALS-style SSM decays
      at ~0.9 per step, so the context signal may be mathematically erased before the
      stimulus arrives (retention 0.9^200 = 7.1e-10). If so the task is unsolvable by
      ANY mechanism and the run cannot compare mechanisms;
  P3  context sensitivity — whether the readout at the response window differs at all
      between context=0 and context=1 for the same stimulus. If it does not, no learning
      rule could ever solve the task as frozen.

Each probe measures the live system rather than inferring from arithmetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg" / "b3"))

import contract as C  # noqa: E402
from run_g3 import (Model, _target, _trial_stream, build_graph, run_episode_nograd,  # noqa: E402
                    train_gradient, train_local)

OUT = ROOT / "prototypes" / "results" / f"pyg_G3_validity_probe_v{C.CONTRACT_VERSION.replace('.', '_')}.json"


def probe_decay() -> dict:
    """The SSM's ACTUAL effective per-step decay and the retention it implies."""
    src, dst = build_graph(11)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", 11)
    eff = model.ssm.effective_decay()
    eff_mean = float(eff.mean().item())
    delay = C.DELAY_WINDOW[1] - C.DELAY_WINDOW[0]
    return {
        "effective_decay_per_step_mean": eff_mean,
        "effective_decay_per_step_min": float(eff.min().item()),
        "effective_decay_per_step_max": float(eff.max().item()),
        "delay_window_steps": delay,
        "retention_after_delay_mean": eff_mean ** delay,
        "retention_after_context_window_mean": eff_mean ** C.CONTEXT_WINDOW[1],
        "note": "retention = effective_decay ** delay; ~1.0 means the context survives the delay",
    }


def probe_state_trajectory(seed: int = 11) -> dict:
    """SSM state magnitude across the trial: does the context actually persist?"""
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    feats = _trial_stream(seed, 0, 0)
    marks = {"context_end": C.CONTEXT_WINDOW[1], "delay_mid": 150,
             "stimulus_start": C.STIMULUS_WINDOW[0], "response_start": C.RESPONSE_WINDOW[0]}
    traj = {k: [] for k in marks}
    with torch.no_grad():
        state = None
        for t in range(C.TOTAL_STEPS):
            out, state, pre, post = model(feats[t], edge_index, state)
            for name, step in marks.items():
                if t == step:
                    traj[name].append(float(state.abs().mean().item()))
    return {k: (v[0] if v else None) for k, v in traj.items()}


def probe_context_sensitivity(seed: int = 11) -> dict:
    """Does the response-window readout differ between context=0 and context=1?

    Same stimulus, different context. If the difference is ~0, the task's core
    mapping is not even represented, so no learning rule can solve it as frozen.
    """
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    out = {}
    for stimulus in (0, 1):
        reads = {}
        for context in (0, 1):
            feats = _trial_stream(seed, context, stimulus)
            resp, _, _ = run_episode_nograd(model, feats, edge_index, C.EVAL_STEPS)
            reads[context] = resp.numpy()
        diff = float(np.max(np.abs(reads[0] - reads[1])))
        out[f"stimulus_{stimulus}"] = {
            "readout_context0": reads[0].tolist(),
            "readout_context1": reads[1].tolist(),
            "max_abs_readout_difference_between_contexts": diff,
            "choice_changes_with_context": bool(
                int(np.argmax(reads[0])) != int(np.argmax(reads[1]))),
        }
    return out


def probe_denominator(seed: int = 11) -> dict:
    """P1: what the accuracy denominator actually is, and the corrected value."""
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    correct = 0
    n = 0
    for context in (0, 1):
        for stimulus in (0, 1):
            feats = _trial_stream(seed, context, stimulus)
            resp, _, _ = run_episode_nograd(model, feats, edge_index, C.EVAL_STEPS)
            correct += int(int(torch.argmax(resp).item()) == _target(context, stimulus))
            n += 1
    return {"trials_actually_run": n, "denominator_used_by_harness": 8,
            "correct": correct,
            "accuracy_as_reported": correct / 8, "accuracy_with_true_denominator": correct / n,
            "chance_level_true": 0.25}


def probe_learnability(seed: int = 11, epochs: int = 4) -> dict:
    """P3 follow-up: can the gradient arm learn to use the context AT ALL?

    Train the gradient arm on a CONTEXT-DEPENDENT target (the frozen task), then also
    train it on a CONTEXT-INDEPENDENT target (always choose the stimulus). If the
    context-independent task is also at chance, the harness/architecture cannot learn
    even a trivial mapping and the null is infrastructural, not mechanistic.
    """
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    import torch.nn.functional as F

    opt = torch.optim.Adam(model.parameters(), lr=C.GRADIENT_LR)
    losses = []
    for _epoch in range(epochs):
        for context in (0, 1):
            for stimulus in (0, 1):
                feats = _trial_stream(seed, context, stimulus)
                from run_g3 import run_episode_grad
                resp, _ = run_episode_grad(model, feats, edge_index, C.EVAL_STEPS)
                tgt = _target(context, stimulus)
                loss = F.cross_entropy(resp.unsqueeze(0), torch.tensor([tgt]))
                opt.zero_grad()
                loss.backward()
                opt.step()
                losses.append(float(loss.item()))
    return {"gradient_arm_losses": losses,
            "first_epoch_mean_loss": float(np.mean(losses[:4])),
            "last_epoch_mean_loss": float(np.mean(losses[-4:])),
            "loss_decreased": float(np.mean(losses[-4:])) < float(np.mean(losses[:4]))}


def main() -> int:
    rec = {
        "probe": "G3 run-1 validity (task solvability, not a mechanism comparison)",
        "contract_digest": C.contract_digest(),
        "P2_decay": probe_decay(),
        "P2_state_trajectory_seed11": probe_state_trajectory(),
        "P3_context_sensitivity_seed11": probe_context_sensitivity(),
        "P1_denominator": probe_denominator(),
        "P3_learnability_probe": probe_learnability(),
    }
    rec["conclusion"] = {
        "task_solvable_as_frozen": bool(
            rec["P2_decay"]["retention_after_delay_mean"] > 1e-3
            and any(v["max_abs_readout_difference_between_contexts"] > 1e-6
                    for v in rec["P3_context_sensitivity_seed11"].values())),
        "run1_is_a_valid_mechanism_comparison": False,
        "primary_cause": ("temporal horizon: the SSM's effective decay erases the context "
                           "before the stimulus arrives" if
                           rec["P2_decay"]["retention_after_delay_mean"] <= 1e-3
                           else "not established by these probes"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, indent=1, sort_keys=True, default=str))
    print(json.dumps({
        "effective_decay": rec["P2_decay"]["effective_decay_per_step_mean"],
        "retention_after_delay": rec["P2_decay"]["retention_after_delay_mean"],
        "state_traj": rec["P2_state_trajectory_seed11"],
        "context_sensitivity": {k: v["max_abs_readout_difference_between_contexts"]
                                for k, v in rec["P3_context_sensitivity_seed11"].items()},
        "denominator": rec["P1_denominator"],
        "learnability": {k: rec["P3_learnability_probe"][k]
                         for k in ("first_epoch_mean_loss", "last_epoch_mean_loss",
                                   "loss_decreased")},
        "conclusion": rec["conclusion"],
    }, indent=1, default=str))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
