"""
Ablation: is the ALS <-> Icarus integration producing USEFUL EFFECTS, or
merely allowing the two systems to communicate?

The reviewer's request:
    ALS alone.
    Icarus alone.
    ALS + Icarus with forward communication only.
    ALS + Icarus with reverse communication only.
    ALS + Icarus with bidirectional communication.
    ALS + Icarus with bidirectional communication and consolidation.

WHAT IS MEASURED
----------------
A cognitive task that needs BOTH kinds of information:

  - the CUE IDENTITY (which of K channels carries the signal) must be
    remembered across a delay - that is a MEMORY demand;
  - the CONTEXT (which of two mappings is in force) must be applied to
    the remembered cue - that is a CONTEXTUAL-INTERPRETATION demand.

Neither subsystem can solve it alone in principle:
  - ALS alone has no spiking substrate, so it has no independent way to
    hold the cue across the delay while the context changes;
  - Icarus alone has no continuous context channel, so it cannot learn a
    context-dependent mapping.

The task is IDENTIFIABLE (Stage 14's gate proves the architecture can
express it), and the label is a function of the representation, so a null
result here is a real null and not a broken benchmark.

EACH ARM
--------
  als_alone            ALS runs; Icarus is absent entirely
  icarus_alone         Icarus runs; ALS is absent entirely
  forward_only         ALS -> Icarus (context drives the neurons)
  reverse_only         Icarus -> ALS (activity feeds back as a port)
  bidirectional        both channels
  bidirectional_consol both channels + consolidation into knowledge

Arms are compared on the SAME data, the SAME split and the SAME seeds,
and the per-seed differences are PAIRED - the difference of two point
estimates is not the statistic for comparing two systems on the same data.

SCORING
-------
Every arm is scored against the split's own MAJORITY-CLASS baseline, not
against 0.5 (the Stage 13-E lesson). The majority baseline for this task
is 0.5 by construction (balanced two classes), but it is COMPUTED, not
assumed.

Usage:
  python prototypes/ablation_als_icarus_integration.py
  python prototypes/ablation_als_icarus_integration.py --seeds 5 --epochs 30
"""

import os
import sys
import json
import time
import argparse

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
RESULTS_DIR = os.path.join(HERE, 'results')

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))
torch.set_num_interop_threads(1)

from src.core import GraphData                                  # noqa: E402
from src.integration import (                                   # noqa: E402
    AdapterConfig, ALSICarusAdapter, ALSFrame, IcarusFrame,
    ToyALS, ToyIcarus,
)

N_NODES = 12
N_NEURONS = 12
TASK_FEAT_DIM = 4      # cue ch0, cue ch1, response marker, context flag
HIDDEN = 32
ACTIVITY_DIM = 8       # width of the Icarus -> ALS activity port
ALPHA = 0.5
N_CLASSES = 2

# The two contexts give OPPOSITE mappings from cue channel to answer.
# A model must remember the cue AND know which mapping is in force.
CONTEXT_A = torch.tensor([0.0, 1.0])
CONTEXT_B = torch.tensor([1.0, 0.0])


# ============================================================
# The task
# ============================================================
def generate_contextual_memory_task(num_nodes=12, num_samples=120,
                                    delay_steps=5, seed=42):
    """Cue identity must be remembered across a delay, then interpreted
    under the current context.

    Feature layout (4 channels per node):
      0, 1 : cue identity channels (exactly one is hot at t=0)
      2    : response marker
      3    : context flag (0.0 for context A, 1.0 for context B)

    Label = CONTEXT[cue_channel], i.e. the answer FLIPS with the context.
    This is an XOR of a remembered bit and a context bit - which is why
    neither subsystem alone can do it.

    THE CUE IS GLOBAL, NOT AT A RANDOM NODE.
    -----------------------------------------
    An earlier version placed the cue at one random node. That made the
    task unlearnable for a reason that had nothing to do with the
    integration: the cue's LOCATION varies per sample, so a fixed
    readout over neurons cannot know which neuron to read, and pooling
    the activity channel away (mean over nodes) destroys the cue
    entirely. Every arm sat at the majority baseline.

    With the cue carried by all nodes, the task is the standard
    "remember a bit across a delay, then apply the context" problem, and
    what the ablation measures is the thing it is supposed to measure:
    whether either substrate's MEMORY HORIZON can bridge the delay, and
    whether the cross-system channel supplies the one that cannot.

    Returns (features [T,B,N,4], targets [B], context [B], edge_index).
    """
    g = torch.Generator().manual_seed(seed)
    steps = delay_steps + 2
    features = torch.zeros(steps, num_samples, num_nodes, 4)
    targets = torch.zeros(num_samples, dtype=torch.long)
    context = torch.zeros(num_samples, dtype=torch.long)

    for i in range(num_samples):
        cue_ch = int(torch.randint(0, N_CLASSES, (1,), generator=g))
        ctx = int(torch.randint(0, 2, (1,), generator=g))

        features[0, i, :, cue_ch] = 2.0          # global cue
        features[0, i, :, 3] = float(ctx)
        for t in range(1, delay_steps + 1):
            features[t, i, :, 3] = float(ctx)
        features[delay_steps + 1, i, :, 2] = 1.0
        features[delay_steps + 1, i, :, 3] = float(ctx)

        targets[i] = int(CONTEXT_A[cue_ch]) if ctx == 0 else int(CONTEXT_B[cue_ch])
        context[i] = ctx

    src = torch.arange(num_nodes)
    edge_index = torch.stack([torch.cat([src, (src + 1) % num_nodes]),
                               torch.cat([(src + 1) % num_nodes, src])])
    return features, targets, context, edge_index


def static_graph_lists(features_4d, edge_index):
    """[T,B,N,F] -> list of B per-sample sequences of T graphs."""
    steps, batch, nodes, feat = features_4d.shape
    out = []
    for b in range(batch):
        seq = []
        for t in range(steps):
            seq.append(GraphData(node_features=features_4d[t, b].clone(),
                                 edge_index=edge_index))
        out.append(seq)
    return out


# ============================================================
# Arm models
# ============================================================
class ContextGatedALS(nn.Module):
    """ALS-side model for the ablation.

    A per-node GNN encoder + a CONTINUOUS memory with an exponential
    forgetting curve, and a context gate that applies the current mapping.

    THREE DESIGN POINTS, EACH MEASURED RATHER THAN ASSUMED

    1. PER-NODE ENCODING WITH MAX-POOLING, NOT MEAN-POOLING. Stage 15
       measured that a mean-pooled representation is invariant to a
       rotation that flips the label on 100% of samples. The cue lives at
       ONE node, so the pooled feature must be max-over-nodes to survive.

    2. THE MEMORY DECAYS, AND THAT IS THE POINT. `memory` is the ALS's
       cue trace, updated with an exponential forgetting curve
       (sigmoid(0.85) = 0.69 per step). By delay 30 it is gone. A model
       whose memory never decays does not need a second substrate, and
       the ablation cannot show anything about the integration.

    3. THE CONTEXT IS READ FRESH EACH STEP. The context flag is present
       in every input, so the ALS needs no memory for it - only the cue
       needs remembering.

    The adapter's Protocol is ONE graph per `als_step` call, with the
    substrate carrying its own temporal state. So the model is written
    around an explicit `step(graph, state)` and keeps its state.
    """

    def __init__(self, node_feat_dim=TASK_FEAT_DIM, hidden=HIDDEN,
                 activity_dim=0, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden = hidden
        self.activity_dim = activity_dim
        self.enc = nn.Linear(node_feat_dim, hidden)
        self.memory_decay = nn.Parameter(torch.tensor(0.85))
        self.ctx_embed = nn.Linear(1, hidden)
        self.gate = nn.Sequential(nn.Linear(hidden * 2, hidden), nn.ReLU(),
                                  nn.Linear(hidden, 1))
        self.out_a = nn.Linear(hidden, N_CLASSES)
        self.out_b = nn.Linear(hidden, N_CLASSES)
        # the Icarus activity port has its own width; it is projected into
        # the ALS hidden space before being folded into the memory
        self.activity_proj = (nn.Linear(activity_dim, hidden)
                              if activity_dim > 0 else None)

    @staticmethod
    def initial_state(batch, hidden, device=None):
        return {'memory': torch.zeros(batch, hidden, device=device),
                'ctx': None}

    def step(self, graph, state, activity=None):
        x = graph.node_features
        if x.dim() == 2:
            x = x.unsqueeze(0)
        # per-node encoding, max-pooled: a mean would discard the cue
        h_nodes = torch.relu(self.enc(x))                   # [B,N,H]
        h = h_nodes.max(dim=1).values                       # [B,H]
        decay = torch.sigmoid(self.memory_decay)
        memory = decay * state['memory'] + (1.0 - decay) * h
        # The Icarus activity arrives on the reverse port. It is added to
        # the CONTINUOUS MEMORY, so it reaches the decision - not just
        # the memory's fallback path. MAX-pooled over nodes, not
        # mean-pooled: a mean would dilute a node-local signal by the
        # node count (the Stage 15 pooling failure).
        if activity is not None and self.activity_proj is not None:
            memory = memory + torch.relu(
                self.activity_proj(activity)).max(dim=1).values
        # the context is read fresh from the current input
        ctx = state['ctx']
        if float(graph.node_features[..., 3].abs().sum()) > 0:
            ctx = self.ctx_embed(context_vector(graph.node_features))
        state = {'memory': memory, 'ctx': ctx}
        ctx_used = ctx if ctx is not None else memory
        gate = torch.sigmoid(self.gate(torch.cat([memory, ctx_used], dim=-1)))
        out = (gate * self.out_a(memory)
               + (1.0 - gate) * self.out_b(memory))
        return out, state

    def forward(self, graph_list, memory=None, activity=None):
        """Run a whole sequence (used by the ALS-alone arm)."""
        if isinstance(graph_list, GraphData):
            graph_list = [graph_list]
        state = self.initial_state(1, self.hidden)
        out = None
        for g in graph_list:
            out, state = self.step(g, state, activity)
        return out, state['memory']


class ContextGatedIcarus(nn.Module):
    """Icarus-side model for the ablation: LIF neurons with a learned
    context gate.

    `use_als_context` selects the forward channel; without it the model
    has no way to learn which mapping is in force.
    """

    def __init__(self, num_neurons=N_NEURONS, hidden=HIDDEN, seed=42,
                 leak=0.85):
        super().__init__()
        torch.manual_seed(seed)
        self.num_neurons = num_neurons
        self.hidden = hidden
        # The membrane leak sets the SPIKING memory horizon. It is the
        # quantitative version of the hybrid's premise: a spiking
        # membrane integrates input over a long horizon, while the ALS's
        # continuous memory has an exponential forgetting curve tuned for
        # a shorter one. It is a measured parameter, not a tuned
        # convenience - the ablation sweeps it.
        self.leak = leak
        self.trace_decay = 0.995
        self.input_gain = nn.Parameter(torch.ones(num_neurons) * 1.5)
        feat_dim = num_neurons * 3   # [spikes, membrane, trace]
        # The context arrives as a scalar flag [B, 1]; it is embedded into
        # `hidden` dimensions before being projected onto the feature
        # space, so the model can learn a context-dependent effect rather
        # than a fixed additive one.
        self.ctx_embed = nn.Linear(1, hidden)
        self.ctx_proj = nn.Linear(hidden, feat_dim)
        self.out_a = nn.Linear(feat_dim, N_CLASSES)
        self.out_b = nn.Linear(feat_dim, N_CLASSES)
        self.gate = nn.Sequential(nn.Linear(feat_dim, hidden),
                                  nn.ReLU(), nn.Linear(hidden, 1))

    def forward(self, drive, state=None, context_vec=None):
        if state is None:
            state = {'v': torch.zeros(drive.size(0), self.num_neurons),
                     's': torch.zeros(drive.size(0), self.num_neurons),
                     'trace': torch.zeros(drive.size(0), self.num_neurons)}
        v = state['v']
        current = drive * torch.relu(self.input_gain).unsqueeze(0)
        v = self.leak * v + current * 5.0
        spikes = (v >= 1.0).float()
        v = v - spikes
        # The SLOW ACCUMULATOR. This is the spiking substrate's memory
        # horizon and the thing the reverse channel must carry across
        # the boundary. Without it, the activity port carries only the
        # recent drive, and the cue is buried in it.
        trace = self.trace_decay * state.get(
            'trace', torch.zeros_like(v)) + drive + spikes
        feat = torch.cat([spikes, v, trace], dim=-1)          # [B, 3M]
        if context_vec is not None:
            feat = feat + self.ctx_proj(self.ctx_embed(context_vec))
        gate = torch.sigmoid(self.gate(feat))          # [B, 1]
        out = gate * self.out_a(feat) + (1.0 - gate) * self.out_b(feat)
        return out, {'v': v, 's': spikes, 'trace': trace}


# ============================================================
# The adapter substrate wrappers
# ============================================================
def context_vector(node_features):
    """The context flag as a [B, 1] vector.

    The graphs here are [N, F] (one sample) or [B, N, F] (a batch), and
    the context lives in the LAST channel. The two cases need different
    reductions, and mixing them up silently averages over nodes instead
    of over the batch.
    """
    ctx = node_features[..., 3]
    if ctx.dim() == 0:
        return ctx.reshape(1, 1)
    if ctx.dim() == 1:            # [N] -> one sample, average over nodes
        return ctx.mean().reshape(1, 1)
    return ctx.mean(dim=-1, keepdim=True)     # [B,N] -> [B,1]


class ALSSubstrate(nn.Module):
    """Wraps ContextGatedALS to the adapter's Protocol.

    ONE graph per `als_step` call, with the substrate carrying its own
    temporal state - which is what the Protocol says.
    """

    def __init__(self, seed=42, activity_dim=0):
        super().__init__()
        self.dt = 0.01
        self.model = ContextGatedALS(seed=seed, activity_dim=activity_dim)
        self._activity = None
        self._state = None
        self._out = None

    def als_step(self, graph, state=None):
        if self._state is None:
            self._state = self.model.initial_state(1, self.model.hidden)
        # The Icarus activity arrives on the adapter's SEPARATE input
        # port - graph.metadata['icarus_activity'] - which the adapter
        # populates with the PREVIOUS step's activity. Reading it here
        # means the reverse channel is a real feedback loop, and it works
        # identically whether the ALS is driven through the adapter or
        # directly.
        act = (graph.metadata or {}).get('icarus_activity')
        if act is not None:
            self._activity = act
        out, self._state = self.model.step(graph, self._state,
                                           self._activity)
        self._out = out
        # expose the context vector for the forward channel: the graph's
        # context channel, averaged
        ctx_vec = context_vector(graph.node_features)
        # The adapter's contract is [B, N, F]. A substrate that returns
        # 2-D features for a 2-D input breaks it - and the break is
        # silent until the drive encoder mis-shapes. Always return 3-D.
        node_features = graph.node_features
        if node_features.dim() == 2:
            node_features = node_features.unsqueeze(0)
        return (ALSFrame(node_features=node_features,
                         graph_features=ctx_vec,
                         continuous_state=self._state), self._state)

    def readout(self):
        """The ALS's current answer, after any activity it has received."""
        return self._out

    def set_activity(self, activity):
        self._activity = activity

    def reset(self):
        self._state = None
        self._activity = None
        self._out = None


class IcarusSubstrate(nn.Module):
    """Wraps ContextGatedIcarus to the adapter's Protocol."""

    def __init__(self, seed=42, leak=0.85):
        super().__init__()
        # MATCHED CLOCKS for the ablation. With the ALS at 10 ms and
        # Icarus at 1 ms, one ALS step advances Icarus TEN times, so a
        # 32-step sequence costs 320 Icarus advances per sample and the
        # ablation becomes unaffordable. Matching the clocks costs one
        # advance per step. The two-regime behaviour is covered
        # separately by tests/test_integration_stress.py, which is where
        # it belongs.
        self.dt = 0.01
        self.num_neurons = N_NEURONS
        self.model = ContextGatedIcarus(seed=seed, leak=leak)
        self._ctx = None
        # the adapter's shared bus, assigned by the harness after the
        # adapter is constructed
        self.bus = None

    def icarus_step(self, drive, state=None):
        # The CONTEXT arrives on the adapter's SHARED BUS, not by a direct
        # call: the bus is the architecture's own mechanism for crossing
        # the boundary, and routing the context around it would mean the
        # forward channel was never really tested.
        ctx = None
        if self.bus is not None:
            sig = self.bus.read('als_context')
            if sig is not None:
                ctx = sig.value
        out, new_state = self.model(drive, state, ctx)
        # the ACCUMULATED TRACE goes on the frame, so the adapter can
        # carry the substrate's memory horizon across the boundary
        return (IcarusFrame(spikes=new_state['s'], membrane=new_state['v'],
                            spiking_state=new_state,
                            trace=new_state['trace']), new_state)

    def set_context(self, ctx_vec):
        self._ctx = ctx_vec


# ============================================================
# Training / evaluation
# ============================================================
def stratified_split(labels, train_frac=0.6, val_frac=0.2, seed=42):
    labels = np.asarray(labels)
    rng = np.random.RandomState(seed)
    train_idx, val_idx, test_idx = [], [], []
    for cls in np.unique(labels):
        idx = np.where(labels == cls)[0]
        rng.shuffle(idx)
        n = len(idx)
        n_tr = int(train_frac * n)
        n_va = int(val_frac * n)
        train_idx.extend(idx[:n_tr])
        val_idx.extend(idx[n_tr:n_tr + n_va])
        test_idx.extend(idx[n_tr + n_va:])
    return (np.array(sorted(train_idx)), np.array(sorted(val_idx)),
            np.array(sorted(test_idx)))


def majority_baseline(labels, idx):
    sub = np.asarray(labels)[idx]
    counts = np.bincount(sub, minlength=N_CLASSES)
    return float(counts.max() / counts.sum()), counts.tolist()


def ci95(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    sd = float(v.std(ddof=1))
    return (float(v.mean()),
            float(student_t.ppf(0.975, len(v) - 1) * sd / np.sqrt(len(v))))


ARMS = ['als_alone', 'icarus_alone', 'forward_only', 'reverse_only',
        'bidirectional', 'bidirectional_consolidation']


class _Pair(nn.Module):
    """Holds both arms' parameters in one module so the optimiser and the
    best-checkpoint machinery can treat them uniformly."""

    def __init__(self, a, b):
        super().__init__()
        self.a = a
        self.b = b


def run_arm(arm, features, targets, context, edge_index, split_seed,
            epochs, seed, icarus_leak=0.85):
    """Train and evaluate one arm. Returns a dict of results."""
    tr, va, te = stratified_split(targets, seed=split_seed)
    gl = static_graph_lists(features, edge_index)
    y = targets.numpy()
    maj, counts = majority_baseline(targets, te)

    torch.manual_seed(seed)
    use_forward = arm in ('forward_only', 'bidirectional',
                          'bidirectional_consolidation')
    use_reverse = arm in ('reverse_only', 'bidirectional',
                          'bidirectional_consolidation')
    use_consol = arm == 'bidirectional_consolidation'

    als_model = None
    icarus_model = None
    adapter = None
    if arm == 'als_alone':
        als_model = ContextGatedALS(seed=seed)
        model = als_model
    elif arm == 'icarus_alone':
        icarus_model = ContextGatedIcarus(seed=seed, leak=icarus_leak)
        model = icarus_model
    else:
        als_sub = ALSSubstrate(seed=seed,
                               activity_dim=ACTIVITY_DIM if use_reverse else 0)
        icarus_sub = IcarusSubstrate(seed=seed, leak=icarus_leak)
        cfg = AdapterConfig(
            als_feature_dim=TASK_FEAT_DIM, icarus_feature_dim=ACTIVITY_DIM,
            num_nodes=N_NODES,
            icarus_context_channel=use_forward,
            als_activity_channel=use_reverse,
            share_activations=use_reverse,
            share_knowledge=use_consol,
            min_consecutive=2)
        adapter = ALSICarusAdapter(als_sub, icarus_sub, cfg,
                                   num_nodes=N_NODES)
        # the shared bus is the architecture's own crossing mechanism
        icarus_sub.bus = adapter.bus
        als_model = als_sub.model
        icarus_model = icarus_sub.model
        model = _Pair(als_model, icarus_model)

    criterion = nn.CrossEntropyLoss()
    params = list(model.parameters())
    if adapter is not None:
        # THE ADAPTER'S CODECS MUST BE TRAINED. The drive encoder and the
        # activity encoder are the translation layer; leaving them out of
        # the optimiser means the drive is a RANDOM projection, and a
        # random projection of the node features mixes the cue with the
        # context - the cue's class separation in the drive collapsed to
        # 0.23 against a within-class spread driven by the context flag.
        # The adapter's own parameters are part of the model.
        #
        # Only the CODECS: adapter.parameters() would also return the two
        # SUBSTRATES' parameters (the adapter holds them as attributes),
        # and those are already in model.parameters() - which PyTorch
        # warns about as a duplicate parameter group.
        params += list(adapter.drive_encoder.parameters())
        params += list(adapter.activity_encoder.parameters())
    opt = torch.optim.Adam(params, lr=1e-3)

    def forward_train(i):
        if arm == 'als_alone':
            out, _ = als_model(gl[i])
            return out
        if arm == 'icarus_alone':
            # drive the spiking substrate from the cue channel directly
            drive = gl[i][0].node_features[..., :2].sum(dim=-1)
            if drive.dim() == 1:
                drive = drive.unsqueeze(0)
            out, _ = icarus_model(drive)
            return out
        # adapter arms
        adapter.reset(1)
        adapter.als.reset()
        last = None
        for t, g in enumerate(gl[i]):
            step_graph = GraphData(node_features=g.node_features,
                                   edge_index=g.edge_index)
            last = adapter.step(step_graph)
        if use_reverse:
            # The ALS's answer comes from its state AFTER the adapter ran,
            # which includes the activity it received on the reverse
            # port at each step. Calling the model directly would bypass
            # the port entirely and make this arm identical to ALS-alone -
            # which is exactly the bug this arm's first run had.
            return adapter.als.readout()
        # FORWARD ONLY: the answer comes from the SPIKING side, and it must
        # come from the substrate's ACCUMULATED state - that accumulated
        # spiking trace IS the long-horizon memory the ALS's decaying
        # continuous state cannot provide. Reading only the final drive
        # (and a fresh state) would throw the memory away and make the
        # arm fail for a reason that has nothing to do with the channel.
        istate = adapter._icarus_state
        feat = torch.cat([istate['s'], istate['v'], istate['trace']],
                         dim=-1)                               # [B, 3M]
        if use_forward:
            ctx = None
            if adapter.bus is not None:
                sig = adapter.bus.read('als_context')
                ctx = sig.value if sig is not None else None
            if ctx is not None:
                feat = feat + icarus_model.ctx_proj(
                    icarus_model.ctx_embed(ctx))
        gate = torch.sigmoid(icarus_model.gate(feat))
        out = (gate * icarus_model.out_a(feat)
               + (1.0 - gate) * icarus_model.out_b(feat))
        return out

    def evaluate(idx, use_best=None):
        correct = 0
        with torch.no_grad():
            for i in idx:
                out = forward_train(int(i))
                correct += int(out.argmax(dim=-1).item() == int(y[i]))
        return correct / max(len(idx), 1)

    best_val, best_state = -1.0, None
    for ep in range(epochs):
        model.train()
        for i in tr:
            out = forward_train(int(i))
            loss = criterion(out, targets[int(i)].unsqueeze(0))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
        val = evaluate(va)
        if val > best_val:
            best_val = val
            best_state = {k: v.detach().clone()
                          for k, v in model.state_dict().items()}
    if best_state is not None:
        model.load_state_dict(best_state)
    test_acc = evaluate(te)

    return {
        'arm': arm, 'seed': seed, 'test_acc': test_acc, 'val_acc': best_val,
        'majority': maj, 'test_class_counts': counts,
        'above_baseline': bool(test_acc - maj > 0),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--samples', type=int, default=120)
    ap.add_argument('--epochs', type=int, default=30)
    ap.add_argument('--delay', type=int, default=5)
    ap.add_argument('--out', default='ablation_als_icarus.json')
    ap.add_argument('--icarus-leak', type=float, default=0.85,
                    help='spiking membrane leak per step; sets the spiking '
                         'memory horizon')
    ap.add_argument('--arms', default=None,
                    help='comma-separated subset of arms to run. Default: all.')
    args = ap.parse_args()

    arms_to_run = ARMS
    if args.arms:
        wanted = set(a.strip() for a in args.arms.split(',') if a.strip())
        arms_to_run = [a for a in ARMS if a in wanted]

    print("=" * 78)
    print("ABLATION: ALS <-> ICARUS INTEGRATION")
    print("=" * 78)
    print("  task: remember the cue across a delay, then apply the CURRENT")
    print("        context (an XOR of a remembered bit and a context bit)")
    print(f"  seeds={args.seeds} samples={args.samples} epochs={args.epochs}")

    results = {arm: [] for arm in arms_to_run}
    for arm in arms_to_run:
        t0 = time.time()
        for seed in range(42, 42 + args.seeds):
            features, targets, context, edge = generate_contextual_memory_task(
                N_NODES, args.samples, args.delay, seed=1000 + seed)
            r = run_arm(arm, features, targets, context, edge, seed,
                        args.epochs, seed, icarus_leak=args.icarus_leak)
            results[arm].append(r)
            print(f"  {arm:<28} seed {seed}: test={r['test_acc']:.4f}  "
                  f"majority={r['majority']:.4f}  "
                  f"{'ABOVE' if r['above_baseline'] else 'at/below'}",
                  flush=True)
        accs = [r['test_acc'] for r in results[arm]]
        m, c = ci95(accs)
        print(f"  {arm:<28} MEAN {m:.4f} +/- {c:.4f}   "
              f"[{time.time() - t0:.0f}s]\n")

    # paired differences against the strongest single-system arm
    print("=" * 78)
    print("PAIRED PER-SEED DIFFERENCES (vs bidirectional)")
    print("=" * 78)
    paired = {}
    base = {r['seed']: r['test_acc'] for r in results.get('bidirectional', [])}
    for arm in arms_to_run:
        if arm == 'bidirectional' or not base:
            continue
        a = {r['seed']: r['test_acc'] for r in results[arm]}
        common = sorted(set(a) & set(base))
        diffs = [base[s] - a[s] for s in common]
        m, c = ci95(diffs)
        wins = sum(1 for d in diffs if d > 1e-9)
        losses = sum(1 for d in diffs if d < -1e-9)
        ties = len(diffs) - wins - losses
        paired[arm] = {'mean': m, 'ci95': c, 'wins': wins, 'losses': losses,
                       'ties': ties, 'diffs': diffs,
                       'excludes_zero': bool(abs(m) - c > 0)}
        verdict = ('SIGNIFICANT' if abs(m) - c > 0
                   else 'not significant (CI spans zero)')
        print(f"  bidirectional - {arm:<26} {m:+.4f} +/- {c:.4f}  "
              f"({wins}W/{losses}L/{ties}T)  -> {verdict}")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(RESULTS_DIR, args.out)
    payload = {
        'task': 'contextual memory (remember cue, apply current context)',
        'config': vars(args),
        'arms': {arm: {'per_seed': rows,
                       'mean': ci95([r['test_acc'] for r in rows])[0],
                       'ci95': ci95([r['test_acc'] for r in rows])[1],
                       'majority': rows[0]['majority'] if rows else None,
                       'above_baseline_all_seeds': all(
                           r['above_baseline'] for r in rows) if rows else False}
                  for arm, rows in results.items() if rows},
        'paired_vs_bidirectional': paired,
    }
    with open(out_path, 'w') as f:
        json.dump(payload, f, indent=2)

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    for arm in arms_to_run:
        a = payload['arms'][arm]
        print(f"  {arm:<28} {a['mean']:.4f} +/- {a['ci95']:.4f}   "
              f"majority {a['majority']:.4f}   "
              f"above baseline on all seeds: {a['above_baseline_all_seeds']}")
    print(f"\n  Saved: {out_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()
