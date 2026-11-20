# Protocol decision: `window_hops=2` as the M1 candidate configuration

**Decision record.** Date: 2026-11-20. Status: **prepared, pending the
owner's countersignature** (see §8). Related: `docs/M1_VERIFIER_CONTRACT.md`,
`docs/M1_REPEATABILITY_REPORT.md`.

> **Independent review (2026-11-20), recorded.** The review supports
> adoption: *"I support adopting window_hops=2 as the M1 learning candidate,
> retaining window 1 as the control. However, this remains your
> countersignature and protocol decision. My recommendation is not
> authorization to alter the harness or frozen evidence."* That boundary is
> respected: **no harness code and no frozen evidence was changed.** The
> substrate's default window remains `WINDOW_HOPS_LEG1`, the harness selects
> the window per grid cell, and the countersignature line in §8 below is
> deliberately unsigned.

---

## 1. The decision

**The cue-gated leg-2 acquisition arm (`window_hops=2`) becomes the M1
candidate configuration for the `learning_and_adaptation` capability.**
The leg-1 window (the substrate's frozen default) is **retained as the
control** in every experiment that exercises the candidate configuration.

This is a decision about the **candidate configuration** — the configuration
under which M1's learning capability is exercised and measured. It is not a
change to the substrate's default, not a change to any frozen artefact, and
not a claim.

## 2. What it means in practice

* The M1 learning verifier runs under the leg-2 arm wherever the candidate
  configuration is exercised.
* The leg-1 window is run **in the same grid, on the same seed bases**, as
  the control. Without the control in the same run, a difference between the
  windows is attributable to the harness rather than to the mechanism.
* The substrate API's **default remains leg-1**. The window is selected
  through the adapter's existing seam, exactly as before. The API version
  stays `1.1.0`.
* The historical window-1 experiments keep their meaning and their numbers.
  They were the control, and they remain the control.

## 3. The evidence the decision rests on

| Finding | Measurement |
|---|---|
| The arm produces learning where the default does not | learning demonstrated **8/8** in the window-2 arm and **0/8** in the window-1 control, over the 16-cell window grid |
| The other capabilities are unaffected | the other five capabilities **8/8 in both** windows |
| The effect is cue-specific | the acquired cue retrieves at 98–131 Hz; every **other** location cue retrieves at **0.0 Hz** (the wrong-cue control) |
| The mechanism is measured on the M1 path, not inferred | leg-2 edges into the readout: **0** under leg-1, **2** (L_C) and **5** (L_D) under the arm; **935** and **6252** edges changed in total |
| The mechanism does not create connections | every measured edge **pre-existed** with a non-zero baseline weight; one inhibitory edge per arm cell was driven to **exactly zero** |
| The state survives the continuity restore | the association the learning verifier established is **reused** by the continuity and coordination verifiers — recorded per run by the contract, not asserted once |
| The apparent stability boundary was the verifier's | at dose 40 the mechanism reaches **214–220 Hz** with all six capabilities held; the two failures were caused by the coordination verifier's redundant re-acquisition |
| The measurements are auditable | every verdict is tied to the substrate state it was measured against (state fingerprint), and the verifier contract's rules are mutation-proven (**10/10 mutants killed**) |

## 4. What this decision does NOT change

* **Not the substrate's default.** `fly`'s default remains leg-1; the
  extension is additive and default-preserving, and the frozen leg-1 path
  was proved **identical at the decision-function level** (same eligibility
  sets on the real matrix with real measured firing rates for every cue).
* **Not the API version.** `API_VERSION` stays `1.1.0`.
* **Not any frozen artefact.** The 94 v5.1 pins are intact and the
  safeguards pass; no preregistration, seed manifest, authorization record
  or historical result is modified.
* **Not a Level 2 claim.** M1 remains a bounded experimental demonstration.
  Level 2 requires more than a six-capability demonstration.
* **Not a retroactive re-labelling.** The window-1 experiments were the
  control. They are not restated as arm results.

## 5. The alternatives considered

| Option | Why it was not chosen |
|---|---|
| **Keep window 1 as the candidate** and leave the arm as an exploratory arm | The arm is the only configuration in which the learning capability is demonstrated at both previously underperforming locations (L_C and L_D). Keeping leg-1 as the candidate would mean the candidate configuration demonstrably fails the capability it is supposed to demonstrate. |
| **Adopt the arm and drop the control** | Without the leg-1 control in the same grid and on the same seed bases, no difference between the windows is attributable to the window rather than to the harness. The control is what makes the candidate configuration's claim checkable. |
| **Adopt the arm at dose 40 only** (the highest dose) | The higher dose was the one whose apparent stability failure drove the earlier interpretation. It is now explained, and the mechanism reaches 214–220 Hz there — but a candidate configuration should be the *demonstrated* operating point across the grid, not the most aggressive one. Dose remains a factor, not a candidate. |
| **Defer the decision until the next protocol freeze** | The decision does not depend on the freeze: the candidate configuration is a harness-side selection through an existing seam, and the evidence package (the grid under the contract) is being produced now. Deferring would leave the programme without a stated candidate while the evidence accumulates. |

## 6. What the decision requires next

1. **The evidence package**: the full 16-cell window grid re-run under the
   settled verifier contract (the control and the arm, same seed bases).
   **DONE (2026-11-20).** The 16 cells under the contract: the five
   non-learning capabilities **16/16**; learning **0/8** in the control and
   **8/8** in the arm; end-to-end task success **0/8** control and **8/8**
   arm; **0 limit violations, 0 not-evaluated capabilities, 0 runs with a
   missing prerequisite**; every cell's learning capability acquired the
   association and every continuity and coordination capability reused it.
   The readouts reproduce the committed values exactly. Artefact:
   `results/m1_repeatability_contract_grid/repeatability-real-window-aggregate.json`.
2. **A new protocol version** carrying the candidate configuration, with its
   own preregistration, seed manifest, freeze manifest and — after an
   independent read-only review — its own execution authorization. The
   decision here does **not** substitute for any of those steps, and no
   acceptance claim rests on the candidate configuration until they exist.
3. **The dual view in the acceptance metric.** A capability whose
   prerequisite is absent is NOT EVALUATED and leaves the *capability-level*
   denominator; the *end-to-end* view counts that run as a **failure**. Both
   views are reported, so a system cannot look more capable by excluding
   difficult cases.

## 7. Boundaries of this decision

* It covers the M1 loop's `learning_and_adaptation` capability only. The
  other five capabilities are exercised under the same candidate
  configuration by the loop, but this decision makes no claim about them
  beyond what the grid shows.
* It does not extend to the G2/G3 or V5.1 runners. Those have their own
  verification paths, which are under a separate read-only audit (the V5.1
  package is closed and immutable; G2/G3 is unexecuted).
* It does not change what the substrate's mechanism *is*: window 2 selects
  **cue-gated** leg-2 eligibility, and it acts on pre-existing, previously
  unreachable synapses. It changes their effective accessibility, not the
  anatomy.

## 8. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Prepared by | the agent, on the evidence in §3 | 2026-11-20 | recommended: adopt |
| Programme owner (countersign) | — | — | ☐ adopt ☐ adopt with changes ☐ reject |

Until the owner's line is completed, the candidate configuration used by
the M1 harness is the **leg-1 window** (the substrate's default), and the
leg-2 arm is exercised as a **demonstration arm** — which is how every
number in §3 was obtained, and how the grid now running was set up. The
grid is decision-independent: it crosses both windows on the same seed
bases, so it serves as the evidence package whichever way the decision goes.
