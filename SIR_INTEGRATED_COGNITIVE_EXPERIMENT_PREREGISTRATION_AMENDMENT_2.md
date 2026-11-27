# AMENDMENT 2 — Integrated Cognitive Learning Experiment, preregistration

**Amendment ID:** `SIR-ICE-PREREG-AMEND-2`
**Status:** **PROPOSED — awaiting the owner's explicit approval.** Frozen as a **successor** to the
preregistration and to Amendment 1; **neither predecessor is edited in place** and both remain the
frozen authority.

**Predecessors (unchanged, digest-verified at the time of writing):**

| document | sha256 | last commit touching it |
|---|---|---|
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md` | `716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3` | `f733bad` |
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md` | `ad9e14d9e33463e71ac4a0dbe33bafd7a62669aaf973840e9a4be22d710c4fcc` | `fa8df6f` |
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md` | `11da14222af26cbc42827a450bb42a6983ef1e4571b604b1ca63112ab2aacd19` | `705cc5e` |

**Incident history preserved and not amended by this document.** The six real cell-runs executed
outside the authorized scope on 2026-11-27 02:39–03:18 are recorded as **D55** in
`docs/SIR_DECISIONS_REGISTER.md` and in
`authorization/sir_ice_unauthorized_execution_incident_2026-11-27.json`; they are quarantined with
their hashes in `results/sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27/`, excluded from the
evidence and from every denominator. **This amendment neither re-interprets nor re-authorizes them.**

**Revision history of this amendment.** This is the first and only draft. It was produced after the
owner's review of 2026-11-27, which approved the successor scientific direction and directed that the
next milestone be a single successor-amendment and execution-readiness milestone. If a later draft
exists, it must be listed here with its sha256 and commit, and this paragraph must say what it
changes.

---

## 1. What this amendment changes, and what it does not

**It changes four things**, all of them specifications of quantities the existing run already
produces:

| § | change | adds work? |
|---|---|---|
| §2 | the **retrieval criterion's semantics** — from a one-trial threshold to the multi-trial mean | **no** |
| §3 | the **control cue's population** — from 514197 to L_B (GNG491) | **no** |
| §4 | the **channel's role** — what the ALS reads and what carries the discrimination | **no** |
| §5 | the **interaction and the reporting rule** — `I = C3 − C1 − C2 + C0` as the reported quantity | **no** |

**It changes nothing else.** Specifically it does **not** change:

- the four cells (C0–C3), the 2×2 factorial, or H1–H4;
- the four phases (P1–P4), the probe design, the interruption design, or the erasure design;
- the **cue–outcome correspondence**: the rewarded cue is paired with sugar and the control cue with
  bitter, exactly as preregistered;
- the **outcome populations**: the real sugar and bitter GRN populations, driven as preregistered;
- the frozen parameters — 60 sequences per seed, the 24/12/24 split, 15 acquisition episodes, 2 probe
  trials per sequence, 12 seeds, 2 restarts, G = 15 unstimulated trials, the 0.10 minimum effect, the
  ≥ 10/12 requirement, the family of five, α = 0.05;
- the **acquisition and probe regime**: 180 ms and 15 acquisition trials (the preregistered regime);
- the ALS, the Icarus, the frozen SLIC evidence, or any production behaviour;
- the preregistration's endpoints L1–L5, R1–R3, A1–A5, or the analysis of §6.1.

**It adds no arm, no trial, no endpoint, no calibration, and no measurement.** Every quantity it
specifies is computable from what the run already produces, and every claim in it rests on a
measurement already taken and recorded (§8).

---

## 2. The retrieval criterion's semantics

### 2.1 The defect this corrects

The substrate's own retrieval contract computes its flag from a **single trial**:

```
fly/api.py:483    "retrieved": bool(hz >= RETRIEVAL_HZ)     # hz from ONE trial
```

41.5 Hz is the Icarus repository's own frozen `THETA`, applied two different ways **inside that same
repository**: `phase2_wp0_reverify.py` applies it to `np.mean(mn9)` over repeated probes, while
`ica_m1_experiment.py` applies it to a single reading. M1's own frozen evidence
(`results/ica_m1/association.json`) is a single reading — one `readout_hz: 84.0` at `trial_index: 20`.

**Every "retrieved: True" in this programme was therefore a one-trial determination**, and every
earlier reading that the programme acted on — including the intermediate "dose-response" for the
bitter leg (59.0, 64.0, 67.0, 72.0 Hz) and the "65.0 Hz for L_B + sugar" — is a single draw. The
measurements in §8 show those draws came from distributions with means of **39.2 ± 19.0 Hz** and
**10.5 ± 19.1 Hz** respectively. Both were noise, and the programme acted on them.

### 2.2 The criterion, defined precisely

**The retrieval criterion is the mean of the MN9_L readout over the probe trials the run already
produces.**

| parameter | value | justification |
|---|---|---|
| **the statistic** | the arithmetic **mean** of the per-trial MN9_L readout rates (Hz) over the probe trials of that cue in that phase | the simplest unbiased estimator of the cue's readout rate; the mean is the statistic the Icarus repository's own `phase2_wp0_reverify.py` applies the 41.5 Hz threshold to |
| **the population** | **all** probe trials of that cue in that phase, in the **test split** (24 sequences × 2 probe trials = **48 readings per cue per cell-run**) | the run already produces them; no extra trial is needed; the test split is the preregistration's scoring population |
| **the threshold** | **41.5 Hz applied to the mean**, unchanged | the Icarus repository's own frozen `THETA`, unchanged |
| **the decision** | the cue **retrieves** iff the mean ≥ 41.5 Hz | a decision on a distribution, not on one draw |
| **the dispersion** | the **sample standard deviation** (`ddof = 1`) and the **minimum and maximum** of the same 48 readings are recorded alongside the mean | so a mean near the threshold is never reported without its spread |
| **the one-trial flag** | the substrate's own per-trial `retrieved` flag is **recorded unchanged** for every probe trial and **never used as the criterion** | it is the substrate's own observation; it is not the programme's criterion |
| **the per-cue direction** | the criterion is evaluated **separately for each cue** | the two cues' readouts are separate populations with separate means and spreads |

### 2.3 The uncertainty

For a cue's readout in a cell-run, the record carries the mean, the sample sd (`ddof = 1`), the
minimum, the maximum and the number of readings. **No confidence interval is computed on the
within-cell-run readings**, for two reasons that are properties of the design and not preferences:

1. the 48 readings within one cell-run are **not independent** — they come from 24 test sequences
   that share one substrate state, one learned association set and one ALS state, and the
   preregistration's §6.2 treats **independence as a property of the seed-level repetition**, not of
   the within-run trials;
2. the preregistration's inferential machinery (§6.1) operates on the **seed-level** endpoint values.

So the within-cell-run mean is a **descriptive** statistic with its dispersion attached, and the
**inferential** unit is the seed-level value, exactly as the preregistration specifies. The
preregistration's §6.1 analysis — the sign test over 12 seeds, Holm over the family of five, the
≥ 10/12 requirement — is **unchanged** and applies to the seed-level values of the quantities in §5.

**A mean with a large sd is not a result.** A cue whose multi-trial mean is within one standard
deviation of the threshold is reported as **indeterminate**, not as retrieved or as not retrieved.

### 2.4 Why this adds no work

The harness already records the probe's `readout_hz` per probe trial, per cue, per sequence, per
phase, and already scores the probe block against the expected class. The multi-trial mean is an
**aggregation over rows the run already writes**. No calibration run, no training run, no extra
measurement, and no new exposure.

---

## 3. The control cue: L_B (GNG491)

### 3.1 The change

The preregistration requires "a **matched control cue**" in the P2 probe. The control cue's
population changes from **514197 (DNge032)** to **L_B (GNG491)**, the M1 location mapping's own
second location cue.

**Nothing else about the control cue changes**: it is still paired with **bitter**, still probed
cue-only in P2, still subject to the same erasure control, and still the control in every phase.

### 3.2 Why, on the measurement

| cue | baseline | after acquisition with bitter | trials ≥ 41.5 Hz | the A5 erasure control |
|---|---|---|---|---|
| **L_B (GNG491)** | **0.0 ± 0.0 Hz** | **0.0 ± 0.0 Hz** | **0/10** | — (nothing to erase; already zero) |
| 514197 (DNge032) | 35.6 ± 2.5 Hz | 35.1 ± 3.5 Hz | 0/10 | **35.8 → 34.6 Hz: does NOT return to baseline** |

**514197's 34.6 Hz does not return to baseline on erasure** — its baseline *is* 34.6 Hz — so that
signal is **innate activity**, not a learned association, and the A5 erasure control exposes it as
exactly that. It is 86% of the 41.5 Hz threshold, so the cue-B channel is not empty and the ALS's
discrimination could in principle lean on the cue's baseline rather than on the learned state. L_B
is **exactly zero at baseline, exactly zero after acquisition, and exactly zero after erasure**, with
**zero spread on every one of the ten probe trials**.

### 3.3 Why this is a correction rather than an innovation

- **L_B is the substrate's own location cue**, from the M1 location mapping — the same mapping the
  preregistration names in its "anatomical correspondence (cue / sugar / bitter / MN9_L)". The
  substrate has **four** distinct gate-passing location cue populations (GNG521 / GNG491 / GNG557 /
  GNG610).
- **The harness's first implementation used L_B** and changed it to the synthetic body 514197 on the
  strength of a **180 ms-only** sweep — the same single-duration error that produced the withdrawn
  blocker. **Reverting to L_B corrects that error; it does not introduce an invention.**
- **L_B carries no inherited measurement.** It is **not** on the frozen G2/G3 **E3** list of thirteen
  types excluded for having been previously measured (`ANXXX255, ANXXX462a, BM_Taste, GNG029,
  GNG108, GNG197, GNG224, GNG318, GNG380, GNG518, GNG521, GNG557, TPMN2`). It appears instead in
  **E4**, "never previously acquired" (`GNG521, GNG557, GNG611, GNG622, PRW043, GNG491, GNG610`) — the
  frozen split records L_B as a type that had **not** been acquired. It therefore carries no
  inherited measurement, and the E3 rationale ("a reader cannot tell a fresh result from a remembered
  one") does not attach to it. **514197, by contrast, was introduced by this programme's own cue
  screen** and has no such standing.

### 3.4 What the control cue must satisfy — the requirement, stated

The control cue's leg **must not reach MN9_L**, and the mechanism is in §4: MN9_L's presence is the
only cue-specific substrate signal at the cue-only probe, so a control cue that reached it would make
that signal ambiguous and the ALS could not discriminate the two cues.

This is a **requirement on the control cue**, not a rule about which cue to pick, and it is checked by
the measurement in §8 rather than assumed.

---

## 4. The channel's exact role

### 4.1 The channel

The preregistration names it: **`(cue / sugar / bitter / MN9_L)`, the E0-proven channel**. The
harness reads it from the substrate's **own** contract, at the substrate's **own** populations — the
cue population, the real sugar population, the real bitter population, and MN9_L (body 10331) — as
**population mean rates in Hz**. The substrate's learned `ActivityEncoder` is **not** used for this
channel, because its columns are trained and drift, and it does not contain the outcome populations.

### 4.2 What each column does at the probe — measured, not assumed

| arm (1000 ms) | cue | sugar | bitter | MN9_L |
|---|---|---|---|---|
| cue alone | 195.5 | 0.0 | 0.0 | **0.0** |
| cue + **sugar** drive | 196.1 | **196.4** | 0.0 | **82.0** |
| cue + **bitter** drive | 202.2 | 0.0 | **217.1** | **0.0** |
| sugar drive alone | 0.0 | **198.3** | 0.0 | **82.1** |
| bitter drive alone | 0.0 | 0.0 | **216.4** | **0.0** |

Measured at 200, 500 and 1000 ms, with the same result at every duration.

**Two findings, and both are load-bearing.**

1. **MN9_L is a sugar-specific readout on this substrate.** The bitter drive activates the bitter
   population (216–217 Hz) and has **no path to MN9_L**. The sugar drive activates the sugar
   population and drives MN9_L at 82–84 Hz.
2. **At the cue-only probe the outcome columns are structurally dead** — the drive is absent, so the
   sugar and bitter populations are not stimulated and both read 0.0 Hz. The channel is **not
   broken**; it is silent **by construction**. The measurement that proves the columns are live is
   the drive-on arm above, where they read 196–217 Hz.

### 4.3 The consequence, stated precisely

Because the outcome columns are dead at the probe, **the only cue-specific substrate signal at the
cue-only probe is MN9_L's presence or absence.** And because MN9_L is sugar-specific:

> **MN9_L present at the probe ⟺ this cue has a sugar association.**

The discrimination the design rests on is therefore:

- the **rewarded** cue (paired with sugar) retrieves → MN9_L high → the ALS reads "sugar" → correct;
- the **control** cue (paired with bitter) does not reach MN9_L → MN9_L zero → the ALS reads "not
  sugar" → the other class → correct.

**The control cue's leg must not reach MN9_L** (§3.4), because if it did, MN9_L would be high for both
cues and the probe's cue-specific signal would be ambiguous.

### 4.4 The cue identity's ambiguity — a measured confound, and what it changes

The harness writes the cue identity one-hot into the first eight feature columns and the channel into
the reserved columns past them. Its docstring claims the cue identity "is AMBIGUOUS on its own: it
says which stimulus is present, never which stimulus is rewarded".

**Measured on the real task stream, that claim does not hold.** Over the P1 stream the harness
actually builds:

| phase | cue A's labels | cue B's labels | sequences that reverse the mapping |
|---|---|---|---|
| P1 acquisition | 510 × sugar | 390 × bitter | **0 of 60** |
| P4 changed contingency | 360 × bitter | 540 × sugar | **0 of 60** |

The cue symbol **perfectly predicts** the label within a phase. The consequences:

- the preregistration's baseline rule (the majority-class rate of the exact test split, never 0.5)
  gives **0.5**, not 1.0, because the probe set is balanced (24 sugar / 24 bitter over 48 test
  trials) — so **L1 is not unsatisfiable by construction**, and the frozen analysis is unaffected;
- **an ALS could learn the contingency from its own features**, without the substrate. **This is
  precisely the confound the preregistration's §5.2 names** — *"coordinator producing the result
  independently → the ALS-only cell C1; the stateless analogue of the substrate's state (reset before
  the probe); the channel-leverage bound (§5.3)"* — **and precisely what H1's interaction is designed
  to detect.** The design measures this rather than assuming it away, which is the correct structure.

**What this amendment adds is the reporting rule (§5.3), not a new control.**

---

## 5. The interaction and the reporting rule

### 5.1 The reported quantity

**The primary reported quantity is the interaction**

```
I = C3 − C1 − C2 + C0
```

computed from the **seed-level** endpoint values of the four cells, exactly as the preregistration's
H1 and §3.4 specify. Each `C` is the preregistration's own learning endpoint (L1: probe accuracy
after P1 − probe accuracy before P1, on the same probe set) for that cell.

**This is unchanged from the preregistration.** It is restated here because the amendment changes what
a cue's readout means (§2) and adds a control-cue population (§3), and the interaction must be
computed on the amended quantities.

### 5.2 The uncertainty and the inferential criterion

**Unchanged from the preregistration's §6.1**, which is not restated but bound here by digest:

- the **sign test** over the 12 seed-level values of `I` (2 restarts per seed, per the preregistration's
  independence protocol of §6.2);
- **Holm** correction over the **family of five** primary contrasts;
- the **≥ 10 of 12 seeds above baseline** requirement for a capability claim;
- the **0.10 absolute minimum effect** in probe accuracy;
- the **majority-class rate of the exact test split** as the baseline, computed per cell-run and
  never assumed.

**The seed-level `I` value carries the same descriptive statistics as any other seed-level value:
the per-seed mean over the seed's restarts and the dispersion across seeds**, reported alongside the
test result. The **individual cell values** (C0, C1, C2, C3) are reported as **supporting
measurements** — required, but never substitutes for the interaction.

### 5.3 The reporting rule — added by this amendment

> **A C3 probe accuracy is never, on its own, evidence of an integrated effect.**
>
> Every report of this experiment states `I` and its inferential result **first**, and reports the
> four cell values as supporting measurements. A report that states only a C3 probe accuracy, or that
> leads with one, **does not satisfy this amendment**.

This exists because of the measured cue-identity confound (§4.4): the cue predicts the label within a
phase, so C1 can rise with C3 and `I` can collapse toward zero, and the *only* way a reader can tell
an integrated effect from a cue-identity shortcut is by reading the interaction.

**A positive `I` is still not a mechanistic claim.** The preregistration's H2 says so: the
interaction's *mechanism* is tested by the §5.3 alignment probe, and "a positive `I` alone does not
establish it". The amendment does not change that, and **even a positive interaction must be
interpreted within the experiment's measured conditions and limitations** — the 2×2 factorial, the
single substrate, the single task family, and the frozen regime.

---

## 6. A failure condition that can only stop a run

**Added by this amendment, and it can only stop.** It adds no arm, no trial and no endpoint.

> **F1 — the retrieval precondition.** For each cell-run, the preregistration's own controls are
> evaluated at the cue level under the §2 criterion: the rewarded cue's multi-trial mean must be
> ≥ 41.5 Hz, and the control cue's must be < 41.5 Hz. **If either fails, the cell-run is STOPPED and
> reported as STOPPED**, with the per-trial readings attached.
>
> F1 is evaluated on the **preregistration's own control arms**, which the manifest already contains.
> It is not an additional exposure, and it cannot cause a run to proceed that would otherwise be
> refused.

**F1 is a precondition, not an endpoint.** It cannot manufacture a positive result, and a cell-run
that passes it still has to earn its `I` on the merits.

---

## 7. Preserved history

| artefact | status |
|---|---|
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md` | **unchanged**, digest-verified |
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md` | **unchanged**, digest-verified |
| `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md` | **unchanged**, digest-verified |
| the six quarantined cell-runs and their hashes | **preserved and excluded** (D55) |
| `authorization/sir_ice_unauthorized_execution_incident_2026-11-27.json` | **preserved** |
| the frozen SLIC evidence (E0–E3, G2/G3) | **untouched** |
| the ALS and Icarus repositories | **untouched** |
| the frozen `run-007` substrate snapshot | **untouched** |

**This amendment adds no production change and no successor experiment.** It changes a criterion's
semantics, a control cue's population, a specification and a reporting rule — nothing else.

---

## 8. The measurements this amendment rests on

All on the real `run-007` substrate, at the preregistered duration unless stated, with the
multi-trial protocol of §2 and the A5 erasure control **asserted** (the association id must be
present and the erasure must be applied; a no-op erasure is a failure, not a result).

| measurement | result | evidence |
|---|---|---|
| the channel's four columns, 200 / 500 / 1000 ms | the table in §4.2 | `results/sir_ice_drive_readout_mechanism.jsonl` |
| the mechanism, independently reproduced by a fresh run | every number reproduced exactly | `results/sir_ice_drive_readout_mechanism.jsonl` (the verified run) |
| L_B as the control cue, 1000 ms / 60 trials, with a working erasure | cue A 92.0 → **0.0 Hz**; cue B **0.0 → 0.0 Hz** | `results/sir_ice_channel_control_L_B.jsonl` |
| 514197 as the control cue, same protocol | cue A 92.0 → **0.0 Hz**; cue B **35.8 → 34.6 Hz** (does not return to baseline) | `results/sir_ice_channel_control_514197.jsonl` |
| **the frozen regime**, 180 ms / 15 acquisition trials | cue A **66.1 → 0.0 Hz** on erasure (`f_meas` 1.0); cue B 0.0 throughout | `results/sir_ice_channel_frozen_180ms.jsonl` |
| the cue-identity ambiguity | 510/510 and 390/390, **0 of 60** reversals; the baseline 0.5 | `results/sir_ice_cue_identity_ambiguity.jsonl` |
| the TPMN2 measurement set, M1–M7 | M5 co-held cue B 55.6 Hz; M6 erasure causal; M7 cue-specific | `results/sir_ice_tpmn2_decision.jsonl` |
| the preregistered and swapped pairings, multi-trial | L_A + sugar 91.3 ± 1.1 Hz; L_A + bitter 39.2 ± 19.0; L_B + sugar 10.5 ± 19.1 | `results/sir_ice_successor_preregistered.jsonl`, `results/sir_ice_successor_swapped.jsonl` |

**Files that are NOT evidence, and are retained only as the record of their own defects:**

| file | defect |
|---|---|
| `results/sir_ice_channel_control_L_B_SUPERSEDED_no_op_erasure.jsonl` | the A5 erasure control was a **no-op** (the association id was read under the wrong key, so the id list was empty and the "after" rows were a copy of the "before" rows) |
| `results/sir_ice_channel_control_514197_SUPERSEDED_no_op_erasure.jsonl` | the same defect |
| `results/sir_ice_drive_readout_mechanism_CONTAMINATED_pre_fix.jsonl` | a pre-fix run's record, whose `drive_alone_sugar` arm reported the **bitter** population because a loop variable had leaked |

Each carries a provenance note in its records stating the defect and that it is not evidence. The
measurement scripts now **refuse to append to an existing file** and **stamp every record with the
hash of the script that produced it**, so a measurement file holds exactly one run from exactly one
version of the script that produced it.

---

## 9. The rejected alternatives, and why

| alternative | why not |
|---|---|
| **adopt TPMN2 as the second outcome population** | **mechanistically disqualifying.** Its association **drives MN9_L** (44.4 Hz on cue B, 55.6 Hz co-held), and MN9_L is the only cue-specific substrate signal at the cue-only probe (§4.3) — so a control cue that reaches it makes the probe's signal ambiguous between the two cues. Its measured properties agree: 0.0 Hz for L_A, 0.0 Hz for L_B, 27.8–44.4 Hz for 514197 in isolation, and a sugar-gated pilot profile (`cue_cosugar` 85–92 Hz, `cue_alone` ≈ 2.5 Hz over ten frozen seeds). Its two favourable findings — M6, the erasure control, and M7, the cue-specificity control — are recorded and credited in `docs/SIR_ICE_SUCCESSOR_DESIGN_DECISION.md` §1.3b. |
| **request an Icarus-owner substrate assessment of another bitter-reachable readout site** | **legitimate, and it remains the right request if the amended experiment still fails.** But on the evidence it is no longer the first move: the design does not need bitter to reach the readout, so the assessment would answer a question the design does not ask. If it is still wanted, the bounded request is: *does the connectome support a second outcome population with a robust, non-sugar-gated route to MN9_L, and which readout sites satisfy the multi-trial criterion?* — a specific question with a defined yes, not an open-ended search. |
| **swap the cue→outcome pairing** (A→bitter, B→sugar) | **measured and rejected.** L_A + bitter is 39.2 ± 19.0 Hz (5/10, not retrieved) and L_B + sugar is 10.5 ± 19.1 Hz (1/10, not retrieved): neither leg retrieves, so the swap has no discriminating channel at all. The earlier "67.0 Hz" and "65.0 Hz" for this pairing were one-trial readings. |
| **adopt the 60-trial / 1000 ms acquisition regime** | **measured to work, and not adopted.** The discrimination holds in the design's **frozen** regime at 180 ms with 15 acquisition trials (§8), and the frozen regime is also the affordable one (the readiness report's cost envelope). 1000 ms / 60 trials is a **measurement** regime, not a **design** regime. |
| **keep 514197 as the control cue** | its 34.6 Hz is **innate** activity — it does not return to baseline on erasure (§3.2) — and it is 86% of the threshold. |

---

## 10. Approval

**This amendment is PROPOSED. It is not approved, and it authorizes nothing.**

The owner's review of 2026-11-27 approved the **scientific direction** and directed that the next
milestone be a single successor-amendment and execution-readiness milestone. The scientific direction
is settled; **the amendment's formal text and the frozen execution package are what the owner is
asked to approve**, against exact digests.

**Nothing in this amendment authorizes a cell-run.** The execution sequence remains:

1. resolve the scientific decision — **the direction is settled**; this amendment is its formalization;
2. freeze the successor scientific design — **this document**, once approved;
3. complete the execution-control corrections — the gate is enforced at the worker boundary, the
   three authorization flags are checked separately, and the grant's 240-run scope is enforced at N;
4. freeze the complete execution package — all manifests, digests, authorization records and the
   working-tree state reconciled;
5. conduct one consolidated readiness review;
6. **issue a fresh explicit owner grant against the exact frozen package.**

**No cell-run may occur before step 6.** The six quarantined runs remain excluded and are not
reinterpreted.
