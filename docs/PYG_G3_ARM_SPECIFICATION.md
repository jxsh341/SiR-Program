# PyG G3 arm specification (FROZEN)

Four arms, two graph engines, two learning rules, one shared task
(`g3-graph-context-delayed-2afc`, digest
`9efd30213f76d1b1ff8d4eab77ce19b7b23fd5fa00e9e71a87170ac9860b5ecb`, contract version 1.1.0).

| arm | graph engine (computes the message passing) | learning rule (updates the parameters) |
|---|---|---|
| **A** | **ALS pure-torch `MessagePassingLayer`** (ALS repo, imported read-only) | **local plasticity** (eligibility-trace edge updates + readout updates, v1.1.0) |
| **B** | **ALS pure-torch `MessagePassingLayer`** | **gradient BPTT** through the graph→pool→SSM→readout stack |
| **C** | **PyG 2.8.1 `MessagePassing`** (`aggr='mean'`) | **gradient BPTT** |
| **D** | **PyG 2.8.1 `MessagePassing`** | **local plasticity** (eligibility-trace edge updates + readout updates, v1.1.0) |

Canonical arm identifiers (as frozen in `prototypes/pyg/b3/contract.py` — these tokens are
the ones the verifier checks against this document):

| arm | graph_engine | learning_rule |
|---|---|---|
| A | als_torch | local_plasticity |
| B | als_torch | gradient_bptt |
| C | pyg | gradient_bptt |
| D | pyg | local_plasticity |

## 1. The contrasts, and what each isolates

| contrast | isolates |
|---|---|
| **B − A** | the learning rule, in the ALS graph engine |
| **C − D** | the learning rule, in the PyG graph engine |
| **C − B** | the graph engine, under gradient learning |
| **D − A** | the graph engine, under local plasticity |

The **interaction** (the learning rule mattering more in one engine) is itself a result and is
reported, not averaged away.

## 2. Why this factorial, and what it protects against

Without the factorial, an apparent advantage could be an artefact of the two engines
computing different things. The safeguard is that **both engines compute the same mean
aggregation over the same graph with the same edge-gate parameterisation** — a property
already measured in G2 (max abs difference vs the NumPy reference ≤ 2.2e-06 in float32) — and
that **each engine's fidelity is re-measured in the same G3 run**, so an engine difference can
never be silently attributed to a learning-rule difference.

This is the direct analogue of BrainPy B3's "simulator quality separable from learning-rule
quality" safeguard, with the terminology corrected: here both "simulators" are graph engines
and the substrate under test is the ALS graph encoder.

## 3. Matching requirements (reported, never assumed)

- **Task information:** identical Poisson streams (context 120 Hz, stimulus 200 Hz,
  background 2 Hz) for every arm, seeded identically.
- **Training/eval exposure:** `TRAIN_STEPS = 2000`, `EVAL_STEPS = 500`, identical protocol.
- **Parameter counts:** trainable and total, reported per arm.
- **Compute budget:** wall time and peak memory per arm.
- **Seeds:** (11, 12, 13, 14, 15) for every arm.
- **Evaluation criteria:** identical behavioural evaluation (choice accuracy in the response
  window, learning curve against the training budget, retention after a delay, stability).

## 4. Supervision accounting

`gradient_bptt` gets the correct answer through a supervised loss; `local_plasticity` learns
from its own eligibility traces. The run reports the information each mechanism receives and
**does not report a gradient win as a learning-mechanism win** under a different information
channel.

## 5. Implementation notes (read-only boundaries)

- The ALS engine imports `artificial_system.models.gnn` from the ALS repo **read-only**; the
  ALS repo, ALS source and the hybrid prototype are **never modified**.
- The PyG engine runs in the isolated venv `.venvs/pyg-recon` (torch 2.6.0+cpu, PyG 2.8.1);
  both engines run **in that same environment** so the comparison is like-for-like.
- Optional compiled extensions (torch-scatter/sparse/cluster/spline_conv, pyg_lib) are
  **ABSENT** on this host; both engines therefore use pure-torch aggregation paths, and that
  constraint is recorded with every result.
- The contract digest is verified before any run; a mismatch refuses the run
  (`prototypes/pyg/b3/verify_contract.py`).

## 6. What G3 cannot do

G3 is a comparison of learning mechanisms over two graph engines in an isolated harness. It
cannot authorise replacing the ALS graph encoder, and it cannot authorise replacing Icarus's
substrate. A positive result identifies where a mechanism helps and at what cost — adoption
would additionally require the adoption-fit gate (G4) and a fresh authorisation.
