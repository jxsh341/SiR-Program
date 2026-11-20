"""PyG G3 — four-arm factorial run (graph engine x learning rule).

Structural twin of prototypes/brainpy/b3/ (the BrainPy B3 factorial). One shared task
(`g3-graph-context-delayed-2afc`), one shared evaluation, four arms:

    A  als_torch  x local_plasticity
    B  als_torch  x gradient_bptt
    C  pyg        x gradient_bptt
    D  pyg        x local_plasticity

Read-only boundaries: the ALS repo is imported, never modified; ALS/Icarus/the hybrid
prototype are untouched; the PyG engine runs in the isolated venv.

The contract digest is verified before any run; a mismatch refuses the run.
Machine-load rule: if a heavy concurrent job is detected (e.g. the V3 experiment), the run
is marked INADMISSIBLE for timing and reports no wall-clock verdict.

Run: .venvs/pyg-recon/Scripts/python.exe prototypes/pyg/b3/run_g3.py [--smoke]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg" / "b3"))
ALS_SRC = Path(r"C:\Users\user\Artificial Learning System\artificial_cns\src")
sys.path.insert(0, str(ALS_SRC))

import contract as C  # noqa: E402

OUT = ROOT / "prototypes" / "results"


# ----------------------------------------------------------------- task inputs
def build_graph(seed: int):
    """Deterministic sparse recurrent graph: ring + seeded extra edges."""
    rng = np.random.default_rng(seed)
    n, e = C.N_NODES, C.N_EDGES
    edges = {(i, (i + 1) % n) for i in range(n)}
    while len(edges) < e:
        a, b = int(rng.integers(0, n)), int(rng.integers(0, n))
        if a != b:
            edges.add((a, b))
    src = np.array([a for a, _ in sorted(edges)], dtype=np.int64)
    dst = np.array([b for _, b in sorted(edges)], dtype=np.int64)
    return src, dst


def poisson_stream(seed: int, steps: int, context: int, stimulus: int) -> np.ndarray:
    """[steps, N_INPUT_CHANNELS] Poisson input, identical for every arm."""
    rng = np.random.default_rng(seed * 1000 + context * 10 + stimulus)
    rates = np.full(C.N_INPUT_CHANNELS, C.BACKGROUND_RATE_HZ)
    rates[context] = C.CONTEXT_RATE_HZ
    rates[2 + stimulus] = C.STIMULUS_RATE_HZ
    active = np.zeros(C.N_INPUT_CHANNELS, dtype=bool)
    active[context] = True
    active[2 + stimulus] = True
    out = np.zeros((steps, C.N_INPUT_CHANNELS), dtype=np.float32)
    for t in range(steps):
        if C.CONTEXT_WINDOW[0] <= t < C.CONTEXT_WINDOW[1]:
            out[t, context] = rng.poisson(C.CONTEXT_RATE_HZ / 1000.0)
            out[t, 2 + stimulus] = rng.poisson(C.BACKGROUND_RATE_HZ / 1000.0)
        elif C.STIMULUS_WINDOW[0] <= t < C.STIMULUS_WINDOW[1]:
            out[t, context] = rng.poisson(C.BACKGROUND_RATE_HZ / 1000.0)
            out[t, 2 + stimulus] = rng.poisson(C.STIMULUS_RATE_HZ / 1000.0)
        else:
            out[t] = rng.poisson(C.BACKGROUND_RATE_HZ / 1000.0)
    return out


def project_inputs(stream: np.ndarray, seed: int) -> np.ndarray:
    """[steps, N_NODES, NODE_FEATURE_DIM] node features via DISJOINT projections.

    v1.1.0 (D4): the context node and the stimulus node receive DISJOINT channel
    projections. The earlier version projected all four channels into one vector and
    wrote the SAME vector to both nodes, so the "context node carries the context
    channels" wording of the contract was false and the context/stimulus distinction
    was never spatially represented.
    """
    rng = np.random.default_rng(seed * 7919 + 13)
    W_ctx = rng.standard_normal((2, C.NODE_FEATURE_DIM)).astype(np.float32)
    W_stim = rng.standard_normal((2, C.NODE_FEATURE_DIM)).astype(np.float32)
    ctx_ch = stream[:, :2] @ W_ctx                    # [steps, feat] context channels
    stim_ch = stream[:, 2:] @ W_stim                  # [steps, feat] stimulus channels
    out = np.zeros((stream.shape[0], C.N_NODES, C.NODE_FEATURE_DIM), dtype=np.float32)
    out[:, C.CONTEXT_NODE, :] = ctx_ch * 0.1          # context node: context channels only
    out[:, C.STIMULUS_NODE, :] = stim_ch * 0.1        # stimulus node: stimulus channels only
    return out


# ------------------------------------------------------------------- engines
class Engine(nn.Module):
    """One message-passing layer + PER-EDGE gate (the frozen contract specifies a
    per-edge gate; an earlier single-scalar version violated it). The two
    subclasses differ ONLY in which aggregation primitive computes the mean."""

    def __init__(self, engine: str, seed: int):
        super().__init__()
        self.engine = engine
        g = torch.Generator().manual_seed(seed)
        self.lin_message = nn.Linear(C.NODE_FEATURE_DIM, C.HIDDEN_DIM)
        self.lin_update = nn.Linear(C.NODE_FEATURE_DIM + C.HIDDEN_DIM, C.HIDDEN_DIM)
        self.gate = nn.Parameter(torch.full((C.N_EDGES,), C.EDGE_GATE_INIT))
        with torch.no_grad():
            for p in (self.lin_message.weight, self.lin_update.weight):
                p.copy_(torch.randn(p.shape, generator=g) * 0.1)
            for p in (self.lin_message.bias, self.lin_update.bias):
                p.zero_()
        if engine == "pyg":
            from torch_geometric.nn import MessagePassing

            class _Agg(MessagePassing):
                def __init__(self):
                    super().__init__(aggr="mean")

                def forward(self, h, edge_index, gate, edge_id):
                    self._gate = gate
                    return self.propagate(edge_index, h=h, edge_id=edge_id)

                def message(self, h_j, h_i, edge_id):
                    return h_j * self._gate[edge_id].unsqueeze(-1)

                def update(self, aggr_out):
                    return aggr_out

            self._agg = _Agg()
        else:
            from artificial_system.models.gnn import scatter_aggregate  # ALS repo, read-only
            self._scatter_aggregate = scatter_aggregate

    def forward(self, h: torch.Tensor, edge_index: torch.Tensor):
        """Returns (updated node states, per-node pre/post activity magnitudes)."""
        src, dst = edge_index[0], edge_index[1]
        edge_id = torch.arange(edge_index.shape[1])
        if self.engine == "pyg":
            h_lin = self.lin_message(h)
            agg = self._agg(h_lin, edge_index, self.gate, edge_id)
        else:
            msg = self.lin_message(h[src]) * self.gate[edge_id].unsqueeze(-1)
            agg = self._scatter_aggregate(msg, dst, h.shape[0], C.AGGREGATION)
        out = self.lin_update(torch.cat([h, agg], dim=-1))
        pre = h.abs().mean(dim=-1)
        post = agg.abs().mean(dim=-1)
        return out, pre, post


class Model(nn.Module):
    """graph engine -> mean pool -> ALS SSM -> 2 readouts (identical across arms)."""

    def __init__(self, engine: str, seed: int):
        super().__init__()
        from artificial_system.models.ssm import StateSpaceModel  # ALS repo, read-only

        self.engine = Engine(engine, seed)
        self.ssm = StateSpaceModel(input_dim=C.HIDDEN_DIM, state_dim=C.SSM_STATE_DIM,
                                   output_dim=C.SSM_STATE_DIM, diagonal=C.SSM_DIAGONAL,
                                   init_decay=C.SSM_INIT_DECAY, nonlinearity=C.SSM_NONLINEARITY)
        self.readout = nn.Linear(C.SSM_STATE_DIM, C.READOUTS)

    def forward(self, feats: torch.Tensor, edge_index: torch.Tensor, state=None):
        """feats: [T, N, F] -> readout: [T, 2]."""
        h, pre, post = self.engine(feats, edge_index)
        z = h.mean(dim=0).unsqueeze(0)                 # [1, hidden]
        y, state = self.ssm.step(z, state)
        return self.readout(y).squeeze(0), state, pre, post


# ------------------------------------------------------------------ learning
def _trial_stream(seed: int, context: int, stimulus: int):
    stream = poisson_stream(seed, C.TOTAL_STEPS, context, stimulus)
    return torch.from_numpy(project_inputs(stream, seed))


def _target(context: int, stimulus: int) -> int:
    return stimulus if context == 0 else 1 - stimulus


def run_episode_grad(model, feats, edge_index, steps: int):
    """Forward through the whole trial WITH gradients retained; returns the mean
    response-window readout and the mean per-edge eligibility (pre x post)."""
    state = None
    logits, elig_edges = [], []
    lo, hi = C.RESPONSE_WINDOW
    src, dst = edge_index[0], edge_index[1]
    for t in range(steps):
        out, state, pre, post = model(feats[t], edge_index, state)
        elig_edges.append(pre[src] * post[dst])
        if lo <= t < hi:
            logits.append(out)
    resp = torch.stack(logits).mean(dim=0) if logits else torch.zeros(C.READOUTS)
    return resp, torch.stack(elig_edges).mean(dim=0)


def run_episode_nograd(model, feats, edge_index, steps: int):
    """Forward WITHOUT gradients; returns the response-window readout, the mean
    per-edge eligibility, and the readout pre/post eligibility.

    v1.1.0 (D2): the readout eligibility is collected here so the LOCAL rule can train
    the decision layer. Without it the local arms could only move the 32 edge gates and
    could never learn the state->choice mapping at all.
    """
    state = None
    logits, elig_edges = [], []
    readout_pre, readout_post = [], []
    lo, hi = C.RESPONSE_WINDOW
    src, dst = edge_index[0], edge_index[1]
    with torch.no_grad():
        for t in range(steps):
            out, state, pre, post = model(feats[t], edge_index, state)
            elig_edges.append(pre[src] * post[dst])
            readout_pre.append(state.abs().mean(dim=0))    # [state_dim]
            readout_post.append(out.abs())                  # [readouts]
            if lo <= t < hi:
                logits.append(out)
    resp = torch.stack(logits).mean(dim=0) if logits else torch.zeros(C.READOUTS)
    # Hebbian outer product pre x post, shaped like readout.weight [readouts, state_dim]
    elig_readout = (torch.stack(readout_pre).mean(dim=0).unsqueeze(1)
                    * torch.stack(readout_post).mean(dim=0).unsqueeze(0)).t()
    return resp, torch.stack(elig_edges).mean(dim=0), elig_readout


def _logits(resp: torch.Tensor) -> torch.Tensor:
    """Scale-invariant logits for the supervised objective (v1.1.1, D5).

    The raw response-window readout has magnitude ~1e-03, so an unnormalised
    cross-entropy has a degenerate shrink-to-uniform optimum: the measured loss fell to
    ln(2) = 0.6931 (the uninformative solution) and never below it, even with 10x the
    learning rate and 20 epochs. Normalising the response makes the decision depend on
    the DIRECTION of the readout instead of its arbitrary scale.
    """
    if not C.LOGIT_NORMALISATION:
        return resp
    norm = resp.norm(p=2).clamp(min=1e-12)
    return resp / norm


def train_gradient(model, seed: int, trial_steps: int, epochs: int,
                   target_fn=None) -> list:
    """Supervised BPTT through graph -> pool -> SSM -> readout (the information
    channel is DIFFERENT from the local rule and is accounted for in the report).

    One epoch = the 4 (context x stimulus) condition trials = 4 x trial_steps graph
    steps, which must equal the frozen TRAIN_STEPS budget."""
    import torch.nn.functional as F

    target_fn = target_fn or _target
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    opt = torch.optim.Adam(model.parameters(), lr=C.GRADIENT_LR)
    curve = []
    epoch_steps = 4 * trial_steps
    assert epoch_steps == C.TRAIN_STEPS, (epoch_steps, C.TRAIN_STEPS)
    for epoch in range(epochs):
        losses, correct, n = 0.0, 0, 0
        for context in (0, 1):
            for stimulus in (0, 1):
                feats = _trial_stream(seed, context, stimulus)
                resp, _ = run_episode_grad(model, feats, edge_index, trial_steps)
                tgt = target_fn(context, stimulus)
                loss = F.cross_entropy(_logits(resp).unsqueeze(0), torch.tensor([tgt]))
                opt.zero_grad()
                loss.backward()
                opt.step()
                losses += float(loss.item())
                correct += int(int(torch.argmax(resp).item()) == tgt)
                n += 1
        curve.append({"epoch": epoch, "mean_loss": losses / n, "accuracy": correct / n})
    return curve


def train_local(model, seed: int, trial_steps: int, epochs: int) -> list:
    """Three-factor local plasticity: eligibility (activity magnitude) x reward
    (correct/incorrect choice) updates the edge gates AND the readout.

    v1.1.0 (D2): the readout update was added. Previously the local rule could only
    move the per-edge gates — and moved them by ~4e-07, i.e. inertly — so the local
    arms were structurally incapable of learning the state->choice mapping, and the
    run measured that incapacity rather than a mechanism difference.
    """
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    curve = []
    epoch_steps = 4 * trial_steps
    assert epoch_steps == C.TRAIN_STEPS, (epoch_steps, C.TRAIN_STEPS)
    for epoch in range(epochs):
        correct, n = 0, 0
        for context in (0, 1):
            for stimulus in (0, 1):
                feats = _trial_stream(seed, context, stimulus)
                resp, elig_edge, elig_readout = run_episode_nograd(model, feats, edge_index,
                                                                  trial_steps)
                tgt = _target(context, stimulus)
                choice = int(torch.argmax(resp).item())
                reward = 1.0 if choice == tgt else -1.0
                # v1.1.1 (D6): Oja-style UNIT-normalised eligibility, so the update
                # magnitude does not depend on the arbitrary scale of the activities.
                # Measured before this fix: the readout moved by ~3e-04 (0.03% of its
                # norm) — an inert update that could not express any decision.
                if C.LOCAL_ELIGIBILITY_NORMALISATION:
                    elig_edge = elig_edge / elig_edge.norm().clamp(min=1e-12)
                    elig_readout = elig_readout / elig_readout.norm().clamp(min=1e-12)
                with torch.no_grad():
                    model.engine.gate += C.LOCAL_LR * reward * elig_edge
                    model.readout.weight += C.LOCAL_READOUT_LR * reward * elig_readout
                correct += int(choice == tgt)
                n += 1
        curve.append({"epoch": epoch, "accuracy": correct / n,
                      "gate_mean": float(model.engine.gate.mean().item()),
                      "gate_std": float(model.engine.gate.std().item()),
                      "readout_w_norm": float(model.readout.weight.norm().item())})
    return curve


def evaluate(model, engine, seed: int, steps: int) -> dict:
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    correct = 0
    # v1.1.0 (D3): the denominator is the number of condition trials ACTUALLY RUN
    # (2 contexts x 2 stimuli = 4). The earlier code divided by 8, halving every
    # reported accuracy and making a chance 0.50 result look like 0.25.
    trials = C.EVAL_TRIALS
    for context in (0, 1):
        for stimulus in (0, 1):
            feats = _trial_stream(seed, context, stimulus)
            target = _target(context, stimulus)
            resp, _, _ = run_episode_nograd(model, feats, edge_index, steps)
            choice = int(torch.argmax(resp).item())
            correct += int(choice == target)
    assert trials == 4, trials
    return {"accuracy": correct / trials, "n_trials": trials,
            "n_correct": correct, "chance_level": C.CHANCE_LEVEL}


def arm_run(engine: str, rule: str, seed: int, trial_steps: int, eval_steps: int,
            epochs: int = C.TRAIN_EPOCHS) -> dict:
    src, dst = build_graph(seed)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0))
    model = Model(engine, seed)
    t0 = time.perf_counter()
    if rule == "gradient_bptt":
        curve = train_gradient(model, seed, trial_steps, epochs)
    else:
        curve = train_local(model, seed, trial_steps, epochs)
    wall = time.perf_counter() - t0
    ev = evaluate(model, engine, seed, eval_steps)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    # in-run fidelity of this engine against the NumPy reference aggregation
    with torch.no_grad():
        h = torch.randn(C.N_NODES, C.NODE_FEATURE_DIM, generator=torch.Generator().manual_seed(seed))
        edge_id = torch.arange(edge_index.shape[1])
        if engine == "pyg":
            h_lin = model.engine.lin_message(h)
            agg = model.engine._agg(h_lin, edge_index, model.engine.gate, edge_id)
        else:
            msg = model.engine.lin_message(h[torch.from_numpy(src)]) * model.engine.gate[edge_id].unsqueeze(-1)
            agg = model.engine._scatter_aggregate(msg, torch.from_numpy(dst), C.N_NODES, C.AGGREGATION)
        import scipy.sparse as sp  # noqa: F401
        msg_ref = (model.engine.lin_message(h[torch.from_numpy(src)])
                   * model.engine.gate[edge_id].unsqueeze(-1)).numpy().astype(np.float64)
        ref = np.zeros((C.N_NODES, C.HIDDEN_DIM))
        np.add.at(ref, dst, msg_ref)
        counts = np.bincount(dst, minlength=C.N_NODES).clip(min=1)
        ref = ref / counts[:, None]
        fid = float(np.max(np.abs(agg.numpy().astype(np.float64) - ref)))
    return {"engine": engine, "learning_rule": rule, "seed": seed,
            "accuracy": ev["accuracy"], "n_correct": ev["n_correct"],
            "n_trials": ev["n_trials"], "chance_level": ev["chance_level"],
            "train_wall_s": wall,
            "trainable_params": trainable, "total_params": total,
            "learning_curve": curve,
            "fidelity_max_abs_diff_vs_numpy_reference": fid,
            "gate_value": float(model.engine.gate.mean().item())}


def heavy_job_running() -> bool:
    """Heavy-job detection via the shared guard (excludes this process, its ancestors
    and the Hermes agent's own gateway processes)."""
    try:
        sys.path.insert(0, str(ROOT / "prototypes" / "pyg"))
        from load_guard import heavy_job_running as _heavy
        return bool(_heavy())
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="tiny budgets; NOT a measurement run")
    args = ap.parse_args()

    # refuse on contract mismatch before anything else
    ver = subprocess.run([sys.executable, str(ROOT / "prototypes" / "pyg" / "b3" / "verify_contract.py")],
                         capture_output=True, text=True, cwd=str(ROOT))
    if ver.returncode != 0:
        print("REFUSED: contract verification failed", ver.stdout, ver.stderr)
        return 2

    admissible = not heavy_job_running()
    seeds = C.SEEDS[:1] if args.smoke else C.SEEDS
    # one trial is always the FULL trial length (the response window is part of the task
    # semantics); a training epoch is 4 such trials = TRAIN_STEPS graph steps
    trial_steps = C.TOTAL_STEPS
    eval_steps = C.EVAL_STEPS
    epochs = 2 if args.smoke else C.TRAIN_EPOCHS

    results = []
    for arm, spec in C.ARMS.items():
        for seed in seeds:
            r = arm_run(spec["graph_engine"], spec["learning_rule"], seed, trial_steps, eval_steps,
                        epochs=epochs)
            r["arm"] = arm
            results.append(r)
            print(f"arm {arm} {spec['graph_engine']:9s} {spec['learning_rule']:16s} "
                  f"seed {seed}: acc={r['accuracy']:.2f} wall={r['train_wall_s']:.2f}s "
                  f"fidelity={r['fidelity_max_abs_diff_vs_numpy_reference']:.2e} "
                  f"curve={[c['accuracy'] for c in r['learning_curve']]}")

    rec = {"gate": "G3", "smoke": args.smoke, "admissible": admissible,
           "admissibility_reason": None if admissible else
               "a heavy concurrent job was detected (V3 experiment running); timing verdicts inadmissible",
           "contract_digest": C.contract_digest(), "contract_version": C.CONTRACT_VERSION,
           "budget": {"trial_steps": trial_steps, "epoch_steps": C.TRAIN_STEPS,
                      "epochs_per_seed": epochs, "eval_steps_per_trial": eval_steps,
                      "seeds": list(seeds)},
           "arms": C.ARMS, "results": results,
           "note": "a smoke run is a code check, not a measurement"}
    OUT.mkdir(parents=True, exist_ok=True)
    name = ("pyg_G3_smoke.json" if args.smoke
            else f"pyg_G3_factorial_v{C.CONTRACT_VERSION.replace('.', '_')}.json")
    (OUT / name).write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps({"admissible": admissible, "arms_run": len(results),
                      "mean_accuracy_by_arm": {a: float(np.mean([r["accuracy"] for r in results
                                                                   if r["arm"] == a]))
                                               for a in C.ARMS}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
