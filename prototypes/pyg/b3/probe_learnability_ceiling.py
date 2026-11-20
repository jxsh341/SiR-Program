"""G3 run-2 learnability-ceiling probe — WHY is every arm at chance?

Read-only diagnostic. It does not modify the contract, the harness or any result file;
it writes only its own probe output.

Why this exists
---------------
G3 run 2 used contract v1.1.0, in which the context demonstrably SURVIVES the delay
(retention 0.362, context sensitivity ~2e-03). Yet all four arms still returned exactly
chance (0.50) with flat learning curves. "Not erased" is not "learnable", so the null
needs an attribution before it can be reported as a mechanism result.

Three ceiling variants, each measured on the live system:

  C1  NO-DELAY, context-dependent target — context and stimulus overlap in time.
      If the gradient arm cannot learn THIS, the bottleneck is representational or
      optimisation, not the delay.
  C2  NO-DELAY, context-INDEPENDENT target — always choose the stimulus.
      If even this trivial mapping fails, the harness/architecture cannot learn a
      two-alternative decision at all, and run 2's null is infrastructural.
  C3  DELAYED, context-dependent target, but with a larger learning rate and more
      epochs — measures whether the frozen budget is simply too small. This is a
      DIAGNOSTIC sensitivity measurement, explicitly NOT a preregistered run and NOT a
      threshold change; it cannot be reported as the G3 result.

Each variant reports the loss trajectory, the evaluation accuracy against the true
chance level (0.50 over 4 two-alternative trials), and the magnitude of the parameter
change, so "the rule cannot move the parameters" is distinguishable from "the rule moves
them but the objective does not improve".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg" / "b3"))

import contract as C  # noqa: E402
from run_g3 import (Model, _target, _trial_stream, build_graph, run_episode_nograd,  # noqa: E402
                    run_episode_grad)

OUT = ROOT / "prototypes" / "results" / f"pyg_G3_learnability_ceiling_v{C.CONTRACT_VERSION.replace('.', '_')}.json"


def _stream_variant(seed: int, context: int, stimulus: int, mode: str) -> torch.Tensor:
    """Node features for one trial.

    mode 'delayed'    : the frozen task (context, then delay, then stimulus).
    mode 'no_delay'  : the stimulus is presented DURING the context window, so the
                        mapping is learnable without any temporal credit assignment.
    """
    from run_g3 import poisson_stream, project_inputs
    stream = poisson_stream(seed, C.TOTAL_STEPS, context, stimulus)
    if mode == "delayed":
        return torch.from_numpy(project_inputs(stream, seed))
    # no-delay: move the stimulus activity into the context window
    stim = np.zeros_like(stream)
    stim[:, 2:] = stream[:, 2:]
    stim[C.CONTEXT_WINDOW[0]:C.CONTEXT_WINDOW[1], 2:] = \
        stream[C.CONTEXT_WINDOW[0]:C.CONTEXT_WINDOW[1], 2:]
    stim[:C.CONTEXT_WINDOW[1], :2] = stream[:C.CONTEXT_WINDOW[1], :2]
    return torch.from_numpy(project_inputs(stim, seed))


def _evaluate(model, seed: int, mode: str, target_fn) -> dict:
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    correct = 0
    n = 0
    for context in (0, 1):
        for stimulus in (0, 1):
            feats = _stream_variant(seed, context, stimulus, mode)
            resp, _, _ = run_episode_nograd(model, feats, edge_index, C.EVAL_STEPS)
            correct += int(int(torch.argmax(resp).item()) == target_fn(context, stimulus))
            n += 1
    return {"accuracy": correct / n, "n_correct": correct, "n_trials": n,
            "chance_level": C.CHANCE_LEVEL}


def gradient_variant(seed: int, mode: str, target_fn, epochs: int, lr: float) -> dict:
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    w0 = model.readout.weight.detach().clone()
    losses, accs = [], []
    for _epoch in range(epochs):
        ep_losses = []
        for context in (0, 1):
            for stimulus in (0, 1):
                feats = _stream_variant(seed, context, stimulus, mode)
                resp, _ = run_episode_grad(model, feats, edge_index, C.EVAL_STEPS)
                tgt = target_fn(context, stimulus)
                loss = F.cross_entropy(resp.unsqueeze(0), torch.tensor([tgt]))
                opt.zero_grad()
                loss.backward()
                opt.step()
                ep_losses.append(float(loss.item()))
        losses.append(float(np.mean(ep_losses)))
        ev = _evaluate(model, seed, mode, target_fn)
        accs.append(ev["accuracy"])
    w1 = model.readout.weight.detach()
    return {"mode": mode, "epochs": epochs, "lr": lr,
            "loss_first": losses[0], "loss_last": losses[-1],
            "loss_decreased": losses[-1] < losses[0],
            "acc_first": accs[0], "acc_last": accs[-1],
            "readout_weight_delta_norm": float((w1 - w0).norm().item()),
            "readout_weight_norm": float(w1.norm().item())}


def local_variant(seed: int, mode: str, target_fn, epochs: int) -> dict:
    """The local rule on the same variants, with its parameter-change magnitude."""
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model("als_torch", seed)
    w0 = model.readout.weight.detach().clone()
    g0 = model.engine.gate.detach().clone()
    accs = []
    for _epoch in range(epochs):
        correct, n = 0, 0
        for context in (0, 1):
            for stimulus in (0, 1):
                feats = _stream_variant(seed, context, stimulus, mode)
                resp, elig_edge, elig_readout = run_episode_nograd(model, feats, edge_index,
                                                                  C.EVAL_STEPS)
                tgt = target_fn(context, stimulus)
                choice = int(torch.argmax(resp).item())
                reward = 1.0 if choice == tgt else -1.0
                with torch.no_grad():
                    model.engine.gate += C.LOCAL_LR * reward * elig_edge
                    model.readout.weight += C.LOCAL_READOUT_LR * reward * elig_readout
                correct += int(choice == tgt)
                n += 1
        accs.append(correct / n)
    w1 = model.readout.weight.detach()
    g1 = model.engine.gate.detach()
    return {"mode": mode, "epochs": epochs,
            "acc_first": accs[0], "acc_last": accs[-1],
            "readout_weight_delta_norm": float((w1 - w0).norm().item()),
            "readout_weight_norm": float(w1.norm().item()),
            "gate_delta_norm": float((g1 - g0).norm().item())}


def main() -> int:
    seed = 11
    ctx_dep = lambda c, s: _target(c, s)          # context-dependent mapping
    ctx_ind = lambda c, s: s                      # always choose the stimulus

    rec = {
        "probe": "G3 run-2 learnability ceiling (diagnostic; NOT a preregistered run)",
        "contract_digest": C.contract_digest(),
        "chance_level": C.CHANCE_LEVEL,
        "C1_no_delay_context_dependent_gradient": gradient_variant(
            seed, "no_delay", ctx_dep, epochs=6, lr=C.GRADIENT_LR),
        "C2_no_delay_context_independent_gradient": gradient_variant(
            seed, "no_delay", ctx_ind, epochs=6, lr=C.GRADIENT_LR),
        "C3_delayed_context_dependent_gradient_high_lr_longer": gradient_variant(
            seed, "delayed", ctx_dep, epochs=20, lr=0.01),
        "C4_delayed_context_dependent_local": local_variant(
            seed, "delayed", ctx_dep, epochs=8),
        "C5_no_delay_context_dependent_local": local_variant(
            seed, "no_delay", ctx_dep, epochs=8),
    }
    c1 = rec["C1_no_delay_context_dependent_gradient"]
    c2 = rec["C2_no_delay_context_independent_gradient"]
    ln2 = float(np.log(2))
    rec["attribution"] = {
        # learning means accuracy ABOVE chance. A loss that merely falls TO ln2 is the
        # uniform/uninformative solution, NOT learning: an earlier version of this probe
        # mis-read "loss decreased" as learning and is corrected here.
        "architecture_can_learn_a_two_alternative_mapping": bool(
            c2["acc_last"] > C.CHANCE_LEVEL),
        "loss_converged_to_uniform_solution": bool(
            abs(c2["loss_last"] - ln2) < 0.02),
        "architecture_can_learn_the_CONTEXT_DEPENDENT_mapping_without_a_delay": bool(
            c1["acc_last"] > C.CHANCE_LEVEL),
        "frozen_budget_is_insufficient_for_the_delayed_task": bool(
            rec["C3_delayed_context_dependent_gradient_high_lr_longer"]["acc_last"]
            > C.CHANCE_LEVEL),
        "local_rule_update_is_inert": bool(
            rec["C4_delayed_context_dependent_local"]["readout_weight_delta_norm"] < 1e-2),
        "interpretation": (
            "if even the context-INDEPENDENT no-delay control cannot exceed chance, the "
            "harness's own learning objective cannot produce a decision at all: the readout "
            "logits are ~1e-3 in magnitude, so cross-entropy has a degenerate "
            "shrink-to-uniform optimum (CE -> ln2) and the local rule's unnormalised "
            "eligibility x reward update is ~0.03% of the weight norm. Both are HARNESS "
            "defects, not mechanism findings: the factorial cannot be interpreted until the "
            "objectives are scale-invariant, and a positive control (the gradient arm must "
            "beat chance on the context-independent calibration task) gates any factorial "
            "verdict."),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, indent=1, sort_keys=True, default=str))
    print(json.dumps({
        "C1_no_delay_ctxdep_grad": {k: c1[k] for k in
                                    ("loss_first", "loss_last", "acc_first", "acc_last",
                                     "readout_weight_delta_norm")},
        "C2_no_delay_ctxindep_grad": {k: c2[k] for k in
                                      ("loss_first", "loss_last", "acc_first", "acc_last",
                                       "readout_weight_delta_norm")},
        "C3_delayed_highlr_grad": {k: rec["C3_delayed_context_dependent_gradient_high_lr_longer"][k]
                                    for k in ("loss_first", "loss_last", "acc_first", "acc_last",
                                              "readout_weight_delta_norm")},
        "C4_delayed_local": {k: rec["C4_delayed_context_dependent_local"][k]
                             for k in ("acc_first", "acc_last", "readout_weight_delta_norm",
                                       "gate_delta_norm")},
        "C5_no_delay_local": {k: rec["C5_no_delay_context_dependent_local"][k]
                              for k in ("acc_first", "acc_last", "readout_weight_delta_norm")},
        "attribution": rec["attribution"],
    }, indent=1, default=str))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
