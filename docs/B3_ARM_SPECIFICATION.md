# B3 arm specification (FROZEN)

Four arms, two simulators, two learning rules, one shared task.

| arm | substrate (simulates the neurons) | learning rule |
|---|---|---|
| **A** | **our SiLIF substrate (torch)** - torch simulates the neurons as well as the rule | **Icarus-style local plasticity** |
| **B** | **our SiLIF substrate (torch)** | **surrogate-gradient BPTT** |
| **C** | **BrainPy 2.8.2 (JAX)** | **surrogate-gradient BPTT** |
| **D** | **BrainPy 2.8.2 (JAX)** | **STDP-family local plasticity** |

**Torch is not merely the learning-rule calculator in arms A and B: it
simulates the neurons.** The NumPy/SciPy LIF is the fidelity reference, not an
experimental arm. (The original memo's "NumPy/SciPy LIF + BPTT" arm is not
implementable: neither NumPy nor SciPy has autodiff. See the design correction
in `docs/BRAINPY_RECONNAISSANCE.md` section 12.1a.)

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

## 7. Open blockers (recorded, not worked around)

Both BPTT arms currently fail their **gradient-flow check**, which the analysis
plan requires before any comparison is meaningful. Neither is papered over:
each arm reports `gradient_flow_verified: false` and an `open_blocker` tag, and
no result from either arm may be used.

| arm | blocker | evidence |
|---|---|---|
| **B** (torch BPTT) | the loss is well-conditioned (0.21 at the first trial) but the **gradient norm is zero** and the loss becomes non-finite after one update | the straight-through surrogate `SurrogateGradients.fast_sigmoid(u - threshold)` is evaluated at membrane distances of order 10^3, where the surrogate derivative underflows to ~0 in float32; the recurrence was bounded with `tanh` after the first non-finite update, which removed the explosion but not the zero gradient |
| **C** (BrainPy BPTT) | `bst.transform.grad` rejects the parameter tree | two measured failures: (a) passing the `ParamState` wrappers raises "Inputs/outputs for brainstate transformations cannot be an instance of State"; (b) passing the raw values raises "JAX does not support string indexing; got idx='weight'", i.e. the documented `net.states(bst.ParamState)` tree is keyed by name and the transform expects a flat structure |

The likely resolution for both is a **surrogate evaluated on a bounded
quantity** (the distance to threshold normalised, or the surrogate applied to a
saturating readout) and, for arm C, the documented `brainstate.transform.grad`
usage with the parameter tree unflattened in the form the transform expects.
Neither is resolved here: the rule for this project is that an unresolved
mechanism is reported, not approximated.

### 7.1 The gradient qualification gate

`prototypes/brainpy/b3/qualification_schema.py` declares seven checks, and
`gradient_gate.py` evaluates them per arm and exits non-zero unless every arm
passes every check. A missing record counts as a failure - an arm that was not
qualified did not qualify silently.

| check | required outcome |
|---|---|
| initial loss | finite |
| gradient norm | nonzero |
| gradient reachability | nonzero gradients in the **input, recurrent and readout** parameter groups - not merely the output layer |
| gradient stability | no NaN/Inf gradient entries during the unrolled sequence |
| repeated updates | finite loss and finite gradients across the updates |
| learning demonstration | an improvement beyond the untrained baseline |
| reproducibility | the same seed reproduces the same result |

A nonzero gradient proves differentiation works, **not** that the learning
algorithm works - which is why the learning demonstration and reproducibility
are separate checks.

### 7.2 The blockers after the second attempt

| arm | blocker | measured evidence |
|---|---|---|
| **B** (torch) | gradients are **NaN**, not merely small | the shared input gain drives the membrane to ~1e5 over the 1000-step sequence; the surrogate's argument is now bounded in (-1,1) and the recurrence is bounded with `tanh`, but the gradient is still NaN, with 8 non-finite gradient entries; the readout group alone has a finite norm (0.0165) while the input and recurrent groups are 0. The next attempt must address the membrane magnitude itself (a bounded membrane in the gradient path) rather than the surrogate's argument |
| **C** (BrainPy) | the **gradient interface is resolved**; one state-read fault remains | the working API was read out of the installed package (`brainstate/transform/_grad_grad.py` and the package's own tests): `grad(loss_fn, grad_states=[...], return_value=True)()` - a zero-argument closure with the State variables named explicitly. The three earlier failures are now explained: passing `ParamState` wrappers or the module itself is the wrong argument form, and the "string indexing" error came from *inside* the traced update, not from the gradient machinery. The remaining fault is localized by the minimal reproducer to a single line: reading the recurrent carry `self.s_prev.value` inside `transform.for_loop` yields a structure that the next `nn.Linear` call indexes with the string 'weight'. **brainstate's state semantics were not bypassed to force a pass** - the gradients must still be shown to propagate back to the module's own ParameterState variables, and the minimal reproducer includes a finite-difference check for exactly that |

Arms A and D are unaffected and remain valid.

**Consequence:** the factorial cannot be run until both BPTT arms pass all
seven checks of the qualification gate. The task, the seeds and the
information conditions were **not** changed to rescue either arm.


### 7.3 The minimal BrainPy gradient reproducer

Following the reviewer's instruction to debug a minimal model before the full
1,000-step network, `prototypes/brainpy/b3/minimal_brainpy_grad.py` contains
one trainable input projection, one recurrent parameter, one trainable readout,
a 20-step unrolled sequence and a scalar loss, and it verifies the gradients
against the module's actual `ParameterState` variables **including a
finite-difference check**.

It has already produced a decisive result: the gradient API is
`brainstate.transform.grad(loss_fn, grad_states=[...], return_value=True)()`
- a zero-argument closure with the State variables named explicitly - and all
three earlier "the gradient interface is broken" failures are explained by
wrong argument forms rather than by a framework limitation. The remaining
fault is localized to one line of the traced update: the recurrent carry is
read incorrectly inside `transform.for_loop`.

**Arm B, separately investigated.** The reviewer asked for drive accumulation,
membrane scaling and recurrent-state dynamics to be investigated separately,
and required that a finite output-layer gradient not be accepted as a pass.
The measurements now distinguish the three:

| quantity | measured |
|---|---|
| drive accumulation | the membrane reaches ~1e5 over the 1000-step sequence on the shared input gain |
| surrogate argument | now bounded in (-1,1), so the derivative's evaluation range is controlled |
| recurrent-state dynamics | still unbounded in the *state trajectory* - and this is where the failure lives: the input and recurrent groups receive a **zero** gradient while the readout group alone receives a finite one (0.0165) |

A zero gradient in the recurrent group over a 1000-step unroll is the
signature of **vanishing** gradients through the recurrent Jacobian, not of a
numerical explosion (which would produce NaN) and not of a disconnected graph
(a disconnected graph produces exactly zero, so the two must be distinguished
by the stage-wise measurement the reviewer asked for). The remedy is therefore
a bounded recurrent state and a truncated backpropagation horizon, both of
which are implementation choices and change neither the task, the seeds nor
the information conditions.


### 7.4 Arm B: the gradient decay measurement, and what it settles

`prototypes/brainpy/b3/arm_b_gradient_decay.py` measures the per-group
gradient norm at unroll lengths 1, 5, 10, 20, 50, 100 and 1000, estimates the
recurrent path's per-step contraction, and separates the four candidate
mechanisms the reviewer listed. The result is that **three distinct
mechanisms are present at different horizons**, and no single explanation
covers the data:

| unroll | loss | input grad | recurrent grad | readout grad | reading |
|---:|---:|---:|---:|---:|---|
| 1 | 0.6931 | 0 | 0 | 0 | no gradient at all |
| 5 | 0.6931 | 0 | 0 | 0 | no gradient at all |
| 10 | 0.6931 | 0 | 0 | 0 | no gradient at all |
| 20 | 0.6931 | 0 | 0 | 0 | no gradient at all |
| 50 | 0.6931 | 0 | 0 | 0 | no gradient at all |
| 100 | 0.2691 | **inf** | **3.3e18** | 1.6e-2 | overflow |
| 1000 | 0.2115 | 0 | 0 | 1.7e-2 | vanished |

The loss of exactly 0.6931 = ln(2) at every short horizon is the key clue:
the readout has not yet produced a differentiated value, so **no spikes means
no gradient**. This is *spike starvation*, not a disconnected graph - and it
also shows the readout's own LIF spike path is what carries the gradient.

The contraction estimate settles the recurrent question:

| quantity | value |
|---|---|
| mean \|tanh'\| over the recurrent path | **1.000** |
| mean surrogate slope at the bounded argument | 0.0231 |
| per-step contraction (product) | **0.0231** |
| predicted recurrent-gradient scale at L=1000 | 0.0231^1000 = 0 |

So **saturation is excluded** (the recurrent transform is not saturating), and
the vanishing at L=1000 is **exactly** what repeated contraction predicts.
At L=100 the same path instead **overflows to inf** - the membrane reaches
~1e5 on the shared drive, and the input gradient overflows float32.

**Consequence for the remedy, which is now specific rather than exploratory:**

1. *Spike starvation*: the BPTT arms must take the logits from an accumulated
   readout **membrane** rather than from readout spikes, so a gradient exists
   even before any spike occurs.
2. *Overflow*: the membrane magnitude must be bounded in the gradient path.
3. *Contraction*: the surrogate's slope is the binding term (0.0231 per step,
   which annihilates a gradient over even 40 steps). A surrogate with a
   **unit slope over a window** (triangular/boxcar) is the standard remedy and
   keeps the per-step contraction at ~1. Both BPTT arms must then use the
   **same** surrogate, and it must be recorded, because the surrogate is part
   of the learning-rule implementation.
4. *Truncated BPTT*: the horizon becomes an explicit experimental parameter.
   **CORRECTION:** an earlier commit said the context dependency is 40 steps.
   It is not. The contract's `DT_MS` is **0.1 ms**, so the delay window
   (steps 100-500) is **400 steps**, and the context dependency runs from the
   context cue (step 0) to the response (step 900) - **900 steps**. A horizon
   shorter than that span **cannot** carry the credit assignment the task
   requires, and the horizon must be shown to reach the context-encoding part
   of the sequence. A horizon that passes a gradient check while failing the
   context-retention requirement is a false pass.

None of these changes the task, the seeds or the information conditions.

### 7.5 Arm C: the minimal model's fault is now in the Linear, not the carry

The carry coercion did not change the failure. The traceback localises it to
`self.rec_layer(carry)` inside the traced update: **brainstate's `nn.Linear`
forward is the failing call**, and the error - JAX indexing with the string
'weight' - means the Linear's parameter is being resolved as a *state tree*
rather than as a tensor. It is not the recurrent carry, and it is not the
gradient machinery.

The next probe is therefore minimal in the other direction: call the Linear
**alone**, outside any traced loop and without any LIF, and check what
`layer.weight` actually resolves to. Only once the Linear executes on its own
is the minimal 20-step model worth attempting.


### 7.6 Arm B: the remedy, validated against a gradient profile

`prototypes/brainpy/b3/arm_b_horizon_profile.py` measures the per-group
gradient norm and the per-window input gradient at horizons 100, 300, 500,
700, 900 and 1000.

The windowed surrogate is specified mathematically, as the reviewer required:

    sigma(d) = clip(1 - |d| / DELTA, 0, 1),  DELTA = 1.0 (threshold units)

- support: `|d| <= DELTA`
- slope: 1 inside the support, 0 outside
- values: sigma(0) = 1, sigma(+-DELTA) = 0, continuous at the boundary
- normalisation: the maximum derivative is exactly 1 - a bounded window, **not**
  an arbitrary gradient amplifier
- the argument is bounded before the surrogate sees it:
  `d_b = d / (THRESHOLD + |d|)` in (-1, 1)

The readout is now an **LIF unit with the same dynamics as arms A and D**, so
the contract's behaviour rule is computed by the same mechanism in every arm
(rather than by a linear readout that only the BPTT arms had).

| horizon | loss | input grad | recurrent grad | readout grad | finite | context-window input grad |
|---:|---:|---:|---:|---:|:--:|---:|
| 100 | 0.1923 | 1.11e-01 | 5.38e-02 | 1.53e-04 | yes | 1.05e-05 |
| 300 | 0.1923 | 6.86e-05 | 7.45e-02 | 0 | yes | 3.83e-09 |
| 500 | 0.1923 | 1.14e-11 | 9.32e-02 | 0 | yes | 8.56e-16 |
| 700 | 0.1559 | 9.53e-02 | 8.70e-02 | 1.25e-04 | yes | 4.99e-20 |
| 900 | 0.3213 | 8.44e-02 | 1.06e-01 | 6.14e-05 | yes | 8.28e-21 |
| 1000 | 0.3213 | 7.26e-03 | 1.09e-01 | 2.09e-11 | yes | 2.65e-21 |

**What the remedy fixed:** the overflow is gone (no inf, no NaN at any
horizon), the recurrent gradient is nonzero and healthy at every horizon, and
the gradient reaches the context-encoding steps at short horizons.

**What it did not fix - and this is the substantive finding:** at the full
task-relevant horizon (900), the gradient reaching the **context window is
8.3e-21 against 8.1e-06 in the response window** - twenty-one orders of
magnitude smaller. The learning signal does not reach the context encoding.
The recurrent weights are being updated, but the input projection that encodes
the context is effectively not.

**Therefore arm B remains unqualified**, and the reviewer's distinction is
exactly right: healthy gradients are not sufficient - an arm that cannot
assign credit to the context-encoding steps has not solved the task, however
clean its gradient norm looks. The next lever must raise the *per-step
contraction of the context-to-response path*; truncating the horizon is not
available, because the task's credit span is 900 steps.

### 7.7 Arm C: the gradient interface is RESOLVED and VERIFIED

The standalone probes (`brainpy_linear_probe.py`, `brainpy_state_probe.py`)
established the root cause and the fix.

**Root cause:** a `ParameterState`'s `.value` is a **dict** keyed by
`{'weight', 'bias'}`, not a tensor. Assigning `weight.value = W` replaced that
dict with a tensor, and the Linear's forward then indexed the state tree with
the string `'weight'` - producing the exact observed error. The correct
assignment writes the dict **entry** (`weight.value['weight'] = W`), which
leaves brainstate's state semantics intact. Nothing was bypassed.

**The gradient works** in all three `grad_states` forms (the state, the
module's `ParamState` tree, or a list of them), and the **finite-difference
check passes**:

    finite difference: fd = 0.00603786
    analytic         = 0.00603786
    relative error   = 7.13e-11

So the gradients are verified against the module's actual registered
`ParameterState` variables, not against detached equivalents.

**What remains:** in the 20-step minimal model the readout gradient is
nonzero (0.147) while the **input and recurrent gradients are exactly zero** -
the same **spike starvation** that arm B exhibited, because the LIF spike
gates the gradient and no unit has spiked within 20 steps. Arm C therefore
needs the **same windowed surrogate as arm B** (both BPTT arms must use the
same surrogate specification, or the B-versus-C comparison acquires another
uncontrolled difference) and a horizon long enough for the units to spike.
The minimal model can then be scaled to the full task.
