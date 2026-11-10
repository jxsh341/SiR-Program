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
