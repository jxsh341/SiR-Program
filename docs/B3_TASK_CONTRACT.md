# B3 task contract (FROZEN)

**Task:** `b3-context-delayed-2afc` v1.0.0 - a context-dependent delayed
two-alternative forced choice on a spiking substrate.

This document and `prototypes/brainpy/b3/contract.py` are the single source of
truth. The contract digest (SHA-256 over the frozen constants **and** the
module source) is recorded in the preregistration manifest; if the code and
this document disagree, the run is refused.

## 1. Why this task

A context cue is presented, then a delay with no input, then a stimulus, then
a response window. The correct choice depends on the **context**, which flips
the stimulus-to-choice mapping. The network must therefore hold the context
across the delay.

This was chosen because both mechanism families can plausibly solve it: an
associative local mechanism can store the context in recurrent synapses, and a
gradient-trained spiking network can solve it with backpropagation-through-time.
A task only one family can solve would measure capability, not mechanism.

## 2. Structure

| element | specification |
|---|---|
| dt | 0.1 ms |
| context window | steps 0-99 (10 ms), Poisson 120 Hz on the active context channel |
| delay window | steps 100-499 (40 ms), **no input** |
| stimulus window | steps 500-699 (20 ms), Poisson 200 Hz on the active stimulus channel |
| response window | steps 700-899 (20 ms), readout spikes counted here |
| inter-trial | steps 900-999 (10 ms), silence |
| input channels | 4: `[context_0, context_1, stimulus_0, stimulus_1]` |
| background | Poisson 2 Hz on every channel at every step |
| hidden layer | 64 recurrent LIF units |
| readouts | 2 (choice 0, choice 1) |
| behaviour | `choice = argmax(readout spike counts in the response window)` |
| correctness | `choice == target` |

The target is `stimulus` when the context is 0, and `1 - stimulus` when the
context is 1. A **reversed** mapping flips it again and is used only as a
control probe at test time.

## 3. Splits

| split | seeds | purpose |
|---|---|---|
| train | 0-999 | learning only |
| validation | 1000-1499 | model selection, no learning |
| test | 1500-1999 | held-out, unseen noise seeds, **no learning** |
| test (reversed) | 1500-1999, reversed mapping | control probe: rule-like vs memorised |

Trials are generated from `numpy.random.default_rng(seed)` and are therefore
byte-identical in every environment, simulator and learning rule. The split
digest is recorded per run.

## 4. Information available to each mechanism

Two conditions, reported **separately** and never pooled.

| condition | local arms (A, D) | supervised arms (B, C) |
|---|---|---|
| **native** | **no target-derived signal at all** (pure local plasticity) | the label, for the supervised loss |
| **matched** | a single scalar reward derived from the label | the same single scalar reward, **not** the label |

In the matched condition every arm receives exactly one scalar per trial, so
no arm has strictly more information than another. The label itself is never
given to a matched arm, and the contract tests assert this.

## 5. Success criteria and failure conditions

**Success (task-level):** the arm's held-out test accuracy on the normal
mapping exceeds the majority-class baseline, and exceeds the validation-set
chance level, across the preregistered seeds.

**Failure (arm-level):** an arm that does not reach the task-level criterion
is reported as a failure. Failures are **results**, not exclusions: see the
analysis plan's seed and failure handling rules.

**Mechanical failures** (non-finite gradients or parameters, a crashed
simulation, a contract violation) are handled by the analysis plan's
pre-declared rules and are never silently dropped.

## 6. Contract guarantees the implementation must provide

1. The arm consumes the trial's `inputs` array **unchanged** and uses the
   declared windows.
2. The arm returns exactly two readout spike counts per trial.
3. The arm requests information through `information_for(arm, condition,
   trial)` and never reads `trial.target` directly.
4. The arm reports its simulator's fidelity check against the NumPy reference
   (raster agreement and membrane difference) in the same run.
5. The arm asserts its effective numerical precision (requested / effective
   framework / observed output) in the same run.
