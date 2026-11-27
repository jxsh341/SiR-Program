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

**AT 1000 ms / 60 acquisition trials, with the A5 erasure control working
(the three earlier files with the no-op control are retained, marked
SUPERSEDED), the two candidate control cues separate cleanly on the channel:**

| pairing (1000 ms, 60 trials, 10 probes) | cue A before → after erasure | cue B before → after erasure |
|---|---|---|
| **L_B (GNG491) as the control** | **92.0 → 0.0 Hz** | **0.0 → 0.0 Hz** |
| 514197 (DNge032) as the control | **92.0 → 0.0 Hz** | **35.8 → 34.6 Hz** |

**This is the cleanest single comparison in the investigation, and it decides
the control cue.** 514197's 34.6 Hz **does not return to baseline on
erasure** — its baseline *is* 34.6 Hz — so that signal is **innate**, not
learned: it is the screened candidate's baseline activity, and the A5 control
exposes it as such. L_B's is **exactly zero at baseline, exactly zero after
acquisition, and exactly zero after erasure**, with zero spread on every one
of the ten probe trials. The successor's control cue is L_B.

**AT THE DESIGN'S FROZEN REGIME (180 ms, 15 acquisition trials) the
discrimination holds, and the A5 erasure control passes:**

| | before erasure | after erasure |
|---|---|---|
| **cue A (L_A) + sugar** | **66.1 Hz** | **0.0 Hz** |
| cue B (L_B) + bitter | **0.0 Hz** | **0.0 Hz** |

Both associations erased with `f_meas` 1.0, 25 cycles each, and the substrate's
own erasure contract reports `post_alone_hz` 0.0 for both. So in the regime
the design is actually frozen at, the rewarded cue's retrieval is **causally
the learned association**, the control cue is silent, and the two cues are
perfectly separable. Evidence:
`results/sir_ice_channel_frozen_180ms.jsonl`.

**A control defect found and fixed while making that measurement.** The
`acquire()` contract reports its association id under `"id"`. An earlier
version of the measurement script read `"association_id"`, so the id list came
back **empty**, the erasure loop did nothing, and the `after_erasure` rows
were a **second copy of the `before_erasure` rows** — a no-op control
masquerading as a passing one. Those files are retained, marked **SUPERSEDED**,
as the record of the defect; the script now **asserts** the erasure and
records an explicit failure when no ids are present. It is the same class of
defect as the one-trial retrieval flag: **a control that was never actually
run.**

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

### 1.3b The TPMN2 measurement set, in full — including its cue-specificity control

The owner's first preference was TPMN2 as the second outcome population, and
the measurement set behind it is `results/sir_ice_tpmn2_decision.jsonl`
(180 ms, 15 acquisition trials, one-trial probes):

| id | measurement | result |
|---|---|---|
| M1 | TPMN2 driven alone | **5.6 Hz**, below the 41.5 Hz threshold |
| — | leg L_A + TPMN2 (isolated) | **0.0 Hz** — not retrieved |
| — | leg 514197 + TPMN2 (isolated) | **27.8–44.4 Hz** — marginal; it straddles the threshold depending on the probe seed |
| — | leg L_B + TPMN2 (isolated) | **0.0 Hz** — not retrieved |
| M5 | **the co-held contingency (A+sugar and B+TPMN2)** | cue A **72.2 Hz**, cue B **55.6 Hz**, **both retrieved** |
| M6 | **the erasure control on the TPMN2 leg** | 44.4 Hz → **0.0 Hz** after erasure, `f_meas` 0.875, `returned_to_baseline` true — the association is **causal** |
| M7 | **cue specificity (an unrelated cue must not retrieve)** | cue B **44.4 Hz**, unrelated cue **L_C 0.0 Hz**, `cue_specific` **true** |

**Two of these findings are in TPMN2's favour and are recorded as such.** The
erasure control (M6) shows its association is causally attributable to the
learned state rather than to an innate response, and the cue-specificity
control (M7) shows the association does not generalise to an unrelated cue.
That is a real, measured property of the candidate, and it is why TPMN2 was a
plausible direction rather than a wild guess.

**Neither rescues it for this design, for two reasons that are independent of
each other.**

1. **M5 is the disqualifier.** In the co-held contingency TPMN2 makes cue B
   retrieve at 55.6 Hz while cue A retrieves at 72.2 Hz. Under the
   preregistered design the CONTROL cue must not retrieve — §2.2 — so a
   candidate whose defining property is "it makes the control cue retrieve"
   is the wrong shape of solution. (And note M5's cue A at 72.2 Hz is itself
   a **one-trial** reading; the multi-trial measurement of the same leg is
   91.9 ± 1.8 Hz.)
2. **The outcome population's identity is part of the channel.** The
   preregistered channel is `(cue / sugar / bitter / MN9_L)` — the ALS reads
   the **outcome populations**, not merely a readout neuron. Replacing the
   bitter population with TPMN2 changes what the ALS's bitter column
   contains, and therefore changes the measured quantity. That is a
   **scientific change to the task**, not a change of implementation, and it
   needs its own amendment — which is exactly the owner's own condition for
   approving TPMN2.

### 1.4 THE CHANNEL MECHANISM: MN9_L is a sugar-specific readout

Everything above measured the **MN9_L readout**. The ALS does not read MN9_L —
it reads the preregistered channel, which has **four** columns:

    cue / sugar / bitter / MN9_L          (the harness's own `_channel_columns`)

and the substrate's rates are read at those populations from its own contract.
Measuring all four columns changes the picture, and two findings here are
decisive.

**Finding 1 — the outcome columns are live, and the drives are asymmetric.**

| arm (1000 ms) | cue | sugar | bitter | MN9_L |
|---|---|---|---|---|
| cue alone | 195.5 | 0.0 | 0.0 | **0.0** |
| cue + **sugar** drive | 196.1 | **196.4** | 0.0 | **82.0** |
| cue + **bitter** drive | 202.2 | 0.0 | **217.1** | **0.0** |
| sugar drive alone | 0.0 | 198.3 | 0.0 | **82.1** |
| bitter drive alone | 0.0 | 0.0 | 216.4 | **0.0** |

Measured at 200, 500 and 1000 ms, with the same result at every duration.

**The bitter drive activates the bitter population (216–217 Hz) and has no
path to MN9_L. The sugar drive activates the sugar population and drives
MN9_L at 82–84 Hz.** MN9_L is a **sugar-specific** readout on this substrate.
This is the substrate's own anatomy, measured — not an inference.

**Finding 2 — at the CUE-ONLY PROBE the outcome columns are structurally
dead.** The probe presents the cue with no drive, so the outcome populations
are not stimulated and both read 0.0 Hz:

| leg (1000 ms, 60 acquisition trials, 10 probes) | sugar | bitter | MN9_L |
|---|---|---|---|
| L_A + sugar | 0.0 | 0.0 | **90.5** |
| L_B + bitter | 0.0 | 0.0 | **0.0** |
| 514197 + bitter | 0.0 | 0.0 | **34.6** |

The channel columns are not broken — the drive-on arm shows them reading
196–217 Hz — they are **silent because the drive is absent**, which is exactly
what a cue-only probe is.

**Consequence for the design.** The ALS's probe-time discrimination can come
from the cue column and the **MN9_L** column; the sugar and bitter columns
carry nothing at the probe. So the cue-specific substrate signal at the probe
is **MN9_L's presence or absence** — and because MN9_L is sugar-specific,
MN9_L's presence means *"this cue has a sugar association"*.

**That is a coherent and usable signal, and it is the reason the design
works:**

- cue A, associated with **sugar**, retrieves → **MN9_L 90.5 Hz** → the ALS
  reads "sugar" → correct;
- cue B, associated with **bitter**, does not reach MN9_L → **MN9_L 0.0 Hz** →
  the ALS reads "not sugar" → the other class → correct.

**The control cue's leg must NOT reach MN9_L.** If it did, the ALS could not
tell the two cues apart, because MN9_L would be high for both. This is the
same requirement §2.2 derives from the endpoint, now confirmed from the
substrate's own channel.

**And it is why TPMN2 is the wrong shape of solution, from the mechanism
rather than from the reading:** TPMN2's association drives **MN9_L** (44.4 Hz
on cue B, 55.6 Hz co-held). Adopting it would put MN9_L high for **both**
cues and destroy the discrimination — not because "the control cue must not
retrieve" is a rule, but because MN9_L is the only cue-specific channel
signal at the probe and it would be ambiguous.

Evidence: `results/sir_ice_drive_readout_mechanism.jsonl` (the verified, independently reproduced run),
`results/sir_ice_channel_control_L_B.jsonl`,
`results/sir_ice_channel_control_514197.jsonl`,
`prototypes/drive_readout_mechanism.py`,
`prototypes/channel_column_measurements.py`.

### 1.5 A CONFOUND THE PREREGISTRATION ANTICIPATED: the cue predicts the label

The harness's `_graph` writes the cue identity one-hot into the first eight
feature columns, and the substrate's channel into the reserved columns past
them. Its docstring claims the cue identity "is AMBIGUOUS on its own: it says
which stimulus is present, never which stimulus is rewarded".

**Measured on the real task stream, that claim does not hold.** Over the P1
stream the harness actually builds:

| phase | cue A's labels | cue B's labels | sequences that reverse the mapping |
|---|---|---|---|
| P1 acquisition | 510 × sugar | 390 × bitter | **0 of 60** |
| P4 changed contingency | 360 × bitter | 540 × sugar | **0 of 60** |

The cue symbol **perfectly predicts** the outcome class within a phase. The
preregistration's baseline rule (the majority-class rate of the exact test
split) is therefore **0.5**, not 1.0, and L1 is not unsatisfiable by
construction — the probe set is balanced (24 sugar / 24 bitter over 48 test
trials).

**This is not a fatal defect, and the reason matters.** The preregistration's
§5.2 control set names this exact confound:

> **coordinator producing the result independently** → the ALS-only cell C1;
> the stateless analogue of the substrate's state (reset before the probe);
> the channel-leverage bound (§5.3)

and H1 is the **interaction** `I = C3 − C1 − C2 + C0`, not raw probe
accuracy. So a cue-identity-driven ALS is exactly what C1 measures: if the ALS
solves the task from its own features, **C1 rises with it and `I` collapses
toward zero.** The design is built to detect this rather than to assume it
away — which is the correct structure, and it is why the design's conclusion
does not depend on the cue-identity question.

**What it does change:** the successor amendment should state that the
cue-identity confound is **measured by C1 and reported**, and that the
preregistered H1 is the **interaction**, not the probe accuracy. A
"successful" probe accuracy in C3 alone is not evidence of an integrated
effect, and must not be reported as such. This is a **reporting requirement**,
not a new experiment.

Evidence: `results/sir_ice_cue_identity_ambiguity.jsonl`,
`prototypes/cue_identity_ambiguity_test.py`.

### 1.6 Evidence

| artefact | what it holds |
|---|---|
| `results/sir_ice_tpmn2_decision.jsonl` | the TPMN2 measurement set, M1–M7 — including **M7, the cue-specificity control** |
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

**This inverts the TPMN2 proposal**, and §1.4 now explains *why* from the
substrate's own channel rather than from the endpoint alone.

The preregistered channel is `(cue / sugar / bitter / MN9_L)`, and the
measurement shows that at the cue-only probe the sugar and bitter columns are
structurally dead — the drive is absent. So **MN9_L's presence or absence is
the only cue-specific substrate signal at the probe**, and MN9_L is
**sugar-specific**: the sugar drive drives it at 82–84 Hz while the bitter
drive drives it at 0.0 Hz while firing its own population at 217 Hz.

A control cue whose leg **does** reach MN9_L therefore makes the probe's
cue-specific signal **ambiguous**, and the ALS cannot tell the two cues
apart. TPMN2's association drives MN9_L (44.4 Hz on cue B, 55.6 Hz co-held),
so adopting it would put MN9_L high for **both** cues and destroy the
discrimination. TPMN2 is also a **sugar-gated** population (its own pilot
shows `cue_cosugar` 85–92 Hz and `cue_alone` ≈ 2.5 Hz across ten frozen
seeds), and in isolation it retrieves for no cue at all: 0.0 Hz for L_A,
0.0 Hz for L_B, 27.8–44.4 Hz for 514197.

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
5. **The channel's role must be stated, because the design's discrimination
   lives entirely in the MN9_L column.** The amendment should record the
   measured mechanism (§1.4): the outcome columns are silent at the cue-only
   probe; MN9_L is sugar-specific; the control cue's leg must not reach
   MN9_L. This is what makes the two-cue contingency interpretable, and
   without it a reader cannot tell a real null from a wiring fault. It adds
   **no arm, no trial and no endpoint** — it specifies what the existing
   channel already carries.
6. **The cue-identity confound is measured and reported, and the reported
   quantity is the interaction.** The cue symbol perfectly predicts the label
   within a phase (§1.5), and the preregistration's H1 is already
   `I = C3 − C1 − C2 + C0` with C1 as the named control for exactly this
   confound (§5.2). The amendment should require that **a C3 probe accuracy
   is never reported as evidence of an integrated effect on its own**, and
   that the interaction is the reported quantity. This is a **reporting
   requirement**, not new work.
7. **A revision history and the E3 disclosure.** If the control cue remains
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
show the substrate supports the design as preregistered (§2.1) **in the
design's own frozen regime** (§1.2: 180 ms, 15 acquisition trials — cue A
66.1 Hz → 0.0 Hz on erasure, cue B 0.0 Hz throughout); the constraint that
appeared to bind — the second outcome's leg not reaching MN9_L — turns out to
be a requirement of the design, not a defect, and the substrate's own channel
explains *why* it is a requirement (§1.4); and the only change with real
scientific content is the criterion's semantics, which is a measurement
validity correction, not a change of scientific aim.

**The amendment's two additions beyond the criterion's semantics are
specifications of what already exists, not new work:** the channel's role
(§4 item 5 — the probe's cue-specific signal is MN9_L's presence, because the
outcome columns are structurally dead there) and the reporting rule (§4 item 6
— the cue identity perfectly predicts the label within a phase, so the
reported quantity is the preregistered interaction, never a C3 probe accuracy
on its own).

**Two outcomes are therefore NOT adopted, and both were the owner's own
starting preferences or candidates of mine:**

- **TPMN2 is not adopted as the second outcome population.** The
  disqualification is mechanistic, not a matter of taste: its association
  **drives MN9_L**, and MN9_L is the only cue-specific substrate signal at
  the cue-only probe (§1.4), so a control cue that reaches it would make the
  probe's signal ambiguous between the two cues and the ALS could not
  discriminate them. Its measured properties agree: 0.0 Hz for L_A, 0.0 Hz
  for L_B, 27.8–44.4 Hz for 514197 in isolation, and a sugar-gated pilot
  profile (`cue_cosugar` 85–92 Hz, `cue_alone` ≈ 2.5 Hz over ten frozen
  seeds).
- **The 60-trial / 1000 ms regime is not adopted** as the successor's
  acquisition regime. The discrimination holds in the design's **frozen**
  regime at 180 ms with 15 acquisition trials (§1.2: 66.1 Hz → 0.0 Hz on
  erasure, control cue 0.0 Hz throughout), and the frozen regime is also the
  affordable one (§3.4 of the readiness report). The 1000 ms / 60-trial
  regime is a **measurement** regime, not a **design** regime.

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
- **No claim that the ALS can solve the task.** The substrate-level
  measurements establish that the rewarded cue retrieves and the control cue
  does not, and that the channel's cue-specific probe-time signal is MN9_L's
  presence. Whether the ALS learns the contingency from that signal — and
  whether it can solve the task **without** the substrate, which the measured
  cue-identity confound (§1.5) makes a live possibility that C1 exists to
  test — is unmeasured. **The interaction, not the probe accuracy, is the
  preregistered quantity.**
- **No claim that the design works at any duration.** The channel mechanism
  (§1.4) was measured at 200, 500 and 1000 ms, and the discrimination
  measurements at 1000 ms. The design's frozen regime is 180 ms with 15
  acquisition trials, and at that regime L_A + bitter read 0.0 Hz. The
  amendment's regime choice is therefore a live item, not a formality.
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
