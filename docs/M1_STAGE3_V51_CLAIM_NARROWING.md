# V5.1 — the claims that stand, and the claims that are withdrawn

**Scope of this document.** It states what the v5.1 execution may and may
not be said to have demonstrated, in light of the verification-path audit
(`docs/M1_G2_G3_V51_VERIFICATION_AUDIT.md`, findings F10 and F11). It
changes **nothing** in the frozen package: the v5.1 freeze is intact, all
94 pins match, the historical execution is not reopened, and the recorded
results are unchanged. This document narrows the *interpretation* of the
historical experiment, which is a different act from altering it.

**Date:** 2026-11-20. **Status:** the narrowing below is recorded; the
historical results are retained as they were.

---

## 1. Why the claims needed narrowing

The audit established two facts about the frozen execution, both read from
the artefacts themselves:

* **F10 — the A4 specificity control never ran.** `_donor_state_for` is
  defined (`scripts/v51_execute.py:148-171`) and never called: the call
  site passes `None` (`:264`). With no donor, the `shuffled` manipulation is
  silently skipped, and all 8 `e2e-md-als-shuffled` units record
  `memory_manipulation = {"requested": "shuffled", "applied": "none"}`. The
  shuffled arm carries the **same state hash** as the intact arm
  (`619ac4b668b1bc4e` for both): it is a duplicate arm, not a control.
* **F11 — the acquisition phase never encoded.** The executor truncates the
  acquisition phase at six steps (`v51_execute.py:232`). In **all 56
  executed units** the artefacts record `acquisition.reached_resource =
  false`, `n_encode_events = 0`, `encode_events_acquisition = []`,
  `discovery.phase1_encode_events = 0`. The encode happens later, in the
  **test** phase (`encode_events[0].step` = 61/67/62, `phase = "test"`).
  `readback_enabled_during_acquisition` is a *declared* `False`
  (`stage3_matrix_v51.py:530`), so the evidence block could not detect this.

Neither finding says the data are worthless. Both say the evidence supports
narrower statements than the original claims.

## 2. What v5.1 may still be reported to show

These are the observations themselves, and they stand:

| # | Reportable statement | Where it is recorded |
|---|---|---|
| R1 | The observed task-completion outcomes for every arm and seed | `results/m1_stage3_v51/execution/units.json` → `md_complete`, `endpoints` |
| R2 | The observed differences **between** the ALS conditions (intact / blanked / off / shuffled / icarus-only / no-perturbation / stateless) | the same file, per arm |
| R3 | The recorded read-back behaviour (what was retrieved, when, with what confidence and delay) | `readback_trace`, `readback_identity`, `readback_delay` |
| R4 | The recorded state hashes and execution details | the `state_hash` per unit; the append-only attempt ledger |
| R5 | The recorded perturbations and whether each fired | `perturbations`, `discovery.perturbation_fired` |
| R6 | The fact that the frozen package is intact and the freeze verifies | `FROZEN_PROTOCOL_MANIFEST.json`; 94/94 pins; safeguards PASS |
| R7 | The recorded oracle isolation (never used in the production unit) | `oracle_instrument_used`; the G7 check `oracle_not_used_in_production_unit` |
| R8 | The fact that `md_complete` was derived from recorded endpoints rather than from unit status | `stage3_matrix_v51.py:629-650` |

**R2 in particular is a statement about differences, not about mechanism.**
The arms differ in their recorded outcomes; that comparison is real.

## 3. What must be withdrawn or marked unestablished

| # | Withdrawn claim | Why | What replaces it |
|---|---|---|---|
| W1 | "A4 demonstrated that the coordinator follows shuffled memory content." | The A4 manipulation was never applied; the shuffled arm is the intact arm. | *The shuffled arm was a duplicate of the intact arm. The experiment did not test content-specificity.* |
| W2 | "D3 demonstrated that the memory was acquired before the test phase." | No acquisition-phase encode occurred in any of the 56 units. | *No acquisition-phase encode was recorded. The encode occurred inside the test phase.* |
| W3 | "The experiment established the intended anti-circularity property." | The premise it rested on (W2) did not hold in the executed run. | *Anti-circularity was not demonstrated. The read-back answers from a cue encoded moments earlier in the same phase.* |
| W4 | "H1 and H2 have their original full causal interpretation." | The missing acquisition phase and the absent specificity control weaken every causal reading of the observed differences: the differences remain real, but the mechanism attributed to them is not established. | *H1 and H2 are supported as differences between conditions; their causal attribution is qualified by the unexecuted control and the failed acquisition phase.* |
| W5 | "G7's evidence shows the gate checked the decoder the run selected." | G7 builds its read-back from the in-run G3 selection, but the production runner overwrites it with the one loaded from the on-disk `gates.json` (`stage3_matrix_v51.py:435-440`); in the recorded prior gate runs G7's observed `decoder_sha256` was empty or stale. | *The decoder identity binding between G3's selection and G7's observed state is not established in the recorded runs.* (F9.) |
| W6 | "The expected-class gate constrained the G3 verdict." | The package writes `expected_class` ("SUCCEED"/"FAIL"); the analysis reads `expected` ("fail"/"succeed") — a different key and case — so the expected-class lists are always empty. | *The expected-class gate was not exercised as written.* (F13.) |

W5 and W6 are reporting defects in the gate/analysis machinery, not
statements about the experimental arms; they are recorded here so that no
reader of the gate artefacts over-reads them.

## 4. The narrower claims that are still available

Stated positively, and no wider:

* **N1.** Under the frozen v5.1 conditions, the intact ALS arm and the
  ALS-disabled arms produced **different** recorded task-completion
  outcomes and different recorded read-back behaviour. *(R1, R2, R3.)*
* **N2.** The ALS read-back was **decision-relevant** in the recorded
  runs: the ALS arm's `target_without_readback` was null in 8/8 units,
  whereas the Icarus-only and no-perturbation arms' was not — consistent
  with the read-back, and with the belief-map channel, being the sources in
  those arms respectively. *(The audit marks the Icarus/no-perturbation
  channel as UNCLEAR — it did not exhaustively trace the perceived-cell
  path.)*
* **N3.** The frozen package is mechanically intact and its integrity
  evidence is sound: the freeze verifies, the pre-flight verifies the
  authorization bindings and the constructed-unit set, the ledger is
  append-only, and the oracle was never used in the production unit. *(R6,
  R7.)*
* **N4.** The memory *is* present and is read out in the recorded runs —
  the recorded read-back behaviour shows a decoded cell that influences
  action selection. What is **not** established is that it was acquired in
  a separate phase, or that its content was specific to the encoding.

## 5. What follows, and what does not

**This narrowing does not retroactively touch the M1 grid.** They are
different experimental packages, and the M1 grid carries its own
state-ownership and measurement-isolation evidence: 16/16 cells, 0 limit
violations, 0 not-evaluated capabilities, 0 runs with a missing
prerequisite, every cell `learning=acquired → continuity=reused →
coordination=reused`.

**It does not invalidate the recorded observations.** R1–R8 stand. The
conclusion of the v5.1 experiment is narrower than its original claim, and
the narrowing is stated here rather than left implicit.

**The repairs belong to a future protocol, not to the historical package.**
The next version must (a) build the donor state and **fail closed** if it
cannot be applied, with an endpoint requiring `applied == requested`;
(b) give the acquisition phase a budget that can reach the resource and
record the acquisition facts as *observed* events, not declared values;
(c) bind G7's read-back to the decoder the gate actually selected; and
(d) make every gate's evidence identify the substrate state it evaluated.
The full prioritised list is in the audit document, §6.

## 6. A note on why this was not caught earlier

The v5.1 package passed every integrity check it carried: the freeze
verified, the pre-flight verified, the ledger was append-only, the oracle
was isolated, the endpoints were derived from records. **Every one of those
checks was about the package's integrity — and all of them passed. The
defects were in whether the package executed the *scientific design*, which
no integrity check was looking at.**

That is the generalisable lesson, and it is why the next protocol's
integrity evidence must include checks that the acquisition happened, that
the manipulation was applied, that the gate used the state it claims to
use, and that the verdict's state is identifiable — not merely checks that
the files were unchanged.
