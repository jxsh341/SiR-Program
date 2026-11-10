# B3 analysis plan (FROZEN BEFORE EXECUTION)

This plan is frozen before any B3 benchmark run. It exists so that seeds
cannot be dropped after the fact and so that failures are decided in advance
rather than interpreted after seeing the numbers.

## 1. Pre-registered seed list

Seeds are **fixed in advance and every one of them is analysed**:

| role | seeds |
|---|---|
| training seeds (per arm) | 0, 1, 2, 3, 4 |
| trial seeds | the contract's train/validation/test splits (0-999, 1000-1499, 1500-1999) |

A seed is **never** excluded. If a run fails, it is reported as a failed run
with its failure status (see §3), and the pre-declared aggregation rules below
are applied to it.

## 2. Pre-declared outcomes, per arm, per information condition

| outcome | definition |
|---|---|
| **test accuracy** | correct trials / test trials, on the held-out split, no learning |
| **validation accuracy** | same, on the validation split, used for model selection only |
| **learning curve** | validation accuracy against training budget |
| **majority-class baseline** | accuracy of always answering the majority class of the training split |
| **reversal probe** | test accuracy with the reversed mapping (a control, not a success criterion) |
| **trainable parameters / total parameters** | reported per arm |
| **wall time, peak memory** | per arm, per condition |

## 3. Pre-declared failure handling

| failure | status label | treatment |
|---|---|---|
| non-finite gradient during training | `NONFINITE_GRADIENT` | the run is **kept** in the analysis with this status; the final reported value for that seed is the last finite checkpoint, and the seed is additionally reported as failed. Both numbers are shown |
| non-finite parameters or a crashed simulation | `NONFINITE_STATE` / `CRASH` | the seed is retained and reported as failed; it contributes to a **failure count**, and the accuracy statistics are reported **both** with and without failed seeds |
| no learning within the budget (validation accuracy at chance) | `NO_LEARNING` | a legitimate result, reported as a failure of the arm, not a missing data point |
| unstable training (accuracy oscillating above chance by more than a pre-set margin in the final quarter of training) | `UNSTABLE` | reported; the arm's mean is reported with and without unstable seeds |
| contract violation or information leak | `CONTRACT_VIOLATION` | the run is **void** and the comparison for that condition is reported as void, with the violation described |

**Aggregation:** means and standard deviations are reported over all pre-
registered seeds, with the per-status breakdown alongside. A run that does not
exist (an implementation not yet written) is reported as `NOT_IMPLEMENTED`, not
as a zero.

## 4. Primary contrasts

For each information condition:

| contrast | isolates | statistic |
|---|---|---|
| `B - A` | the learning rule, in our substrate (BPTT vs Icarus-style local) | difference in test accuracy (and in cost) |
| `C - D` | the learning rule, in BrainPy (BPTT vs STDP-family local) | difference in test accuracy (and in cost) |
| `C - B` | the simulator, under BPTT | difference in test accuracy |
| `D - A` | **NOT a clean simulator contrast** - it combines the simulator change with a change of local-plasticity implementation | difference in test accuracy, reported as a combined difference |
| interaction | `(C - D) - (B - A)` | reported explicitly, never averaged away, **and qualified**: the two local mechanisms are different implementations, so the interaction mixes a learning-rule effect with a rule-implementation effect |

**The factorial is not perfectly controlled, and the report must not pretend it
is.** The two local mechanisms differ: arm A is Icarus-style Hebbian updating
with an explicit exponential eligibility trace applied at the end of the step;
arm D is a pairwise spike-triggered STDP-family rule with decaying traces
applied on the event, with no separate eligibility state. They are reported as
**two specific implementations within a broader local-plasticity family**.

Consequences, stated in advance:

- `B - A` and `C - D` are learning-rule contrasts, each within one simulator.
- `C - B` is a clean simulator contrast, because both arms use the same
  learning rule (surrogate-gradient BPTT).
- `D - A` is a **combined** simulator-and-rule difference and is labelled as
  such wherever it appears.
- The interaction is **qualified**: a difference between the two learning-rule
  contrasts may reflect the local rule implementations rather than a
  simulator-specific effect.
- A clean simulator comparison under local learning would require the **same**
  local rule implemented in both environments. That is not the present
  experiment; if it is wanted later it is a separate, additional arm.

Even if both BPTT arms qualify, the result compares **two specific
local-plasticity implementations against BPTT** on one task. It does not
establish a universal ranking of local learning against gradient-based
learning.

Reported with per-seed paired differences (the same trial seeds in every arm),
a bootstrap confidence interval over seeds, and the effect size. Where the
per-seed values are bounded (accuracy), the bootstrap is over seeds.

## 5. Success criteria

- **Task-level:** an arm succeeds if its test accuracy exceeds the
  majority-class baseline and its validation accuracy exceeds chance, across
  the pre-registered seeds.
- **Mechanism-level conclusion:** drawn only if the contrasts above are
  supported by the paired per-seed analysis and the failure-status breakdown
  is reported.
- **No conclusion is drawn from an arm that has `NOT_IMPLEMENTED` status.**
- The result may be "neither mechanism is better under this task", and that
  is an acceptable outcome.

## 6. Explicitly out of scope

- B3 does not authorise changing Icarus's learning rule or substrate.
- B3 does not test computational speed (that was B2/B2b, and BrainPy lost on
  CPU sparse workloads); it reports cost as a *learning* cost.
- B3's conclusions are scoped to this task, this substrate size and these
  information conditions.

## 7. Integrity

Before any run, `prototypes/brainpy/b3/prereg_integrity.py` verifies that the
contract digest, the split digests, this document's hash and the arm
specification's hash match the frozen manifest, and that all contract tests
pass. A mismatch refuses the run.
