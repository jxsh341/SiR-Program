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


### 7.8 The context-to-response transmission milestone

The next milestone was specified as context-to-response gradient transmission
rather than general gradient health, with the surrogate's maximum slope held
at 1 so that any attenuation is attributable to the recurrent path and not to
the surrogate.

#### 7.8.1 Arm C: THE MINIMAL MODEL NOW PASSES

With the **shared surrogate** implemented (the same windowed specification as
arm B, so that the B-versus-C comparison acquires no further uncontrolled
difference), the 20-step minimal model qualifies:

| quantity | before (ReluGrad) | after (shared windowed surrogate) |
|---|---:|---:|
| input gradient | **0** | 0.168 (finite) |
| recurrent gradient | **0** | 0.0377 (finite) |
| readout gradient | 0.147 | 2.55 (finite) |
| finite difference vs analytic | - | fd = -0.626581, analytic = -0.626272, rel_err 4.94e-04 |

**MINIMAL GRADIENT REPRODUCER: PASS.** Arm C's gradient path is now complete
and verified: the interface works, the spike starvation is resolved by the
shared surrogate, and the gradients are verified against the module's actual
registered `ParameterState` variables. The next step is to scale it to the
full task and run the seven-check qualification.

#### 7.8.2 Arm B: the attenuation is located, and a deeper defect is exposed

`arm_b_transmission.py` measures the three requested quantities.

**Layer-wise gradient transmission** (mean |gradient| per task window):

| stage | context | delay | stimulus | response |
|---|---:|---:|---:|---:|
| input | 8.28e-21 | 1.05e-11 | 1.05e-07 | 1.89e-06 |
| after input projection | 3.49e-22 | 5.32e-13 | 1.30e-08 | 7.63e-07 |
| hidden state | 7.32e-20 | 1.22e-10 | 2.64e-06 | 1.57e-04 |
| readout state | 7.15e-46 | 4.61e-44 | 2.57e-21 | 1.79e-03 |

The attenuation is **not** uniform along the path. The input projection loses
about one order; the hidden state *recovers* two; and the **readout stage
collapses by a factor of ~1e-26** from the hidden state. So the context
gradient is lost principally at the readout, and the temporal decay adds a
second, gradual loss.

**Temporal Jacobian profile** (|dL/dx| against distance from the response):
4.52e-05 at d=0, 2.48e-06 at d=100, 6.07e-10 at d=400, 3.42e-17 at d=600 and
6.03e-30 at d=899 - roughly four orders of magnitude per hundred steps.

**Context-state sensitivity: EXACTLY ZERO, for every window** - including the
stimulus window, which must not be possible for a working network. The cause
is a defect in the arm rather than in the probe: **arm B's readout is
saturated**. The hidden layer fires densely, so the readout's drive exceeds
the threshold on essentially every step; its membrane is reset on every step
and its post-reset value is exactly zero, and the accumulated response-window
drive is likewise saturated and input-independent.

This is a more fundamental finding than the gradient problem: arm B's
behaviour quantity - the readout membrane at the response end, which is the
contract's behaviour rule - is **degenerate** for this arm. A gradient
profile measured through a saturated readout is not a faithful account of
credit assignment.

It also vindicates the safeguard recorded at milestone 1, that firing-rate
and activity-distribution checks must precede learning evaluations: arm B
passed its smoke test while its readout was saturated.

**Consequences.**

1. Arm B needs its **activity distribution checked and brought into the same
   regime as arms A and D** before any further gradient work, otherwise the
   measurements are of a saturated model. This is a substrate/regime question,
   not a task change.
2. The readout-stage collapse must then be re-measured; the 1e-26 factor may
   be an artefact of saturation rather than a property of the recurrent path.
3. The surrogate slope is deliberately **not** increased yet: raising it
   before the saturation is resolved would move the instability elsewhere.
4. The boundary the reviewer drew holds: **BPTT implementation failure is not
   evidence that local learning is superior.** Until B and C both demonstrate
   valid context-dependent learning, the comparison remains unresolved.


### 7.9 Activity-regime qualification, and the permanent validation rule

**The rule, now in force:**

> No gradient-transmission result is interpreted as evidence of temporal credit
> assignment unless the arm first demonstrates a non-saturated,
> input-sensitive behavioural readout.

`activity_regime.py` measures the six quantities - hidden and readout
firing-rate distributions, the fraction of timesteps with a membrane reset,
the membrane-potential distribution, the response-end membrane variance, and
the response's sensitivity to context and to stimulus - and
`gradient_gate.py` now treats the activity-regime record as a **prerequisite**
for every arm. A missing record counts as a failure.

#### 7.9.1 The saturation's actual cause, and the regime match

Arm B's saturated readout was **not** a property of the task or the drive. It
came from a **substrate mismatch inside the torch axis**: arm A's recurrent
term is the previous step's **spikes** (`pre @ W_rec`), while arm B used the
previous step's **membrane** (`tanh(h @ W_rec)`). On this drive the membrane
is of order 1e5, so the `tanh` saturates at +-1 and injects a large constant
current: the hidden layer fires densely and the readout saturates in turn.
Arm B now uses arm A's recurrent form exactly, which is both the regime fix
and the substrate matching the factorial requires.

| measurement | arm A | arm B (before) | arm B (after) |
|---|---:|---:|---:|
| hidden firing rate (mean) | 0.0058 | dense | 0.0064 |
| readout firing rate (mean) | 0.0030 | saturated | 0.0033 |
| readout reset fraction | 0.0030 | ~1.0 | 0.0033 |
| response-end membrane (mean / sd) | 0.348 / 0.208 | degenerate | 0.583 / 0.342 |
| context sensitivity | 0.046 | 0.000 | 0.085 |
| stimulus sensitivity | 0.338 | 0.000 | 0.559 |
| **non-degenerate readout** | **PASS** | **FAIL** | **PASS** |

Arms A and B are now in the **same operating regime**, matched on meaningful
operating characteristics rather than on identical firing patterns.

One methodological correction: the first regime measurement compared arm A's
readout **spike counts** with arm B's readout **membrane** and so reported
zero sensitivity for arm A. The probe now measures the same quantity for
every arm - the response-end readout membrane, which is the contract's
behaviour rule.

#### 7.9.2 The gradient investigation, repeated on a non-degenerate arm

With the saturation removed, the previous gradient profile is interpretable
again, and it is **unchanged**:

| distance from response | 0 | 100 | 300 | 400 | 600 | 899 |
|---|---:|---:|---:|---:|---:|---:|
| \|dL/dx\| | 4.29e-05 | 1.70e-06 | 1.86e-07 | 1.79e-10 | 2.60e-19 | 1.18e-32 |

So the earlier 21-order-of-magnitude context-gradient deficit **was not** an
artefact of saturation: with a non-degenerate readout the gradient still decays
by roughly four orders of magnitude per hundred steps across the 900-step
context-to-response span. The earlier mechanistic conclusion is **superseded**
and replaced by one that the evidence now permits: the decay is a property of
the recurrent path, measured through a readout that demonstrably responds to
its inputs.

The layer-wise profile also survives the fix: the hidden state still *recovers*
two orders relative to the input projection (6.89e-22 against 1.87e-23 in the
context window), and the **readout stage still collapses by ~1e-24**. That
collapse is therefore an intrinsic property of the readout's gradient path
(the LIF readout's reset gates the dependence of its membrane on the input),
not a saturation artefact.

**A necessary distinction:** the untrained arm B is sensitive to the input but
does not yet distinguish the context from the stimulus - the context
perturbation produces no measurable change in the response while the stimulus
perturbation does. That is expected before learning: the context-dependent
mapping is exactly what the arm has yet to acquire. It does mean that
"input-sensitive" and "context-sensitive" are different properties, and only
the first is claimed here.

**What this means for the arms:**

- Arm B: the regime is now matched and the readout is non-degenerate; the
  remaining obstacle is the recurrent path's attenuation of the
  context-to-response credit across 900 steps.
- Arm C: the minimal gradient model passes; it must now be scaled to the full
  task and given the same activity-regime record.
- Arms C and D have **no activity-regime record yet**, so the gate reports
  them as MISSING - correctly, because the prerequisite is not satisfied.
- The comparison remains open: BPTT implementation failure is not evidence
  that local learning is superior.


### 7.10 The recurrent Jacobian and the LIF reset path

`arm_b_jacobian_reset.py` runs the reviewer's four-part investigation in the
now-valid regime, with the surrogate slope unchanged.

**1 and 2 - transmission through the recurrent dynamics independently of the
readout, and the reset's contribution.** A loss defined on the HIDDEN STATE
alone (so the readout's LIF cannot contribute) is compared with the same loss
under a **no-reset diagnostic ablation** (the arm itself is unchanged; the
ablation exists only to measure the reset's contribution).

| configuration | context-window grad | d=0 | d=100 | d=300 | d=400 | d=600 | d=899 |
|---|---:|---:|---:|---:|---:|---:|---:|
| hidden-state loss, **with** reset | 1.23e-20 | 2.02e-03 | 3.33e-04 | 5.52e-05 | 6.99e-08 | 1.35e-16 | 8.29e-30 |
| hidden-state loss, **no-reset ablation** | **6.37e-05** | 4.32e-03 | 2.61e-03 | 9.59e-04 | 5.86e-04 | 2.23e-04 | **4.94e-05** |

Two conclusions:

- The attenuation is **not** caused by the readout: the readout-independent
  path shows the same collapse (8.29e-30 at d=899) as the readout-dependent
  one.
- **The LIF reset accounts for essentially all of it.** Without the reset the
  gradient at d=899 is 4.94e-05 against 8.29e-30 with it - a factor of
  **1e24** - and the context-window gradient rises from 1.23e-20 to 6.37e-05.
  The reset is the dominant term in the attenuation, not the recurrent
  contraction alone.

(The readout-dependent rows of this diagnostic are recorded as UNDEFINED: the
cross-entropy raised a RuntimeError in this script, while the same loss
computes correctly in `arm_b_transmission.py`. The readout-dependent numbers
quoted elsewhere come from that script; the two readout rows are not used as
evidence.)

**3 - the decisive distinction: forward retention versus backpropagation
failure.** Perturbing a context-window step and measuring the forward state
at the response end:

| perturbation | change in the hidden state at the response | change in the readout state |
|---|---:|---:|
| context window | **1.70e-01** | 6.62e-03 |
| stimulus window | 5.09e-01 | 4.95e-02 |

**The context is still present in the forward state.** The hidden layer at the
response end responds to a context perturbation (1.70e-01) as well as to a
stimulus perturbation (5.09e-01), with the stimulus the stronger influence.
So the failure is **not** forgetting the context in the forward dynamics; it
is that the learning signal cannot reach the context-encoding steps.
The three properties are therefore separated and must be reported separately:

| property | arm B status |
|---|---|
| input sensitivity | demonstrated |
| context-dependent competence | not demonstrated (expected before training) |
| temporal credit assignment | **not demonstrated** - the context is retained forward but the gradient does not reach it |

**4 - what follows, and what does not yet follow.** A modification to the
BPTT implementation is now *motivated* rather than speculative: the reset is
the identified dominant term, so a surrogate whose derivative does not vanish
at the reset point is the natural candidate. It is **not** implemented here.
Any such change must be mathematically specified, applied identically to arms B
and C, and recorded as part of the learning-rule implementation, or the
B-versus-C comparison acquires another uncontrolled difference.

Two further obligations stand: arms C and D still have **no activity-regime
record**, so the gate reports them MISSING; and the reviewer's boundary holds
- a BPTT implementation failure is not evidence that local learning is
superior.


### 7.11 The reset-gradient investigation (narrowly scoped)

The current surrogate is retained as the **baseline**, not replaced. The
candidate was tested first in a small recurrent model and then in the complete
task, with the forward substrate, task, seeds and information conditions
unchanged.

**The exact derivative assigned to the spike/reset operation.**

Forward, in both modes and bit-identical:

    u_{t+1} = beta*u_t + (1-beta)*I_t - THRESHOLD * s_t
    s_t     = 1[u_t >= THRESHOLD] + (sigma(d_b) - stopgrad(sigma(d_b)))
    d_b     = (u_t - THRESHOLD) / (THRESHOLD + |u_t - THRESHOLD|)

| | d u_{t+1} / d u_t |
|---|---|
| **baseline** | `1 - THRESHOLD * sigma'(d_b)` - the reset is differentiated through the surrogate, and is contractive |
| **candidate** (reset-detached) | `1` - the reset is a **constant** in the backward pass |

The spike's surrogate is **not** abandoned: the spike still enters the loss
through the readout drive `s_t @ W_out`, where its surrogate derivative
applies. What changes is that the membrane's dependence on the input current
no longer passes through the spike gate - the path the no-reset ablation
showed to survive.

**The five required checks.**

| check | result |
|---|---|
| 1. the exact derivative | specified above, and implemented identically in the arm's forward |
| 2. useful gradients across repeated firing and reset events | **PASS** - see below |
| 3. the forward LIF behaviour unchanged | **PASS** - the forward signature (readout membrane, hidden spike sum and hash, readout-state hash) is **bit-identical** between baseline and candidate, in both the small model and the full task |
| 4. gradients finite and stable across the full 900-step sequence | **PASS** - finite in every configuration measured |
| 5. context-window gradients meaningfully larger, without unstable or misleading gradient paths | **PARTIAL** - the gradients are meaningfully larger and stable, but a short training run shows **no learning in either arm** |

**The gradient measurements.** Full task, readout loss:

| distance from response | baseline | candidate |
|---:|---:|---:|
| context window | 1.87e-23 | **7.96e-04** |
| 100 | 4.29e-05 | 6.85e-05 |
| 300 | 5.44e-07 | 3.58e-03 |
| 400 | 1.86e-07 | 3.61e-03 |
| 600 | 9.80e-16 | 2.31e-03 |
| 899 | 9.08e-23 | **9.47e-04** |

The candidate's temporal profile is essentially **flat**: the gradient no
longer decays with distance from the response. The readout-independent
(hidden-state) loss behaves the same way, with the context-window gradient
rising from 1.23e-20 to 3.32e-05 and the d=899 gradient from 5.93e-20 to
4.20e-05. In the small recurrent model the forward is likewise identical and
the context gradient rises from 1.35e-01 to 6.59e+02.

**Why check 5 is only partial.** With the candidate's larger gradients the
training run diverged at lr = 1e-3, so two smaller rates were compared, 60
steps each:

| configuration | mean loss over the first 10 steps | over the last 10 | improved |
|---|---:|---:|:--:|
| baseline, lr 1e-5 | 0.6240 | 0.6231 | marginally |
| candidate, lr 1e-5 | 0.6240 | 0.6235 | marginally |
| baseline, lr 1e-4 | 0.6221 | 0.6403 | no |
| candidate, lr 1e-4 | 0.6404 | 0.6315 | marginally |

Chance is ln 2 = 0.693, so **neither arm demonstrates learning**: the loss
stays near chance in every configuration. The candidate's gradient is
transmitted correctly and stably, but a correctly transmitted gradient is not
yet a learning one. Arm B therefore remains unqualified, and the seven-check
gate's learning demonstration is still unsatisfied.

**What follows.**

- The candidate is **not** adopted yet: it satisfies checks 1-4 and only part
  of check 5, and adopting it would change the learning rule before the arm
  learns.
- If adopted, it must be implemented **identically in arm C** and recorded as
  part of both arms' learning-rule specifications, with the baseline retained
  for comparison. The B-versus-C comparison must not acquire another
  uncontrolled difference.
- The remaining question is now specific: with a correctly transmitted
  gradient, why does the task remain unlearned? That is a question about the
  task's difficulty and the network's capacity, not about gradient transport.


### 7.12 BPTT Learning Qualification (the milestone now in progress)

The question has moved from *can the learning signal reach the past?* to *can
the network use that signal to learn?* `123515b` remains the baseline and
`40d68b0` the candidate-derivative diagnostic checkpoint; the candidate is
**not** promoted into the official learning rule.

`arm_b_learning_qualification.py` runs the four experiments, in the order the
reviewer specified, with the baseline and the candidate kept as separate
experimental conditions.

| experiment | what it establishes |
|---|---|
| **A** one-step gradient verification | on a frozen batch, does a step in the negative-gradient direction reduce the loss *locally*, and does a directional finite difference agree with the analytic gradient? If the loss does not decrease locally, the loss/gradient implementation is at fault before any longer training is attempted |
| **B** representational ceiling | can the untrained architecture represent the context-dependent mapping when supplied with an **idealised** (sustained) context representation? A least-squares linear readout on the hidden state is fitted on the train split and evaluated on held-out trials. This is a diagnostic, not a replacement task |
| **D** bounded optimization sweep | only after A-C: a **predefined** set of learning rates, a fixed step budget and a fixed evaluation procedure, with the success criterion taken from the contract |
| **C** context ablation | on any model that meets the criterion: correct / shuffled / removed context, to establish whether the behaviour depends on the context rather than on stimulus correlations |

**The bounds were fixed before the run and are not extended after seeing
results:** learning rates (1e-5, 1e-4, 1e-3), 100 training steps, 20 held-out
evaluation seeds per mapping, and a one-step verification over step sizes
(1e-6 ... 1e-1). A `--smoke` mode exists for code-path validation only and is
never used as evidence.

**The success criterion is the contract's**, unchanged: the held-out test
accuracy on the normal mapping must exceed the majority-class baseline **and**
the validation chance level, across the preregistered seeds. A loss below
chance at initialisation is not evidence of learning; what counts is a
reproducible improvement from the untrained baseline on held-out trials.

**Also pending in this milestone:** arms C and D still have no activity-regime
record, so the gate reports them MISSING. The measurement is straightforward
once instrumented - in BrainPy 2.8.2 a LIF registers only `V` as a state and
its spike is the *return value* of the update call, so the per-step spikes are
captured by recording the update's outputs.

**Standing:** the four properties remain separate, and none of them implies
the next: information preservation, information accessibility, gradient
transmission and successful learning.


### 7.13 The learning-qualification results: no configuration learns, and the gradient direction is sound

The bounded sweep ran to completion (background job `proc_40010c4b454b`).

**D - the bounded sweep: no configuration meets the contract's criterion.**

| configuration | train loss (first 20 -> last 20) | test accuracy (untrained -> trained) | criterion met |
|---|---:|---:|:--:|
| baseline, lr 1e-5 | 0.7841 -> 0.7877 | 0.550 -> 0.550 | no |
| baseline, lr 1e-4 | 0.7812 -> 0.7624 | 0.550 -> 0.550 | no |
| baseline, lr 1e-3 | 0.7787 -> 0.8134 | 0.550 -> 0.550 | no |
| candidate, lr 1e-5 | 0.7841 -> 0.7844 | 0.550 -> 0.550 | no |
| candidate, lr 1e-4 | 0.7927 -> 0.7828 | 0.550 -> 0.550 | no |
| candidate, lr 1e-3 | 0.7307 -> 0.7652 | 0.550 -> 0.550 | no |

The majority-class baseline on the evaluated held-out set is **0.550**, so
every configuration sits exactly on the majority class and none exceeds it.
The training loss stays around 0.78, which is **above** chance (ln 2 =
0.6931): the arm is confidently wrong, and the easiest descent direction is
the majority-class collapse. The contract's criterion demands beating that
collapse, i.e. learning the context-dependent mapping.

**A - the one-step verification: the gradient direction is sound.** On a
frozen batch of eight trials, a step in the negative-gradient direction
**reduces the loss** in both conditions:

| condition | base loss | \|g\| | step sizes that decreased the loss |
|---|---:|---:|---|
| baseline | 0.7238 | 7.30e-02 | 1e-2, 1e-1 |
| candidate | 0.7238 | 6.41e+02 | 1e-6, 1e-5, 1e-3 |

So the failure to learn is **not** a broken gradient direction. The candidate's
gradient is also far better scaled in the useful sense: it produces a
decrease at steps four orders of magnitude smaller than the baseline needs.

**A finite-difference check, and its limitation.** The directional finite
difference along -g does **not** agree with the analytic gradient: normalised
against -1 it reads **19.4** for the baseline and **0.001** for the candidate.
This is reported as a measurement, not as proof that the gradient is wrong:
the loss is **piecewise-smooth** in the parameters (the hard spikes are
piecewise-constant), so a finite difference across a finite displacement
crosses many spike boundaries and is not a reliable local-derivative check
for this substrate. The first version of this check was also invalid in two
separate ways - it compared the normalised derivative against -|g| instead of
-1, and it used an absolute displacement, which for the candidate (|g| = 640)
was a displacement of norm 6.4. Both were fixed; the remaining discrepancy is
recorded as a limitation of finite-difference validation for spiking
substrates, and the **one-step decrease is the primary check**.

**B - the representational ceiling: the architecture can express the mapping,
but the estimate is under-powered.** With an **idealised** (sustained)
context representation, a least-squares linear readout on the hidden state
reaches **0.750** held-out accuracy against a 0.50 chance level; with the
**real** brief context it reaches **0.200**, which is below chance and
therefore not interpretable as a ceiling. The linear readout was fitted on
only 20 trials for 64 features, so both numbers are under-powered and are
reported as such. What they support is that an idealised context is
*representable* in the hidden state, and that the brief context is not
linearly decodable - consistent with the context being present but not
robustly represented.

**Where this leaves the four possible causes.**

| possible cause | status |
|---|---|
| gradient direction | **ruled out** - the loss decreases locally in both conditions |
| representation | partially supported - representable under an idealised context (0.750), under-powered estimate |
| readout | not yet tested independently of the representation |
| optimization | **the leading explanation** - the easiest descent direction is the majority-class collapse, and the candidate's usable step scale (1e-6..1e-3) is poorly matched to the sweep's Adam settings |

**The next configurations, to be recorded as new conditions rather than as
extensions of the predefined bounds:** a batched gradient (several trials per
update, to reduce the variance of a one-trial-per-step gradient), a
class-balanced training objective (part of the learning-rule specification,
not of the task), and a longer training budget. The bounds themselves are not
widened after seeing results.

Arm B remains unqualified: the seven-check gate's learning demonstration is
still unsatisfied. The four properties remain separate - and this milestone
adds a fifth distinction that the reviewer named: a *correctly directed*
gradient is still not a learning one.


### 7.14 The batched condition (own configuration identity, own frozen protocol)

Configuration `b3_B_config_batched` (record `prototypes/results/b3_B_config_batched.json`,
background job `proc_6ab1ed6679e1`, exit 0): the ONLY change from the previous sweep is
that each optimiser update accumulates the gradient over BATCH_SIZE = 8
trials (mean over the batch). Same lr set, same 100 steps, same evaluation, same
criterion. No class balancing and no longer budget were combined - those are the next
separate configurations, in that order.

| configuration | train loss (first 20 -> last 20) | test acc (untrained -> trained) | majority | criterion met |
|---|---:|---:|---:|:--:|
| baseline_lr1e-05 | 0.8003 -> 0.7773 | 0.550 -> 0.550 | 0.550 | no |
| baseline_lr0.0001 | 0.7935 -> 0.6755 | 0.550 -> 0.550 | 0.550 | no |
| baseline_lr0.001 | 0.6913 -> 0.6913 | 0.550 -> 0.550 | 0.550 | no |
| candidate_lr1e-05 | 0.7851 -> 0.7830 | 0.550 -> 0.550 | 0.550 | no |
| candidate_lr0.0001 | 0.7809 -> 0.7877 | 0.550 -> 0.550 | 0.550 | no |
| candidate_lr0.001 | 0.7261 -> 0.7260 | 0.550 -> 0.550 | 0.550 | no |

**Result: batching alone does not produce learning either.** All six configurations again
sit exactly on the 0.550 majority baseline on held-out data. Notably the baseline at
lr 1e-3 drives the *training* loss down to chance level (0.6913 -> 0.6913) while the
held-out accuracy stays at the majority class - the training objective and the
contract's held-out criterion are being satisfied by different things, which is exactly
why the majority-collapse diagnosis matters. The candidate's gradients remain locally
useful (previous milestone) but still do not convert into held-out task performance.

Arm B remains unqualified. The gradient-direction / gradient-magnitude / gradient-
correctness distinctions stand as recorded; the finite-difference discrepancies remain
unresolved, not dismissed. Next configuration in the reviewer's strict sequence:
the class-balanced objective (a distinct learning-rule condition, own identity and
record), then a longer training budget.
