"""Option A, end to end: the REAL ALS and the REAL Project Icarus.

This is the experiment the reconnaissance pointed at. It answers one
question with measurements:

    Can the real ALS and the real Icarus be driven together at all, and
    can the ALS actually USE the Icarus's response?

THE OBSTACLE, AND THE WAY AROUND IT
-----------------------------------
The adapter delivers the Icarus's activity to the ALS as
`graph.metadata['icarus_activity']`. The real ALS never reads `metadata`
(measured: `grep icarus_activity` over its src returns nothing), so
against the real ALS that channel is INERT.

Option A therefore delivers the response through a **reserved input
channel**: a node-feature column the experiment harness fills with the
Icarus's activity. The ALS consumes it through its ordinary input path
(`input_proj`), so NO ALS CHANGE IS NEEDED. This is the interim path;
REQ-ALS-1 would replace it with a documented port.

This is why the reserved channel is the honest interim: the ALS treats the
Icarus's response as one more input feature. That is exactly what a
feature-level fusion is, and it makes no claim the ALS does not support.

COSTS, MEASURED
---------------
- the per-trial wall clock of the real substrate (40,290 neurons);
- the information the three-rate reduction discards;
- whether the ALS's prediction actually CHANGES when the Icarus's
  response changes.

The last one is the point. A channel that carries no usable signal would
still "work" end to end.

Run:
    python prototypes/option_a_real_loop.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from src.core import GraphData  # noqa: E402
from src.integration.als_real import load_real_als  # noqa: E402
from src.integration.icarus_real import load_real_icarus  # noqa: E402
from src.integration.protocols import AdapterConfig  # noqa: E402

N_NODES = 4
NODE_NAMES = ("cue", "sugar", "bitter", "readout")
TRIAL_MS = 20.0


def build_graph(als_feature_dim: int, activity: torch.Tensor,
                seed: int) -> GraphData:
    """A graph whose LAST feature column is the reserved Icarus channel.

    The first `als_feature_dim - 1` columns are the task's own features
    (ambiguous on purpose - see the report); the last column carries the
    Icarus's response.
    """
    g = torch.Generator().manual_seed(seed)
    task = torch.randn(N_NODES, als_feature_dim - 1, generator=g)
    feats = torch.cat([task, activity.reshape(N_NODES, 1)], dim=1)
    edges = torch.tensor([[0, 1, 2, 3, 0], [1, 2, 3, 0, 2]], dtype=torch.long)
    return GraphData(node_features=feats, edge_index=edges)


def main() -> None:
    out: Dict[str, Any] = {
        "probe": "option_a_real_loop",
        "note": ("REAL ALS + REAL Project Icarus, trial-granular (Option A). "
                 "Read-only with respect to both external repositories."),
    }

    # ---- build the real substrates ---------------------------------------
    t0 = time.time()
    icarus = load_real_icarus(run="run-007", trial_duration_ms=TRIAL_MS, seed=0)
    out["icarus_build_seconds"] = round(time.time() - t0, 2)
    out["icarus"] = icarus.describe()

    als_feature_dim = 8
    als = load_real_als(node_feature_dim=als_feature_dim, hidden_dim=16,
                        layers=2, state_dim=16, num_actions=2, dt=1.0)

    # ---- cost of one real trial ------------------------------------------
    drive = torch.zeros(1, icarus.num_neurons)
    t0 = time.time()
    frame, _ = icarus.icarus_step(drive)
    per_trial = time.time() - t0
    out["per_trial_seconds"] = round(per_trial, 4)
    out["per_trial_neurons"] = icarus.num_neurons

    # ---- cost of the three-rate reduction --------------------------------
    # A drive that is structured: high on the cue population, mid on
    # sugar, negative on bitter.
    drive = torch.zeros(1, icarus.num_neurons)
    for name, val in (("cue", 4.0), ("sugar", 2.0), ("bitter", -1.0)):
        cols = [icarus.neuron_index[b] for b in icarus.populations[name]]
        if cols:
            drive[0, cols] = val
    icarus.icarus_step(drive)
    out["quantisation"] = {k: v.as_dict()
                            for k, v in icarus.last_quantisation.items()}
    out["delivered_rates_hz"] = dict(icarus.last_rates)

    # ---- does the ALS's prediction CHANGE with the Icarus's response? ---
    # This is the decisive test of the reserved channel. The ALS sees the
    # same task features and a different Icarus response; if its logits
    # do not move, the channel carries nothing.
    als.model.eval()
    zeros = torch.zeros(N_NODES, 1)
    ones = torch.ones(N_NODES, 1) * 5.0
    with torch.no_grad():
        f0, _ = als.als_step(build_graph(als_feature_dim, zeros, seed=1))
        l0 = als.last_logits.clone()
        f1, _ = als.als_step(build_graph(als_feature_dim, ones, seed=1))
        l1 = als.last_logits.clone()
    out["reserved_channel"] = {
        "logits_with_zero_activity": [round(float(v), 6) for v in l0[0]],
        "logits_with_high_activity": [round(float(v), 6) for v in l1[0]],
        "max_abs_logit_change": float((l1 - l0).abs().max().item()),
        "prediction_changed": bool(int(l0.argmax()) != int(l1.argmax())),
        "note": ("The two graphs differ ONLY in the reserved Icarus "
                 "channel. A non-zero logit change means the real ALS "
                 "consumes the Icarus's response."),
    }

    # ---- and does the Icarus's response actually differ between stimuli? --
    # The response must carry information, or the channel is noise.
    responses = []
    for name in ("sugar", "bitter"):
        icarus.reset()
        d = torch.zeros(1, icarus.num_neurons)
        cols = [icarus.neuron_index[b] for b in icarus.populations[name]]
        if cols:
            d[0, cols] = 3.0
        fr, _ = icarus.icarus_step(d)
        responses.append({
            "stimulus": name,
            "total_spikes": float(fr.spikes.sum().item()),
            "nonzero_neurons": int((fr.spikes[0] > 0).sum().item()),
        })
    out["stimulus_responses"] = responses
    out["responses_differ"] = (
        responses[0]["total_spikes"] != responses[1]["total_spikes"]
        or responses[0]["nonzero_neurons"] != responses[1]["nonzero_neurons"]
    )

    # ---- full loop: ALS -> Icarus -> ALS ---------------------------------
    # The ALS's own features drive the Icarus (through the three rates),
    # and the Icarus's response comes back as the reserved channel.
    t0 = time.time()
    icarus.reset()
    activity = torch.zeros(N_NODES, 1)
    for step in range(3):
        graph = build_graph(als_feature_dim, activity, seed=10 + step)
        frame_als, _ = als.als_step(graph)
        drive = torch.nn.functional.linear(
            frame_als.node_features[0, :, :1], torch.ones(1, 1)
        ).reshape(1, -1)                    # ALS's per-node drive
        cols = [icarus.neuron_index[b] for b in icarus.populations["cue"]]
        d = torch.zeros(1, icarus.num_neurons)
        if cols:
            d[0, cols] = float(drive[0, 0].clamp(min=0.0).item())
        fr, _ = icarus.icarus_step(d)
        # the Icarus's response, pooled onto the ALS's nodes by the
        # anatomical correspondence
        per_node = torch.zeros(N_NODES, 1)
        for i, name in enumerate(NODE_NAMES):
            ids = icarus.populations.get(name, [])
            if name == "readout":
                ids = [icarus.readout_neuron]
            js = [icarus.neuron_index[b] for b in ids if b in icarus.neuron_index]
            if js:
                per_node[i, 0] = float(fr.spikes[0, js].sum().item())
        activity = per_node
    out["full_loop"] = {
        "steps": 3,
        "seconds": round(time.time() - t0, 3),
        "activity_per_node_final": [round(float(v), 3) for v in activity[:, 0]],
        "note": ("ALS features -> three population rates -> one Icarus trial "
                 "-> spike counts -> reserved channel -> ALS features."),
    }

    outp = ROOT / "prototypes/results/option_a_real_loop.json"
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps(out, indent=2, default=str))
    print(f"\nwritten: {outp}")


if __name__ == "__main__":
    main()
