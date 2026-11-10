# B3 arm specification (FROZEN)

Four arms, two simulators, two learning rules, one shared task.

| arm | substrate | learning rule |
|---|---|---|
| **A** | our SiLIF substrate (torch) | **Icarus-style local plasticity** |
| **B** | our SiLIF substrate (torch) | **surrogate-gradient BPTT** |
| **C** | BrainPy 2.8.2 | **surrogate-gradient BPTT** |
| **D** | BrainPy 2.8.2 | **STDP-family local plasticity** |

The contrasts: `B - A` and `C - D` isolate the **learning rule**;
`C - B` and `D - A` isolate the **simulator**; the interaction is retained as
an interpretable result.

## 1. The reference implementation, and why it is not an arm

The NumPy/SciPy LIF (`prototypes/brainpy/brainpy_b2b_crossover.py`) is the
**fidelity reference**, not an arm: it has no learning rule. Both simulators
are checked against it in the same run (B2b established that the SiLIF update
and BrainPy's LIF are arithmetically identical to ~1e-13 in float64).

Both our-substrate arms run in the project's main environment (torch); both
BrainPy arms run in the isolated BrainPy venv. The shared contract module is
pure NumPy, so the trial stream is identical in both environments.

## 2. Arm A - Icarus-style local plasticity

Grounded in the project's existing implementation
(`src/strategies/silif_integration.py: compute_local_plasticity`):

- **Update rule:** Hebbian-style outer product, `dA ~ post_spikes @ pre_activity^T`,
  averaged over the batch.
- **Eligibility:** an exponential trace, `e <- 0.9*e + 0.1*dA`.
- **Applied update:** `A <- A + plasticity_lr * e`.
- **Supervision:** none in the native condition; in the matched condition the
  eligibility is **reward-modulated** by the single scalar reward.

**Reported state variables:** eligibility trace, its decay constant, the
plasticity learning rate, the pre- and post-synaptic traces actually used.

## 3. Arm D - STDP-family local plasticity (BrainPy)

**D is an STDP-family comparator, not an implementation of Icarus.** The
differences are recorded explicitly rather than assumed away:

| property | arm A (Icarus-style) | arm D (STDP-family) |
|---|---|---|
| eligibility | explicit exponential trace, decayed across steps | pairwise STDP windows (no separate eligibility state) |
| update timing | accumulated and applied at the end of the step | applied per pre/post spike pair, on the event |
| state variables | eligibility trace | synaptic traces (`x`, `y`) |
| supervision | none (native) / reward modulation (matched) | none (native) / reward modulation (matched) |

The comparability statement is therefore: *both arms implement a local,
spike-based, eligibility-driven associative rule with no global error signal in
the native condition* - and every quantitative difference beyond that is a
finding to be reported, not smoothed over.

## 4. Arms B and C - surrogate-gradient BPTT

- **Arm B** uses the project's own surrogate gradients
  (`src/core.py: SurrogateGradients` - fast sigmoid, piecewise linear,
  exponential, arctangent, atan derivative), with the surrogate and the
  learning rate as preregistered arm settings.
- **Arm C** uses `braintools.surrogate` (ReluGrad is the default; the
  alternative is recorded as a sensitivity check), with BPTT through
  `brainstate.transform` over the same trial structure.

**Independent checks before any comparison:**
1. gradient flow is verified (non-zero parameter gradients on a single trial);
2. precision is asserted (requested / effective framework / observed output);
3. simulator fidelity is verified against the NumPy reference in the same run;
4. the arm's readout definition is identical to arms A and D.

## 5. Matching requirements (all arms)

- identical trial stream (verified by split digest);
- identical information channel per condition (verified by contract tests);
- **parameter counts reported explicitly** (trainable and total, per arm);
- comparable compute budget (wall time, peak memory reported per arm);
- multiple seeds (the preregistered seed list, all retained);
- identical behavioural evaluation (the response-window argmax rule).

## 6. What each arm may not do

- No arm may read `trial.target` except through `information_for(...)` under
  the native-supervised condition.
- No arm may change the task, the windows, the input rates or the splits.
- No arm may use a learning rule outside its specification.
- No arm's output may be substituted into an existing NumPy benchmark receipt.
