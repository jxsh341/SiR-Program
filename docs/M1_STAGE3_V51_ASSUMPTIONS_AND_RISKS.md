# M1-STAGE3-V5.1 — Assumptions and Risks

**Protocol:** M1-STAGE3-V5.1 · **Status:** DRAFT — not frozen, not authorized · **Date:** 2026-11-16
**Machine-readable form:** `results/m1_stage3_v51/validation_report.json`

---

## 1. Standing assumptions

### A1 — The ALS's delivered checkpoint is the ALS's real capability

The substrate is the ALS's own delivered trained base checkpoint, restored exactly and hash-bound. **Assumption:** that checkpoint represents the ALS's trained capability in its own cue regime, and that the cue codebook G3 fitted is the right addressing for that checkpoint.

*Status:* verified in G3 (held-out accuracy 1.0 over 448 instances; baseline 0.071) and G7 (the unit's recorded checkpoint hash == the frozen hash).

*Risk:* the checkpoint was trained for the ALS's own task, not for spatial navigation. V5.1 does **not** assume the ALS can carry an arbitrary spatial code — it measures what this checkpoint can carry under this addressing.

### A2 — The cue protocol is the correct addressing

The G3 measurement established that a location must occupy a **cue slot** in the ALS's native observation protocol; a flat one-node feature vector measures 0/8 at every horizon. **Assumption:** the runtime presents exactly what the calibration presented.

*Status:* enforced by construction. The encode and decode share one frozen codebook; `present_cue(cell, row)` **requires** the row and **verifies** it against the adapter's own codebook (length and element-wise tolerance `1e-9`), refusing a mismatch rather than presenting the wrong vector.

*Residual risk:* the runtime reproduces the *calibration's* addressing, not the *training's* full distribution. The pre-episode history is discarded at the encode and the protocol's pre-presentation blank applied, because the ALS's own `capture_trial_states` starts every instance from `model.initial_state(...)`. With the episode's pre-encode history retained, the delay-6 decode of the same cue degrades from `(4,4)` to the adjacent `(3,4)` — measured 2026-11-16. **This is a narrow, measured deviation from the raw training regime, and it is disclosed here.**

### A3 — The environment's truth is not reachable by the cognitive system

**Assumption:** the coordinator, the planner, the environment representation, the debug metadata and the scenario configuration contain no resource coordinate.

*Status:* G1 passes. The coordinator's resolution order is objective → associative → **perceived cell** → ALS read-back → `None`, and `None` is honest failure, never a world-derived fallback.

*Risk:* the **perceived cell** is a new channel. It is legitimate (perception-derived, from the task's own `sense` action) but it is a channel that did not exist in V5. It is deliberately unavailable in the test phase, where the perturbation invalidates the belief.

### A4 — The ORACLE cannot leak into an experimental arm

**Assumption:** the ORACLE read-back — which answers with the *true* resource cell — is used only by G4 and G5.

*Status:* three independent guards, each sufficient on its own: the production runner **raises** on an ORACLE read-back; the coordinator requires an explicit `allow_oracle=True` opt-in that only the gate scripts set; and every episode records `oracle_instrument_used`. G7 verifies the production unit ran with it `False`.

*Residual risk:* a future code change could weaken one guard. The three are deliberately independent so that weakening one does not open the channel.

### A5 — The discovery is not circular

**Assumption:** the acquisition phase finds the resource without depending on the memory it creates.

*Status:* the acquisition phase runs with `als_readback = None`; the agent discovers the cell by sensing; the encode addressing is supplied independently through `als_codebook`. G7 verifies `readback_enabled_during_acquisition: False` and that the perceived cell equals the truth cell.

*Residual risk:* the acquisition phase ends at the **discovery**, not the encode, so that arms with no ALS (which have nothing to encode) face an identical end condition. This is a design choice with a cost: the phase boundary is defined by a perception event rather than a memory event, so the two phases are not separated by the memory operation itself.

### A6 — The statistical plan is adequate for the claim

**Assumption:** n = 8 with exact McNemar supports the mechanism-level claim.

*Status:* the minimum attainable two-sided p at n = 8 is 0.0078125, and significance requires b ≥ 6 of 8 concordant pairs.

*Risk:* **not** adequate for every plausible effect size. An effect present in fewer than 6 of 8 seeds will not reach significance, so a null result remains consistent with a small effect. This limitation is preregistered.

---

## 2. Risks

### R1 — The wiring fails again in the experimental path

*Risk:* the V5 failure was precisely this: the gates passed and the pathway did not work.

*Mitigation:* **G7 now runs the production runner on the real arm.** It does not re-implement an episode. A separately implemented calibration pathway would test a path the experiment never takes.

*Residual risk:* G7 runs **one** calibration seed through **one** arm. It cannot prove the wiring is correct for all 56 units. *Mitigation:* every unit independently records `readback_identity` (candidate, config, delay, threshold, decoder hash, checkpoint hash) and its full `readback_trace`, `encode_events`, `acquisition`, `discrimination` and `verification` blocks. A unit whose read-back identity cannot be stated is not evidence — it is visible as such.

### R2 — The read-back degrades outside the calibration regime

*Risk:* the decoder was fitted at delay 6 under the cue protocol. A different delay, or a cue presented in a different regime, may decode inaccurately.

*Mitigation:* the delay is frozen at 6; the adapter advances the ALS by exactly `readback_delay` blank steps and then **holds** the state at that horizon, so a read-back taken later cannot silently drift out of the validated regime.

*Residual risk:* the hold makes the read-back robust but also means the memory is *frozen* after the horizon. If the task's true delay were longer, the system would be reading a held state rather than a continuing one. **This is disclosed and is a property of the frozen design, not an accident.**

### R3 — The two-phase structure weakens the task

*Risk:* splitting the episode at the discovery changes the task's difficulty relative to V5's single-phase design.

*Status:* the scientific design is unchanged and V5's design was never executed scientifically, so there is no V5 baseline to compare against. The two-phase structure is required by D3: without it, the discovery and the memory are the same operation.

### R4 — The seed allocation is shared with V5

*Risk:* reusing V5's seeds could be read as a reuse of V5's results.

*Status:* V5 produced **no scientific observation** — 0/56 units completed for an implementation reason. No outcome-dependent selection was made. V5's evidence is preserved, immutable, and never merged with V5.1's.

### R5 — A passing G7 is over-read

*Risk:* a green G7 is taken as evidence for the hypothesis.

*Mitigation:* stated in the design, the preregistration, the validation report and the gate's own summary: **G7 establishes that the experiment can test the hypothesis, not that the hypothesis is true.**

### R6 — The ALS substrate is external to the SIR program

*Risk:* the ALS is a separate repository with its own environment and training pipeline; the integration is a port.

*Status:* the checkpoint is used read-only; the ALS repository is unmodified and clean (0 dirty files). The integration is hash-bound and the state-interface boundary is exercised by the two-phase structure.

*Residual risk:* the ALS's internal state representation is not the SIR program's. The read-back is a *port*, and its contract is verified by G3 and G7 rather than assumed.

### R7 — The candidate is chosen on calibration data that the gates also use

*Risk:* G3 selects the candidate and G7 tests it on the same calibration seeds.

*Status:* G3's selection uses held-out instances (448) from the calibration set; the experimental seeds are disjoint from the calibration set. This is the standard calibration/evaluation split, but it does mean the calibration seeds are not independent evidence for the *selected* candidate.

### R8 — Scope discipline

*Risk:* a wiring repair becomes a redesign.

*Mitigation:* **no additional arms, no sample-size change, no endpoint change, no new research phase, no second review cycle.** The seven arms, n = 8, the 56 units, the three parameters, the endpoints, the statistics and the decision rules are carried forward unchanged from V5, and the preregistration records that explicitly.

---

## 3. Retained historical findings

### F1 — Previous Hybrid runs used an untrained ALS checkpoint

The frozen `load_real_als` never loads a checkpoint (`torch.load` appears zero times in `src/integration/als_real.py`). The V5 execution was an instance of the same failure.

**Those results are not invalidated.** They are, however, **not tests of trained ALS memory** and must not be interpreted as such. V5's execution is likewise classified as an implementation failure, not a negative scientific result.

### F2 — The V4 package and evidence stand

No reinterpretation of V4: its scientific and governance conclusions stand as recorded.

---

## 3a. Three limitations preserved in the final scientific interpretation

Owner directive, 2026-11-16: these are **preserved in the final scientific interpretation** and are **not** to be eliminated by expanding the experiment, introducing another gate, increasing the sample size, or redesigning.

| | Limitation | Consequence for interpretation | Detection mechanism |
|---|---|---|---|
| **A** | **Fixed-horizon memory.** The ALS is held at the frozen horizon. | The experiment tests **retrieval under a controlled delay** — not indefinite memory persistence or unrestricted temporal continuity. | The hold is enforced in the adapter; the horizon is recorded per unit |
| **B** | **Calibration versus experimental generalization.** G3 and G7 share the calibration seeds (G3 uses held-out instances; the experimental seeds are disjoint). | The **experimental results are the independent evidence** for the hypothesis. A passing G7 is not evidence for the hypothesis. | The calibration/experimental split is recorded in the seed manifest |
| **C** | **G7's limited coverage.** G7 validates one seed through one arm. | A single green gate cannot certify all 56 units. | The **per-unit diagnostic records** — `readback_identity`, `readback_trace`, `encode_events`, `acquisition`, `discrimination`, `verification` — allow detection of whether the same causal pathway operates across the 56 units |

All three are recorded in `results/m1_stage3_v51/preregistration.json` under `preserved_limitations`, and in the final seed manifest.

---

## 4. The authorization boundary as it stands

| | |
|---|---|
| **Authorized and complete** | D1–D3 implementation · G7 implementation · G1–G7 re-execution on calibration data · the consolidated implementation/package review · preparation of the V5.1 frozen package |
| **Not authorized, not done** | freezing V5.1 · creating the V5.1 execution authorization record · accessing experimental seeds · running the 56 experimental units |

**M1 remains unqualified. SiR remains Level 1.**
