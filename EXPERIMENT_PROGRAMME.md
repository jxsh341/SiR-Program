# EXPERIMENTAL PROGRAMME — E0 to E6

**Adopted 2026-11-06** after the first real-substrate milestone. Replaces
the provisional P0–P6 roadmap in `RECONNAISSANCE_REPORT.md` §10.

The organising principle: **each experiment must close a specific
architectural gap, and must be able to FAIL.** A null is a result.

---

## The ladder

| exp | objective | depends on | status |
|---|---|---|---|
| **E0** | real-substrate information transfer: does the real Icarus's real response improve the real ALS on a task the ALS's own representation cannot solve? | nothing beyond Option A | **COMPLETE — frozen** |
| **E1** | clean interoperability: the documented ALS activity port and the documented Icarus stepping API, replacing the interim routes | REQ-ALS-1, REQ-ICA-1 | **READY — both references proven** |
| **E2** | stateful temporal integration: does the long-horizon mechanism that motivated the hybrid actually transfer to the real substrate? | REQ-ICA-1, REQ-ICA-3 | blocked on E1 |
| **E3** | cross-subsystem learning and memory: do ALS BPTT and Icarus Hebbian interact productively — learning transfer, retention, stability, interference? | E1, E2 | blocked on E2 |
| **E4** | bidirectional exchange: **ALS → Icarus → ALS** — can the two participate in a RECURRENT process rather than passing information one way? | E1 (ALS port), Option A (Icarus trial granularity) | **READY — does not need REQ-ICA-1** |
| **E5** | coordinated hybrid computation: which execution strategy — independent, sequential, parallel, coordinated cycles — is actually best? | E4 | blocked on E4 |
| **E6** | comparative learning and generalisation benchmarks | E5 | blocked on E5 |

---

## E0 — COMPLETE, FROZEN

**Question.** On the REAL ALS and the REAL Project Icarus, does the
combination beat the real ALS alone, and is the improvement attributable to
the Icarus's specific information?

**Result** (held-out, 5 seeds × 2 restarts; baseline = the majority-class
rate of the exact test split, 0.6923 — not 0.5):

| arm | held-out | above baseline |
|---|---|---|
| ALS alone | 0.6308 ± 0.1099 | 1/5 |
| **hybrid** | **0.9846 ± 0.0427** | **5/5** |
| shuffled Icarus response | 0.6231 ± 0.1449 | 1/5 |
| random channel | 0.6462 ± 0.0623 | 0/5 |

`hybrid − als_only = +0.3538 ± 0.0919` (5W/0L/0T);
`hybrid − shuffled = +0.3615 ± 0.1150` (5W/0L/0T);
`hybrid − random = +0.3385 ± 0.0785` (5W/0L/0T). The controls are
indistinguishable from one another.

**FROZEN.** Task, arms, protocol, results and success criteria are fixed.
The result files are checksummed in `prototypes/results/e0_FROZEN.json`
and the commit is tagged `e0-frozen`. Later experiments must not modify
these artefacts or re-interpret them.

---

## E1 — clean interoperability

**Objective.** Replace the two interim routes with the documented ones.

| interim route (E0) | documented route (E1) | requirement |
|---|---|---|
| the Icarus's response in a reserved node-feature column | the ALS's documented activity port | REQ-ALS-1 |
| the Icarus driven one whole trial per ALS step | the Icarus's stateful stepping API | REQ-ICA-1 |
| the Icarus's spike COUNTS over a trial | the Icarus's per-timestep spikes | REQ-ICA-3 |

**Both references are already PROVEN and handed over:**

| artefact | claim | result |
|---|---|---|
| `requirements/reference/ALS_activity_port.patch` | additive; the ALS's own suite unaffected | **126 passed before, 126 after** |
| | the ALS consumes the port | representation changes by **1.1663** |
| | gradients reach the projection | **non-zero** on every parameter |
| `requirements/reference/lif_stateful.py` | bit-for-bit equivalent to `simulate_lif` | spike times identical; final membrane max diff **0.000e+00** |
| | bin-wise driving reproduces the single trial | **3 = 3** spikes (today: 3 vs 6) |

**Exit criterion.** The same experiment, re-run with the documented
routes, gives the same conclusion. If it does not, the difference is
itself the finding — the interim route and the documented route are not
interchangeable, and that must be known.

**Note.** E1 does NOT change E0's conclusion. It changes the *mechanism* by
which the conclusion is reached.

---

## E2 — stateful temporal integration

**Objective.** Does the **memory-horizon mechanism** transfer to the real
substrate?

This is the experiment the whole architecture was motivated by, and the
one that cannot be run until REQ-ICA-1 lands. The prototype's toy result
established that the benefit comes from the spiking substrate's
**long-horizon state** — shortening its horizon killed it (+0.2902 ±
0.1948, 5W/0L/1T) while removing the explicit `trace` field did not
(−0.0053, not significant).

**Design.** With the real Icarus drivable in bins, run the E0-style task
with the substrate's memory horizon manipulated:

| arm | what it tests |
|---|---|
| real Icarus, full horizon | the mechanism exists on the real substrate? |
| real Icarus, shortened horizon (leak/decay increased) | does killing the horizon kill the benefit, as it did on the toy substrate? |
| real Icarus, no explicit trace field | is the carrier the substrate's state, as the toy controls showed? |
| ALS alone, same forgetting factor | is the integration still not redundant? |

**Exit criterion.** The horizon manipulation reproduces the toy result's
pattern on the real substrate. If it does not, the mechanism claim does
not transfer and must be corrected in place.

**Risk.** This is the experiment most likely to produce a null, and a null
here would invalidate the programme's central mechanistic claim. That is
why it must be run rather than assumed.

---

## E3 — cross-subsystem learning and memory

**Objective.** Do the two learning mechanisms interact productively?

The ALS learns by global BPTT; the Icarus learns by local rate-form
Hebbian updates on existing structural edges. The prototype's
`OwnershipRegistry` and `UpdateArbiter` exist to keep them apart, and the
real Icarus's plasticity is verified to be genuinely applied.

**Measure** (the directive's list): learning transfer, retention,
stability, interference. Each as a held-out number with a CI, against the
majority-class baseline.

**Exit criterion.** At least one of transfer / retention / stability is
measurably better with both learners active than with either alone, and
the interference measure shows the two do not corrupt each other.

---

## E4 — bidirectional exchange: ALS → Icarus → ALS

**Objective.** Can the two systems participate in a **recurrent** process
rather than passing information one way?

**This is the most important experiment after E0**, and it does **not**
need REQ-ICA-1: the trial-granular Option A architecture already supports
it. The loop is:

```
ALS step t  ──► per-node drive ──► three population rates ──► Icarus trial
    ▲                                                       │
    └────── reserved channel / documented port ◄── spike counts
```

**What it enables.** Whether the ALS→Icarus direction is *useful*, not
merely present. Today the three population rates are quantised from the
ALS's per-neuron drive, and the reduction's cost is measured but not yet
exploited.

**Design.**
- **stability**: the loop has positive gain (the prototype measured
  divergence over 2000 steps with an unbounded channel). The bounded
  activity encoder exists for this; the real loop must be run long enough
  to see it.
- **modulation**: does the ALS's context change the Icarus's response in a
  way that matters? Measured by comparing the Icarus's response under
  different ALS states with everything else held fixed.
- **recurrence**: does the closed loop beat the open (one-way) one?

**Controls.** the shuffled Icarus response (again), a random drive, and
the open loop.

**Exit criterion.** A measured difference between the closed and open
loops, with a CI. If the closed loop does not differ, that is a finding
about the architecture — and per the directive, "we should not assume that
this is necessarily the optimal architecture. It needs experimental
comparison."

---

## E5 — coordinated hybrid computation

**Objective.** Which execution strategy is actually best: independent,
sequential, parallel, or coordinated computational cycles?

The prototype's `TimingContract` already handles both clock relationships
(ALS faster / ALS slower) with a time accumulator, a drive reduction at
bin boundaries, and residual-time carry. That machinery is built for this
experiment and has not yet been exercised against the real substrates.

**Exit criterion.** A comparison of at least three execution strategies on
the same task, paired, with CIs — and an explicit statement of which is
best and by how much.

---

## E6 — comparative learning and generalisation benchmarks

**Objective.** Does the integration improve learning efficiency or
generalisation, not just single-task accuracy? And does any of it survive
a change of task, topology or scale?

**Exit criterion.** Generalisation results on held-out topologies and
scales, with the trivial-baseline discipline applied throughout.

---

## The rules that apply to every experiment

Carried forward from the programme's history and from the E0 review:

1. **The baseline is the majority-class rate of the exact test split**,
   never 0.5. On E0's task it was 0.6923.
2. **The identifiability gate runs on the SAME evaluation population as
   the arms.** E0 originally reported the gate over the whole task and the
   arms over the test split; the numbers were both correct but not
   comparable, and the report did not say so. The gate now runs on the
   test split.
3. **Paired per-seed differences with a CI**, not two point estimates.
4. **A control that could have produced the same result.** E0's
   shuffled-response arm is the model: without it, "the hybrid won"
   could have meant "an extra input dimension helped".
5. **A null is a result**, and must be reported as plainly as a positive.
6. **Per-seed values printed beside any aggregate.** A mean with a wide CI
   can hide a bimodal outcome.
7. **Every quoted number verified against the stored file**, by a script,
   before it is written down.
8. **A previous milestone is frozen** and is not re-interpreted when later
   experiments run.
