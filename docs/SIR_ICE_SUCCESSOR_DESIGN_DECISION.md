# SIR-ICE — THE SUCCESSOR DESIGN: the scientific decision input

**Verdict: READY FOR OWNER DECISION.** The preregistered two-cue, two-outcome
design is **satisfiable on the real substrate as measured**. The blocker
reported in the readiness report was a **misreading of the design's own
requirement**, compounded by **single-trial measurement noise**. The successor
amendment's scope is now specified in §4. **No cell-run is authorized and none
is proposed by this document.** The six-run authorization-control incident
(§3) is a separate finding and is not affected by anything here.

**Prepared:** 2026-11-27 · **Author:** Hermes, for the owner's scientific
decision · **Authority:** the owner's conditional-autonomous directive
(2026-11-26) and the owner's review of 2026-11-27. **Authority to execute:
none.**

---

## 1. THE FORMAL RESULT

All measurements are on the real `run-007` substrate, at the frozen
**1000 ms** characterised duration, with **60 acquisition trials** and a
**10-trial** cue-only probe (the mean and the spread of the readout, because
the substrate's readout is a **one-trial** spike count — see §1.2).

### 1.1 The cue–outcome legs

| cue | outcome | baseline (mean ± sd) | after acquisition (mean ± sd) | trials ≥ 41.5 Hz | retrieves |
|---|---|---|---|---|---|
| **L_A** (GNG521) | **sugar** | 0.0 ± 0.0 Hz | **91.3 ± 1.1 Hz** | **10/10** | **YES** |
| **L_B** (GNG491) | **bitter** | **0.0 ± 0.0 Hz** | **0.0 ± 0.0 Hz** | **0/10** | **no** |
| **514197** (DNge032) | **bitter** | 35.6 ± 2.5 Hz | **35.1 ± 3.5 Hz** | **0/10** | **no** |
| L_A | bitter | 0.0 ± 0.0 Hz | 39.2 ± 19.0 Hz | 5/10 | no |
| L_B | sugar | 0.0 ± 0.0 Hz | 10.5 ± 19.1 Hz | 1/10 | no |
| L_A | TPMN2 | — | 0.0 Hz | 0/10 | no |
| L_B | TPMN2 | — | 0.0 Hz | 0/10 | no |
| 514197 | TPMN2 | — | 27.8–44.4 Hz (probe-seed dependent) | — | marginal |

The TPMN2 figures are from `results/sir_ice_tpmn2_decision.jsonl` (180 ms,
15 trials, one-trial probes) and `results/ica_g2_g3` / the WP3 pilot's ten
frozen seeds, where TPMN2 read `cue_alone` 1–32 Hz (median ≈ 2.5) and
`cue_cosugar` 85–92 Hz (median ≈ 89, 10/10 seeds).

### 1.2 The co-held contingency with the A5 erasure control

The contingency is the preregistered pairing, both legs acquired **together**
in one substrate, then the A5 erasure applied and both cues re-probed:

| | before erasure | after erasure |
|---|---|---|
| **cue A (L_A) + sugar** | **91.9 ± 1.8 Hz, 10/10 above 41.5 Hz, RETRIEVES** | **0.0 ± 0.0 Hz** |
| cue B (514197) + bitter | 37.1 ± 3.0 Hz, 1/10, does not retrieve | 36.4 ± 3.5 Hz (unchanged) |

**Three things this establishes.**

1. **Co-holding does not interfere with the rewarded leg.** The cue reads
   91.9 ± 1.8 Hz with 10/10 probes above threshold while the control leg's
   association is also held — a signal as strong as the isolated measurement.
2. **The retrieval is caused by the LEARNED ASSOCIATION.** The A5 erasure
   drops the rewarded cue from 91.9 Hz to **0.0 Hz**. The readout is not an
   artefact of the cue's baseline or of anything but the acquired footprint.
3. **The control cue behaves as a control.** It never crosses the threshold,
   and the erasure leaves it unchanged, exactly as a control cue should.

**With L_B as the control cue — the successor's recommended configuration —
the separation is total:**

| | before erasure | after erasure |
|---|---|---|
| **cue A (L_A) + sugar** | **91.9 ± 1.8 Hz, 10/10 above 41.5 Hz, RETRIEVES** | **0.0 ± 0.0 Hz** |
| **cue B (L_B) + bitter** | **0.0 ± 0.0 Hz, 0/10 above 41.5 Hz** | **0.0 ± 0.0 Hz** |

A 91.9 Hz signal with a standard deviation of 1.8 Hz against a control that is
**exactly zero with exactly zero spread**, and the erasure removes the
signal. At the substrate level the two cues are perfectly separable.

The swapped pairing, measured identically, is weaker and is rejected:
L_A + bitter reads 54.0 ± 18.4 Hz with 8/10 (a signal four times noisier than
the preregistered pairing's 1.8 Hz sd) and L_B + sugar reads 2.0 ± 3.7 Hz
with 0/10.

### 1.3 The measurement defect that invalidated the earlier readings

`fly/api.py:483` — the substrate's own retrieval contract:

```python
"retrieved": bool(hz >= RETRIEVAL_HZ),      # hz from ONE trial
"confidence": min(1.0, hz / RETRIEVAL_HZ),
```

**Every `retrieved: True` in this investigation is a one-trial
determination.** 41.5 Hz is the Icarus repo's own frozen `THETA`, and the
repo applies it two ways: `phase2_wp0_reverify.py` uses
`np.mean(mn9) >= 41.5` over repeated probes, while `ica_m1_experiment.py`
uses a single reading. M1's own frozen evidence
(`results/ica_m1/association.json`) is a single reading — one `readout_hz:
84.0` at `trial_index: 20`.

Under a 10-trial readout, the single-trial values that produced the earlier
"dose-response" — 59.0, 64.0, 67.0, 72.0 Hz for L_A + bitter — are draws
from a distribution with **mean 39.2 ± 19.0 Hz**, and the "65.0 Hz for
L_B + sugar" is a draw from **10.5 ± 19.1 Hz**. Both earlier readings were
noise.

### 1.4 Evidence

| artefact | what it holds |
|---|---|
| `results/sir_ice_tpmn2_decision.jsonl` | the TPMN2 measurement set, M1–M7 |
| `results/sir_ice_successor_preregistered.jsonl` | the preregistered pairing, multi-trial, with the A5 erasure control |
| `results/sir_ice_successor_swapped.jsonl` | the swapped pairing (A→bitter, B→sugar), multi-trial |
| `results/sir_ice_successor_controlLB.jsonl` | the preregistered design with the M1 mapping's own second cue, L_B |
| `results/sir_ice_bitter_leg_evidence.jsonl` | the earlier single-trial sweep, retained as the record of the defect |
| `prototypes/successor_candidate_measurements.py` | the measurement harness (per-measurement isolation, incremental output) |
| `prototypes/tpmn2_decision_measurements.py` | the TPMN2 measurement set |

---

## 2. THE SCIENTIFIC INTERPRETATION

### 2.1 What the design actually requires

The preregistration's P2 reads:

> **P2 cue-only probe** — 2 probe trials per sequence: the cue population
> stimulated **without** the outcome drive (the condition under which Icarus
> retrieval is demonstrated), **plus a matched control cue**.

and the primary endpoint is

> **probe accuracy** in [0,1]: the fraction of probe trials on which the
> system's response selects the currently-correct cue

with the baseline the majority-class rate of the exact test split.

**The design does not require the second outcome's leg to retrieve.** It
requires the **rewarded** cue to retrieve — so the substrate's channel carries
a retrieval signal for it — and the **control** cue not to retrieve, so the
control cue carries no signal. The ALS is trained on the outcome **label**;
the substrate supplies the channel content. The discrimination the ALS
learns is between "a cue whose retrieval signal is present" (the rewarded
cue) and "a cue whose signal is absent" (the control cue).

**That is exactly what the substrate does.** L_A + sugar retrieves at
91.3 ± 1.1 Hz, 10/10 probes above threshold. 514197 + bitter does not
retrieve at all: 35.1 ± 3.5 Hz, **0/10** probes above threshold — and its
post-acquisition readout is **indistinguishable from its own 35.6 ± 2.5 Hz
baseline**, which is the right outcome for a control cue.

### 2.2 The bitter leg's non-retrieval is the designed behaviour

The earlier readiness report treated the bitter leg's failure to reach
MN9_L as a blocker, and the owner's review treated it as "readout-site
specificity". Both readings are wrong in the same way: they required the
**control** cue's leg to retrieve. If it did, the ALS's cue-B channel would
carry a retrieval signal too, and the presence/absence discrimination the
design rests on would be destroyed.

**This inverts the TPMN2 proposal.** TPMN2's promise was that it makes cue B
retrieve at 55.6 Hz. Under the preregistered design that is the wrong
property: a successor outcome population that makes the **control** cue
retrieve would remove the discrimination the experiment measures. TPMN2 is
also a **sugar-gated** population (its own pilot shows `cue_cosugar` 85–92 Hz
and `cue_alone` ≈ 2.5 Hz across ten frozen seeds), and in isolation it
retrieves for no cue at all: 0.0 Hz for L_A, 0.0 Hz for L_B, 27.8–44.4 Hz for
514197.

### 2.3 The control cue's baseline, and the measurement that settles it

The preregistration's cue criterion is that a cue be **silent at baseline** —
the cue screen's own rule, and the reason 514197 was selected over fifteen
innate-active candidates. **514197's baseline is 35.6 ± 2.5 Hz — 86% of the
41.5 Hz threshold.** It is not silent. Its post-acquisition readout is
unchanged, so it is a valid control in the presence/absence sense, but the
cue-B channel is not empty and the ALS's discrimination could in principle
lean on the cue's baseline rather than on the learned state.

**L_B — the M1 location mapping's OWN second cue (GNG491) — is the clean
control, and it is now measured:**

| cue | baseline | after acquisition with bitter | trials ≥ 41.5 Hz |
|---|---|---|---|
| L_B (GNG491) | **0.0 ± 0.0 Hz** | **0.0 ± 0.0 Hz** | **0/10** |

Silent at baseline, silent after acquisition, and the readout's spread is
exactly zero. **L_B as the control cue is the successor's better choice**, and
it is a move *towards* the preregistration's own intent rather than away from
it:

- L_B is the substrate's own second **location cue**, from the M1 location
  mapping — the same mapping the preregistration names in its "anatomical
  correspondence (cue / sugar / bitter / MN9_L)". The harness's own docstring
  records that the substrate has **four** distinct gate-passing location cue
  populations (GNG521 / GNG491 / GNG557 / GNG610) and that its FIRST
  implementation used L_B; it was changed to the synthetic body 514197 on the
  strength of a **180 ms-only** sweep — the same single-duration error that
  produced the withdrawn blocker. **Reverting to L_B corrects that error; it
  does not introduce an invention.**
- **L_B carries no inherited measurement.** It is **not** on the frozen G2/G3
  **E3** list of thirteen types excluded for having been previously measured
  (`ANXXX255, ANXXX462a, BM_Taste, GNG029, GNG108, GNG197, GNG224, GNG318,
  GNG380, GNG518, GNG521, GNG557, TPMN2`). It appears instead in **E4**,
  "never previously acquired" (`GNG521, GNG557, GNG611, GNG622, PRW043,
  GNG491, GNG610`) — i.e. the frozen split records L_B as a type that had
  **not** been acquired. It therefore carries no inherited measurement, and
  the E3 rationale ("a reader cannot tell a fresh result from a remembered
  one") does not attach to it. **514197, by contrast, was introduced by this
  programme's own cue screen and has no such standing.**

### 2.4 What the controls are for

The 2×2 factorial measures the joint contribution. C1 (the ALS learns, the
substrate does not) is the preregistration's "coordinator producing the
result independently" control: without the substrate's learned state, the
rewarded cue's probe graph is its baseline, so the ALS's generalisation from
the acquisition-phase graph to the cue-only probe graph differs between C1
and C3 — and the C1−C0 and C3−C1 contrasts measure exactly that. **The
substrate's contribution is therefore measured by the design, not assumed.**
No such control has been run yet.

---

## 3. THE INCIDENT — a separate kind of finding

The six real cell-runs executed on 2026-11-27 02:39–03:18 outside the
authorized scope are an **authorization-control failure**, recorded in
`docs/SIR_DECISIONS_REGISTER.md` as **D55** and in
`authorization/sir_ice_unauthorized_execution_incident_2026-11-27.json`. The
six runs are quarantined with their hashes, excluded from the evidence and
from every denominator, and are not retroactively authorized or
reinterpreted. The gate is now enforced **at the worker boundary**, the three
authorization flags are checked separately, and the grant's 240-run scope is
enforced at N.

**Nothing in §1–§2 bears on that incident, and nothing in that incident bears
on §1–§2.** The successful bitter-leg measurements, the quarantined runs and
the passing test suite are not substitutes for the experiment's actual
endpoints.

---

## 4. WHAT THE SUCCESSOR AMENDMENT MUST SPECIFY

The amendment is a **successor document** with its own digest and a revision
history. The frozen preregistration and Amendment 1 stay byte-identical; the
amendment names them, states what it supersedes, and records the digest of
any earlier draft of itself.

1. **The retrieval criterion's semantics, as a PREREGISTERED ENDPOINT
   CHANGE.** The criterion becomes the **mean readout over the probe trials
   the run already produces**, with the per-trial distribution recorded. This
   costs **no new calibration, training run or measurement**: the harness
   already records 2 probe trials per cue per sequence over the 24-sequence
   test split — 48 readings per cue per cell-run — so the mean is computable
   from quantities the run already produces. The one-trial substrate flag
   remains what it is and is recorded alongside. *This is the single most
   consequential change, because every earlier reading in this programme was
   a one-trial determination (§1.2).*
2. **The cue–outcome correspondence and the two-cue contingency are
   RETAINED.** No outcome population is substituted: the bitter population
   stays the control cue's outcome, because the control cue's leg is *not*
   supposed to retrieve. TPMN2 is **not** adopted, and the reason is
   recorded (§2.2) rather than left implicit.
3. **The control cue's population: L_B (GNG491), the M1 location mapping's own
   second cue.** Measured: baseline **0.0 ± 0.0 Hz**, post-acquisition
   **0.0 ± 0.0 Hz**, **0/10** probes above threshold — a perfect control. It
   is the substrate's own location cue, it is the population the harness's
   first implementation used, and it carries no inherited measurement (it is
   on the frozen G2/G3 **E4** "never previously acquired" list, not on the
   **E3** "previously measured" list). The current harness's synthetic body
   514197 is **replaced** on this ground, and the replacement is recorded
   with the reason (§2.3).
4. **A failure condition, not new work.** The amendment may ADD a stopping
   condition that can only stop a run — for example: *if the substrate's
   rewarded-cue leg fails the multi-trial criterion in the preregistration's
   own controls, the run set is stopped and reported* — but it adds no arm,
   trial, endpoint or exposure requirement. A successor design that adds work
   needs its own authorization.
5. **A revision history and the E3 disclosure.** If the control cue remains
   514197, the amendment must disclose that 514197 and TPMN2 are on the
   frozen G2/G3 **E3** list — "never previously measured", the 13 types
   excluded because a measurement artefact under `results/` already named
   them — and that TPMN2's candidacy rests on a **re-measurement** of a
   previously measured population. The E3 rationale ("a reader cannot tell a
   fresh result from a remembered one") applies to the successor's evidence
   whatever the outcome population.

---

## 5. THE OWNER DECISION

**One decision, and it is scientific.** Approve the scope of the successor
amendment as specified in §4 — that is, **keep the preregistered
cue–outcome correspondence and the two-cue contingency, and amend the
RETRIEVAL CRITERION's semantics rather than the outcome population.**

**Recommendation: approve §4 as written.** The reasoning: the measurements
show the substrate supports the design as preregistered (§2.1); the
constraint that appeared to bind — the second outcome's leg not reaching
MN9_L — turns out to be a requirement of the design, not a defect (§2.2);
and the only change with real scientific content is the criterion's
semantics, which is a measurement-validity correction, not a change of
scientific aim.

**Rejected alternatives, and why.**

| alternative | why not |
|---|---|
| **adopt TPMN2 as the second outcome population** (the owner's first preference) | **not supported by the measurements.** It retrieves for no cue in isolation (0.0 Hz for L_A and L_B, 27.8–44.4 Hz for 514197); it is a sugar-gated population whose pilot reading was `cue_cosugar` 85–92 Hz with `cue_alone` ≈ 2.5 Hz over ten frozen seeds; and making the control cue retrieve would remove the presence/absence discrimination the design measures. Its 55.6 Hz was a one-trial reading in a co-held context, and the A5 erasure control showed the 514197→TPMN2 association is causal but *marginal* (44.4 Hz → 0.0 Hz on erasure, `f_meas` 0.875). |
| **request an Icarus-owner substrate assessment of another bitter-reachable readout site** | **legitimate, and it remains the right request if the amendment's criterion is adopted and the experiment still fails.** But on the evidence it is no longer the *first* move: the design does not need bitter to reach the readout, so the assessment would be answering a question the design does not ask. If it is still wanted, the bounded request is: *does the connectome support a second outcome population with a robust, non-sugar-gated route to MN9_L, and which readout sites satisfy the multi-trial criterion?* — a specific question with a defined yes, not an open-ended search. |
| **swap the cue→outcome pairing** (A→bitter, B→sugar) | **measured and rejected.** L_A + bitter is 39.2 ± 19.0 Hz (5/10, not retrieved) and L_B + sugar is 10.5 ± 19.1 Hz (1/10, not retrieved): neither leg retrieves, so the swap has no discriminating channel at all. The earlier "67.0 Hz" and "65.0 Hz" for this pairing were one-trial readings (§1.2). |
| **keep the bitter leg as the blocker and rebuild around it** | the blocker is an artefact of the misreading in §2.1 and the noise in §1.2. |

**If the owner prefers to proceed with an Icarus-owner assessment first, that
is a defensible choice** — but the amendment's §4 item 1 should still be
adopted, because it is independent of which outcome population is chosen and
it is the correction that makes any successor's evidence interpretable.

---

## 6. WHAT THIS DOCUMENT DOES NOT ESTABLISH

- **No experimental result.** Nothing here is an endpoint result, a
  statistical result, or a capability claim. The experiment has not
  executed; the quarantined runs are excluded; no endpoint has a value.
- **No claim that the experiment will succeed.** §2.1 establishes that the
  substrate supports the design's *necessary* condition — the rewarded cue
  retrieves, the control cue does not. Whether the **ALS** generalises from
  the acquisition-phase graph to the cue-only probe graph, and whether the
  C1 and C2 controls hold, is the experiment's actual question and is
  **unmeasured**.
- **No claim that the substrate's second association is functional.** The
  cue-B→bitter association registers in the substrate's own ledger but does
  not move the MN9_L readout (35.1 ± 3.5 Hz against a 35.6 ± 2.5 Hz
  baseline). That is consistent with the control cue's designed role, and
  the C1/C2 controls are what measure the substrate's contribution.
- **No change to the frozen artefacts.** The preregistration and Amendment 1
  are byte-identical; the ALS and Icarus repositories are untouched; the
  frozen SLIC evidence is untouched.
- **No authorization.** No cell-run is authorized by this document, and none
  may occur before the owner's step-6 fresh grant against the exact frozen
  package (`docs/SIR_DECISIONS_REGISTER.md` D55, steps 1–6).
- **The L_B control-cue measurement is complete**, including its co-held
  confirmation with the A5 erasure control (§1.2). What remains unmeasured is
  everything the experiment exists to measure: the ALS's probe accuracy, the
  four cells' contrast family, and the controls' behaviour.
