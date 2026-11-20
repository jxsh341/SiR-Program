# PyG G3 task contract (FROZEN)

**Task:** `g3-graph-context-delayed-2afc` v1.1.0 — a context-dependent delayed
two-alternative forced choice on a sparse recurrent **graph** substrate.

This document and `prototypes/pyg/b3/contract.py` are the single source of truth. The
contract digest (SHA-256 over the frozen constants **and** the module source) is recorded in
the preregistration manifest; if the code and this document disagree, the run is refused
(`prototypes/pyg/b3/verify_contract.py` recomputes it and refuses on mismatch).

**contract digest:** `9efd30213f76d1b1ff8d4eab77ce19b7b23fd5fa00e9e71a87170ac9860b5ecb`
(contract version 1.1.0)

**Amendment history:**

| version | digest | change |
|---|---|---|
| 1.0.0 | `a039816bae54aebbd0c44b0baaffc707b29355600054fc01389f11e836f88e3c` | initial freeze |
| 1.0.1 | `915aee58219e74928bad732cd2a4001ff0bc4246d8bd838126623e993d79b8ed` | the budget unit was ambiguous: `TRAIN_STEPS`/`EVAL_STEPS` are now defined as **graph steps**, not trials, and the number of training epochs per seed is an explicit constant (`TRAIN_EPOCHS = 8`) |
| 1.1.0 | `9efd30213f76d1b1ff8d4eab77ce19b7b23fd5fa00e9e71a87170ac9860b5ecb` | **task/harness validity amendment** after G3 run 1 measured exactly chance in every arm: the delay was 200 steps against an SSM decay of 0.900/step (context retention 7.06e-10 — the context was erased before the stimulus arrived), the local rule could only move 32 inert edge gates and never the readout, the accuracy denominator was 8 for 4 trials, and the two input nodes received identical projections |

### 1.0.1 amendment — budget unit (pre-execution)

No threshold, acceptance criterion or decision rule was changed by the amendment. The reason
was concrete: under the v1.0.0 wording the runner passed `TRAIN_STEPS = 2000` as the
**per-trial length**, but a trial is only 500 graph steps long, so the real run would have
raised an `IndexError` before producing anything. The unit was made explicit rather than the
number being altered to fit.

### 1.1.0 amendment — task/harness validity (run 1 retained as INVALID)

**G3 run 1 is retained in full as INVALID — it is not a mechanism result and must not be
cited as one.** A validity probe (`prototypes/pyg/b3/probe_run1_validity.py`,
result `prototypes/results/pyg_G3_run1_validity_probe.json`) measured four defects in the
task/harness, none in either candidate mechanism:

| id | defect | measured value |
|---|---|---|
| **D1** | **temporal horizon** — the delay exceeded the SSM's memory horizon | effective decay 0.900/step; retention over the 200-step delay **7.06e-10**; state trajectory 5.8e-03 (context end) → **1.5e-07** (delay midpoint) → 4.3e-03 (response, stimulus-driven) |
| **D2** | **local arm structurally incapable** — it could not train the decision layer | the local rule moved only 32 per-edge gates, by ~4e-07 (inert); the readout was never updated, while the gradient arm updated all 1410 parameters |
| **D3** | **accuracy denominator** — 4 trials divided by 8 | reported 0.25 where the true chance level over 4 two-alternative trials is **0.50**; every arm scored exactly 2/4 |
| **D4** | **node projection** — both nodes received the same mixed features | the "context node carries the context channels" wording below was false |

A null across **both** learning rules **and** both engines is a property of the task design,
not a mechanism comparison — and D1 means the task was unsolvable by *any* mechanism.

The amendment fixes the task, it does not relax a threshold: **no acceptance criterion, seed,
arm, contrast, decision rule or reported threshold was changed.** Specifically:

- `DELAY_WINDOW` shortened to 100 steps and `SSM_INIT_DECAY` raised to 0.99, giving a
  retention of **0.366** over the delay. The context now *survives* the delay, so both
  mechanism families face a solvable task that still requires holding context. (The ALS SSM's
  `max_radius` is 0.99, so 0.99 is the slowest decay the component supports.)
- the **local rule may now train the readout** (eligibility × reward, `LOCAL_READOUT_LR =
  0.05`), so both arms can express the state→choice mapping. This is a *matching* correction:
  the gradient arm always had access to the readout.
- the evaluation denominator is the number of trials actually run (`EVAL_TRIALS = 4`), with
  `CHANCE_LEVEL = 0.5` an explicit constant.
- the context node and the stimulus node receive **disjoint** channel projections.

Run 1's result file (`prototypes/results/pyg_G3_factorial.json`) is retained unchanged and
is labelled INVALID by this amendment; run 2 is written to a separate file.


## 1. Why this task

A context cue is presented, then a delay with no input, then a stimulus, then a response
window. The correct choice depends on the **context**, which flips the stimulus-to-choice
mapping. The network must hold the context across the delay.

This is the same task family as the BrainPy B3 contract, on a graph substrate, because both
mechanism families can plausibly solve it: a local mechanism can store the context in
recurrent edge/activity state, and a gradient-trained graph network can solve it with
backpropagation-through-time. A task only one family can solve would measure capability, not
mechanism.

## 2. Structure (frozen constants)

| element | specification |
|---|---|
| dt | 1.0 ms per graph step |
| context window | steps 0–50 (Poisson 120 Hz on the active context channel) |
| delay window | steps 50–150, **no input** |
| stimulus window | steps 150–250 (Poisson 200 Hz on the active stimulus channel) |
| response window | steps 250–350 (readout activity counted here) |
| inter-trial | steps 350–500 (silence) |
| total steps | 500 |
| input channels | 4: `[context_0, context_1, stimulus_0, stimulus_1]` |
| background | Poisson 2 Hz on every channel at every step |
| graph | `N_NODES = 16`, `N_EDGES = 32` (sparse recurrent ring + seeded extra edges), `NODE_FEATURE_DIM = 8` |
| message passing | `N_MESSAGE_LAYERS = 1`, `HIDDEN_DIM = 16`, aggregation `mean` (**identical semantics in both engines** — this is the quantity G2 verified) |
| edge gate | per-edge scalar, initialised to `EDGE_GATE_INIT = 1.0`; the parameter both learning rules may modify |
| temporal component | ALS-style SSM in **every** arm: `SSM_STATE_DIM = 16`, diagonal, init decay 0.99, tanh nonlinearity |
| readouts | 2 (choice 0, choice 1) |
| behaviour | choice = argmax(readout activity in the response window) |
| correctness | choice == target |
| target rule | target = stimulus when context == 0, else 1 − stimulus |
| learning | `local_plasticity` (trace decay 0.9, lr 0.01, readout lr 0.05) and `gradient_bptt` (lr 0.001) |
| budgets | `TRAIN_STEPS = 2000` **graph steps per training epoch** (= the 4 condition trials × 500 steps); `EVAL_STEPS = 500` graph steps per evaluation trial (one full trial); `TRAIN_EPOCHS = 8` training epochs per seed (8 learning-curve points) |
| evaluation | `EVAL_TRIALS = 4` condition trials (context × stimulus); `CHANCE_LEVEL = 0.5` |
| node assignment | `CONTEXT_NODE = 0` receives the context channels, `STIMULUS_NODE = 8` receives the stimulus channels (disjoint projections) |
| seeds | (11, 12, 13, 14, 15) |

## 3. What is identical across arms, and what is not

Identical in every arm: the task, the Poisson input streams (context, stimulus, background),
the graph, the node features, the edge-gate parameterisation, the SSM temporal component, the
readout structure, the training/evaluation protocol, the seeds and the behavioural evaluation.

Different by design: **the graph engine** (ALS pure-torch `MessagePassingLayer` vs PyG 2.8.1
`MessagePassing`, both computing the same mean aggregation) and **the learning rule**
(eligibility-trace local plasticity vs gradient BPTT). Nothing else varies.

## 4. The design correction this study does NOT need (recorded for contrast)

The BrainPy B3 factorial had to be corrected before execution: a "NumPy/SciPy LIF + BPTT"
arm is not implementable, because neither NumPy nor SciPy provides autodiff — the "simulator"
would silently become the autodiff stack. Here **both graph engines are pure-torch and
autodiff-capable** (`artificial_system.models.gnn.MessagePassingLayer` and PyG's
`MessagePassing` both compose torch ops), so the factorial as specified is implementable as
written. The ALS repo is imported **read-only**; its layer is differentiated through, never
modified.

## 5. Supervision accounting (explicit)

`gradient_bptt` receives the correct answer through a supervised loss; `local_plasticity`
learns from its own eligibility traces and activity. These are **different information
channels**, so the run reports (i) the information each mechanism receives, (ii) the
consequence of that difference, and (iii) that a gradient win under a different information
channel is **not** reported as a learning-mechanism win.

## 6. Measurement families (as in BrainPy B3)

1. **Learning effectiveness** — final performance, learning speed against the training
   budget, generalisation to held-out conditions.
2. **Learning cost** — wall time, peak memory, parameter counts (trainable and total).
3. **Learning behaviour** — stability (no collapse), retention after a delay, interference,
   hyperparameter sensitivity.

Fidelity of each graph engine is measured **in the same run** (raster/aggregation agreement
and max-abs difference against the NumPy reference), so an engine difference can never be
silently attributed to a learning-rule difference.

## 7. Scope

G3 changes nothing in ALS, Icarus or the hybrid prototype. It is a comparison of learning
mechanisms over two graph engines in an isolated harness. **G3 cannot authorise replacing the
ALS graph encoder or the Icarus substrate**: that would additionally require the factorial
separation above, matched information, multiple seeds and a preregistered threshold — and
even a positive gradient result identifies where gradient learning helps, it does not by
itself justify changing the substrate under test.
