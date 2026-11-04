"""
Diagnostic: why do all ablation_truncated.py configurations give identical results?

Hypothesis: the task requires carrying a cue from t=0 to the response step at
t=delay+2, but the readout only fires on the final timestep, where every
sample has IDENTICAL node features. If the SiLIF state does not retain
sample-specific information, the model can only emit a constant prediction and
every configuration (LP on/off, delay 2/10) becomes indistinguishable.

Checks:
  1. Are the final-timestep node features identical across samples?
  2. Do the model's predictions vary across samples at the final timestep?
  3. Does the SiLIF membrane potential retain sample-specific information?
"""

import os
import sys
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'prototypes'))

from src.core import GraphData
from src.strategies.silif_integration import SiLIFIntegration
from ablation_truncated import generate_cue_delay_data

torch.manual_seed(0)
DEV = 'cpu'

NUM_NODES, NUM_SAMPLES = 20, 60
DELAY = 10

features, targets, adjacency = generate_cue_delay_data(NUM_NODES, NUM_SAMPLES, DELAY, seed=42)
edge_index = adjacency.nonzero().t().contiguous()

print("=" * 70)
print("DIAGNOSTIC: ablation_truncated identical-results cause")
print("=" * 70)

print("\n[1] Sequence structure")
print(f"    features shape: {tuple(features.shape)}  (samples, seq_len, nodes, feats)")
seq_len = features.shape[1]
print(f"    seq_len = {seq_len} = 1 (cue) + {DELAY} (delay) + 1 (response)")
for t in [0, 1, seq_len - 1]:
    f = features[:, t]
    per_sample_identical = torch.allclose(f, f[0].unsqueeze(0).expand_as(f))
    print(f"    t={t:2d}: identical across all samples? {per_sample_identical}")
print(f"    t=0  (cue)      -> carries sample-specific info")
print(f"    t={seq_len-1} (resp) -> {'IDENTICAL across samples' if torch.allclose(features[:, seq_len-1], features[0, seq_len-1].unsqueeze(0).expand_as(features[:, seq_len-1])) else 'varies'}")

print("\n[2] Does a trained model vary its prediction across samples?")
config = {
    'node_feat_dim': 3, 'hidden_dim': 32, 'ssm_state_dim': 32,
    'num_classes': 2, 'ssm_type': 'diagonal', 'threshold': 0.3,
    'surrogate_fn': 'fast_sigmoid', 'surrogate_slope': 25.0,
    'enable_local_plasticity': False, 'plasticity_lr': 1e-3,
}
model = SiLIFIntegration(config)

# Train exactly like ablation_truncated: loss only on the final timestep.
criterion = torch.nn.CrossEntropyLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
split = int(0.8 * NUM_SAMPLES)
train_x, train_y = features[:split], targets[:split]

for epoch in range(20):
    model.train()
    for b in range(0, split, 8):
        x_batch, y_batch = train_x[b:b + 8], train_y[b:b + 8]
        bs = x_batch.size(0)
        spiking_state, continuous_state = model.init_state(bs)
        for t in range(seq_len):
            gd = GraphData(
                node_features=x_batch[:, t],
                edge_index=edge_index.unsqueeze(0).expand(x_batch.size(0), -1, -1),
            )
            output, (spiking_state, continuous_state) = model(
                gd, spiking_state=spiking_state, continuous_state=continuous_state)
            if t == seq_len - 1:
                loss = criterion(output.predictions, y_batch)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()

model.eval()
test_x = features[split:]
with torch.no_grad():
    bs = test_x.size(0)
    spiking_state, continuous_state = model.init_state(bs)
    final_u = None
    final_preds = None
    for t in range(seq_len):
        gd = GraphData(
            node_features=test_x[:, t],
            edge_index=edge_index.unsqueeze(0).expand(test_x.size(0), -1, -1),
        )
        output, (spiking_state, continuous_state) = model(
            gd, spiking_state=spiking_state, continuous_state=continuous_state)
        final_u = spiking_state[0]
        final_preds = output.predictions
    preds = final_preds.argmax(dim=1)

uniq = torch.unique(preds)
print(f"    unique predicted classes across {len(test_x)} test samples: {uniq.tolist()}")
print(f"    prediction distribution: {torch.bincount(preds, minlength=2).tolist()}")
print(f"    membrane potential u spread across samples (std per dim, mean): "
      f"{final_u.std(dim=0).mean().item():.3e}")
print(f"    membrane potential u max-min across samples: "
      f"{(final_u.max(dim=0).values - final_u.min(dim=0).values).mean().item():.3e}")

print("\n[3] Interpretation")
if len(uniq) == 1:
    print("    CONFIRMED: the model emits a CONSTANT prediction for every sample.")
    print("    The final timestep carries no sample-specific information and the")
    print("    SiLIF state does not retain the t=0 cue, so the readout cannot")
    print("    discriminate. Every ablation variant therefore collapses to the")
    print("    same constant predictor -> identical loss and accuracy.")
else:
    print(f"    Model emits {len(uniq)} distinct classes - state does carry information.")
print("=" * 70)
