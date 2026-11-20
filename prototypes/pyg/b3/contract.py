"""PyG G3 — FROZEN shared task contract (single source of truth).

Structural twin of prototypes/brainpy/b3/contract.py. The contract digest (SHA-256 over the
frozen constants AND this module's source) is recorded in the preregistration manifest; a run
whose code and document disagree is REFUSED.

Task: `g3-graph-context-delayed-2afc` v1.0.0 — a context-dependent delayed
two-alternative forced choice on a sparse recurrent GRAPH substrate. The same task family as
the BrainPy B3 contract (context cue -> delay -> stimulus -> response), so both learning
mechanism families can plausibly solve it: a local mechanism can store the context in
recurrent edge/activity state, a gradient-trained graph network can solve it by
backpropagation-through-time.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

CONTRACT_ID = "g3-graph-context-delayed-2afc"
CONTRACT_VERSION = "1.1.1"

# ---- AMENDMENT HISTORY (pre-execution; no G3 measurement result existed at amendment time)
# v1.0.0 -> v1.0.1: the budget unit was ambiguous. `TRAIN_STEPS`/`EVAL_STEPS` are GRAPH
# steps, not trials: one trial is TOTAL_STEPS (500) steps and a training epoch is exactly
# TRAIN_STEPS (2000) steps = the 4 (context x stimulus) condition trials. The number of
# training epochs per seed is now an explicit frozen constant (TRAIN_EPOCHS = 8), so the
# learning curve has 8 points and the budget is unambiguous. No threshold, criterion or
# decision rule was changed; the old digest is recorded in docs/PYG_G3_TASK_CONTRACT.md.
#
# v1.0.1 -> v1.1.0: G3 run 1 (admissible, 4 arms x 5 seeds) returned exactly chance in every
# arm. A validity probe (prototypes/pyg/b3/probe_run1_validity.py) measured the cause and
# found FOUR defects in the TASK/HARNESS, not in either candidate mechanism:
#   D1 TEMPORAL HORIZON: SSM effective decay 0.900/step over a 200-step delay gives a
#      retention of 7.06e-10; the context is mathematically erased before the stimulus
#      arrives, so the task was unsolvable by ANY mechanism.
#   D2 LOCAL ARM INCAPABLE: the local rule could only move 32 per-edge gates (by ~4e-07,
#      inert) and never updated the readout, so the state->choice mapping could not be
#      learned by the local arms at all.
#   D3 DENOMINATOR: evaluate() divided 4 trials by 8, halving every reported accuracy.
#   D4 NODE PROJECTION: the input projection put the same mixed features on the context
#      node and the stimulus node, contradicting this contract's own wording.
# The fix is a CONTRACT amendment, not a threshold relaxation: run 1 is retained as
# INVALID (not a mechanism result) and the amended contract is re-frozen with a new digest.
#   - DELAY_WINDOW shortened to 100 steps and SSM_INIT_DECAY raised to 0.99, giving a
#     retention of 0.366 over the delay: the context now SURVIVES the delay, so both
#     mechanism families have a solvable task (the task still requires holding context).
#   - the local rule may now update the READOUT (eligibility x reward), matching the
#     gradient arm's access to the decision layer; both arms train the same 1410 params.
#   - evaluation denominator corrected to the 4 condition trials; EVAL_TRIALS = 4 and
#     CHANCE_LEVEL = 0.5 are explicit constants.
#   - the stimulus node and the context node receive DISJOINT channel projections.
# No acceptance threshold, criterion, seed, arm, contrast or decision rule was changed.
#
# v1.1.0 -> v1.1.1: G3 run 2 (admissible, 4 arms x 5 seeds) again returned exactly chance
# in every arm, with the context now demonstrably SURVIVING the delay (retention 0.362).
# A learnability-ceiling probe (prototypes/pyg/b3/probe_learnability_ceiling.py) measured a
# THIRD, independent defect — this time in the learning OBJECTIVES, not in the task timing:
#   D5 DEGENERATE OBJECTIVE (gradient): the readout logits are ~1e-03 in magnitude, so the
#      cross-entropy has a shrink-to-uniform optimum. Measured: the loss falls to
#      ln(2) = 0.6931 (the UNINFORMATIVE solution) and never below it, even with 10x the
#      learning rate, 20 epochs and a readout weight change of norm 0.296. The
#      context-INDEPENDENT no-delay control ALSO fails to beat chance, which proves the
#      objective cannot produce a decision at all.
#   D6 INERT LOCAL UPDATE: the local rule's unnormalised eligibility x reward update moves
#      the readout by ~3e-04 (about 0.03% of the weight norm), so the local arms cannot
#      express any decision either.
# The fix is scale-invariance, a property-based correction that is NOT tuned to any result:
#   - the gradient objective uses a L2-NORMALISED response (logit normalisation), so the
#     decision is expressed by the DIRECTION of the readout rather than its magnitude;
#   - the local rule uses a UNIT-NORMALISED eligibility (Oja-style), so the update magnitude
#     does not depend on the arbitrary scale of the activities;
#   - a POSITIVE CONTROL gates the factorial: the gradient arm must beat chance on the
#     context-INDEPENDENT calibration task. If the calibration fails, the factorial result
#     is INVALID regardless of what the arms report.
# No acceptance threshold, criterion, seed, arm, contrast or decision rule was changed.


# ---- task timing (graph steps) ------------------------------------------------
DT = 1.0                      # ms per graph step
CONTEXT_WINDOW = (0, 50)      # steps [0, 50)
DELAY_WINDOW = (50, 150)      # steps [50, 150) — NO input
STIMULUS_WINDOW = (150, 250)  # steps [150, 250)
RESPONSE_WINDOW = (250, 350)  # steps [250, 350) — readout counted here
INTERTRIAL_WINDOW = (350, 500)  # steps [350, 500) — silence
TOTAL_STEPS = 500

# ---- input channels -----------------------------------------------------------
N_INPUT_CHANNELS = 4          # [context_0, context_1, stimulus_0, stimulus_1]
CONTEXT_RATE_HZ = 120.0
STIMULUS_RATE_HZ = 200.0
BACKGROUND_RATE_HZ = 2.0      # Poisson background on every channel at every step

# ---- graph substrate ----------------------------------------------------------
N_NODES = 16
N_EDGES = 32                  # sparse recurrent ring + seeded extra edges
NODE_FEATURE_DIM = 8
HIDDEN_DIM = 16
N_MESSAGE_LAYERS = 1
AGGREGATION = "mean"          # identical semantics in BOTH engines (G2 fidelity)
EDGE_GATE_INIT = 1.0          # per-edge scalar gate, shared by both engines
READOUTS = 2                  # choice 0, choice 1
CONTEXT_NODE = 0              # node that receives the CONTEXT channels
STIMULUS_NODE = 8             # node that receives the STIMULUS channels (disjoint)

# ---- temporal component (identical in both engines) ---------------------------
# The ALS-style SSM provides the temporal state in EVERY arm; only the graph engine and
# the learning rule differ between arms.
SSM_STATE_DIM = 16
SSM_DIAGONAL = True
SSM_INIT_DECAY = 0.99         # retention over the 100-step delay = 0.99**100 = 0.366
SSM_NONLINEARITY = "tanh"

# ---- behaviour and correctness -------------------------------------------------
BEHAVIOUR = "choice = argmax(readout activity in the response window)"
CORRECTNESS = "choice == target"
TARGET_RULE = "target = stimulus when context == 0, else 1 - stimulus"

# ---- learning ------------------------------------------------------------------
LEARNING_RULES = ("local_plasticity", "gradient_bptt")
LOCAL_TRACE_DECAY = 0.9       # eligibility-trace decay for the local rule
LOCAL_LR = 0.01
LOCAL_READOUT_LR = 0.05       # local rule may also train the readout (v1.1.0)
GRADIENT_LR = 0.001
TRAIN_STEPS = 2000            # GRAPH steps per training epoch (= 4 condition trials x 500)
EVAL_STEPS = 500              # GRAPH steps per evaluation trial (= one full trial)
TRAIN_EPOCHS = 8              # training epochs per seed (8 learning-curve points)
EVAL_TRIALS = 4               # condition trials per evaluation (context x stimulus)
CHANCE_LEVEL = 0.5            # two-alternative choice: chance = 1/2

# ---- scale-invariance and the calibration gate (v1.1.1) ---------------------
LOGIT_NORMALISATION = True     # CE is computed on the L2-normalised response (direction,
                               # not magnitude) — the readout logits are ~1e-03, so an
                               # unnormalised CE has a shrink-to-uniform optimum
LOCAL_ELIGIBILITY_NORMALISATION = True   # Oja-style unit-normalised eligibility
CALIBRATION = {                # positive control that gates any factorial verdict
    "task": "context_independent_2afc",
    "target_rule": "target = stimulus (context is irrelevant)",
    "required_accuracy": 0.75,  # the gradient arm must clearly beat chance (0.5)
    "epochs": 6,
    "note": "if the calibration fails, the factorial result is INVALID regardless of "
            "what the arms report — the harness cannot produce a decision at all",
}

SEEDS = (11, 12, 13, 14, 15)

# ---- arms (factorial: graph engine x learning rule) ---------------------------
ARMS = {
    "A": {"graph_engine": "als_torch", "learning_rule": "local_plasticity"},
    "B": {"graph_engine": "als_torch", "learning_rule": "gradient_bptt"},
    "C": {"graph_engine": "pyg", "learning_rule": "gradient_bptt"},
    "D": {"graph_engine": "pyg", "learning_rule": "local_plasticity"},
}

CONTRASTS = {
    "B-A": "the learning rule, in the ALS graph engine",
    "C-D": "the learning rule, in the PyG graph engine",
    "C-B": "the graph engine, under gradient learning",
    "D-A": "the graph engine, under local plasticity",
}

# ---- matching requirements (reported, never assumed) --------------------------
MATCHING = {
    "task_information": "identical stimulus/background Poisson streams for every arm",
    "train_eval_exposure": "identical step budget, identical evaluation protocol",
    "parameter_counts": "reported per arm (trainable and total)",
    "compute_budget": "wall time and peak memory reported per arm",
    "seeds": list(SEEDS),
    "evaluation_criteria": "identical behavioural evaluation for every arm",
    "readout_trainability": "both learning rules may train the readout (v1.1.0)",
    "scale_invariance": "both objectives are scale-invariant (v1.1.1)",
    "calibration_gate": "the gradient arm must pass the positive control before any "
                        "factorial verdict is emitted (v1.1.1)",
}

FROZEN_CONSTANTS = {
    "contract_id": CONTRACT_ID, "contract_version": CONTRACT_VERSION,
    "dt": DT, "windows": {"context": CONTEXT_WINDOW, "delay": DELAY_WINDOW,
                          "stimulus": STIMULUS_WINDOW, "response": RESPONSE_WINDOW,
                          "intertrial": INTERTRIAL_WINDOW},
    "total_steps": TOTAL_STEPS, "n_input_channels": N_INPUT_CHANNELS,
    "rates_hz": {"context": CONTEXT_RATE_HZ, "stimulus": STIMULUS_RATE_HZ,
                 "background": BACKGROUND_RATE_HZ},
    "graph": {"n_nodes": N_NODES, "n_edges": N_EDGES,
              "node_feature_dim": NODE_FEATURE_DIM, "hidden_dim": HIDDEN_DIM,
              "n_message_layers": N_MESSAGE_LAYERS, "aggregation": AGGREGATION,
              "edge_gate_init": EDGE_GATE_INIT,
              "context_node": CONTEXT_NODE, "stimulus_node": STIMULUS_NODE},
    "ssm": {"state_dim": SSM_STATE_DIM, "diagonal": SSM_DIAGONAL,
            "init_decay": SSM_INIT_DECAY, "nonlinearity": SSM_NONLINEARITY},
    "readouts": READOUTS, "behaviour": BEHAVIOUR, "correctness": CORRECTNESS,
    "target_rule": TARGET_RULE,
    "learning": {"rules": list(LEARNING_RULES), "local_trace_decay": LOCAL_TRACE_DECAY,
                 "local_lr": LOCAL_LR, "local_readout_lr": LOCAL_READOUT_LR,
                 "gradient_lr": GRADIENT_LR,
                 "train_steps": TRAIN_STEPS, "eval_steps": EVAL_STEPS,
                 "train_epochs": TRAIN_EPOCHS},
    "evaluation": {"eval_trials": EVAL_TRIALS, "chance_level": CHANCE_LEVEL},
    "objectives": {"logit_normalisation": LOGIT_NORMALISATION,
                   "local_eligibility_normalisation": LOCAL_ELIGIBILITY_NORMALISATION,
                   "calibration": CALIBRATION},
    "seeds": list(SEEDS), "arms": ARMS, "contrasts": CONTRASTS,
    "matching": MATCHING,
}


def contract_digest() -> str:
    """SHA-256 over the frozen constants AND this module's source."""
    src = Path(__file__).read_text(encoding="utf-8")
    h = hashlib.sha256()
    h.update(json.dumps(FROZEN_CONSTANTS, sort_keys=True).encode())
    h.update(b"\x00")
    h.update(src.encode())
    return h.hexdigest()


def contract_payload() -> dict:
    return {"contract_id": CONTRACT_ID, "contract_version": CONTRACT_VERSION,
            "constants": FROZEN_CONSTANTS, "digest": contract_digest()}


if __name__ == "__main__":
    print(json.dumps(contract_payload(), indent=1, sort_keys=True))
