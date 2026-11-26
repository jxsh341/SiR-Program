# SiR — Integrated Cognitive Learning Experiment: Proposal

**Status:** DESIGN PROPOSAL FOR OWNER REVIEW — inspection and design only. Nothing in this document has
been executed, implemented, or authorized.

**Authoritative scope:** the Hybrid integration environment (`C:\Users\user\SIR program`) is the
proposing environment. ALS (`Artificial Learning System/artificial_cns`) and Icarus (`fly-cognition`)
remain separate, unmodified codebases. This document proposes; it does not modify.

**Provenance of the assessment (read 2026-11-26):** Hybrid HEAD `57914bc` (clean) · ALS HEAD `b9c6d3d`
(clean) · Icarus HEAD `5a82c8f` (clean). The two substrate readiness audits were performed at earlier
commits (Icarus `7657c5e`, ALS `388e452`) and the integration compatibility register records Icarus at
`be845c0` and ALS at `64e3978`; where a claim depends on a later state, the claim is marked.

**What this document does not do:** it does not reopen SLIC R1–R5, does not re-interpret any frozen
endpoint, does not duplicate frozen evidence, and does not implement SC-1 or SC-2.

---

## 1. Research question

**Does the combined operation of ALS and Icarus produce learned, retained and adaptive behaviour that
cannot be adequately explained by either substrate operating independently?**

The question is about a behavioural property of the *integrated system*, not about whether each
substrate can do something on its own, and not about whether both substrates execute. A positive answer
is evidence towards SiR Level 2 (Unified Cognitive Prototype); it is not a demonstration of it.

## 2. Scientific hypothesis

**H1 (integrated effect).** On an experience-dependent behavioural task, the integrated system (C3)
outperforms the stronger single-substrate condition (C1, C2) by more than the sum of their individual
contributions, measured as the interaction `C3 − C1 − C2 + C0`.

**H2 (mechanism).** The interaction is not a generic "more information" effect. It arises because the
two substrates carry *different* learned state that is *complementary at the decision*: the ALS's
learned state determines **what is driven**, and the Icarus's learned association determines **what
the driven network does with it**. A mechanistic reason for supra-additivity exists in the substrate
itself: the Icarus's plasticity rule is multiplicative in pre- and postsynaptic activity
(`η·x·y`, `fly/plasticity.py`), so a drive that is *aligned* with a previously associated cue produces
more than the sum of "drive alone" and "association alone".

**H3 (attribution).** The behavioural effect of each substrate is mediated by that substrate's own
learned state, and removing that state (by erasing it, or by restoring a pristine copy) removes the
behavioural effect.

**H4 (retention and adaptation are separate).** Retention across interruption and adaptation to a
changed contingency are *different* capabilities with different substrates: ALS is competent at
reversal (supervised), Icarus is *not* (its reversal is a traced negative result), but Icarus is
competent at selective/graded erasure. The experiment is designed so that the phase-4 pattern
discriminates which substrate carried the update, rather than assuming a single answer.

**Falsifiers, stated in advance.** H1 is falsified if C3 is indistinguishable from max(C1, C2) with
the preregistered controls at the preregistered thresholds. H2 is falsified if the interaction is
present but the channel-alignment manipulation (the preregistered probe) shows no dependence on
alignment. H3 is falsified if removing a substrate's learned state leaves the behaviour unchanged.
H4 is falsified if the phase-4 pattern does not partition as predicted.

## 3. Existing capability assessment

Claim classes (per the programme's standing taxonomy): **1** experimentally demonstrated · **2**
implemented, not demonstrated · **3** partially demonstrated · **4** proposed · **5** not demonstrated ·
**6** negative/rejected. Evidence layers: **R** ALS · **I** Icarus · **C** coordinator · **S**
integrated system.

### 3.1 Summary

| question | verdict | the one fact that settles it |
|---|---|---|
| **A. Learning across experiences** | **3 — demonstrated in each substrate separately; never demonstrated in the integrated system** | ALS learns by weight updates under a supervised loss; Icarus learns by weight updates under a local Hebbian rule (`apply()` genuinely called, `fly/api.py` L391); but every completed integration experiment trained *only* the ALS's readout while Icarus contributed stimulus responses or activity state, and E2's plastic carry was measured **not** to engage in that configuration |
| **B. Persistent retention** | **3 — demonstrated per substrate; the usable boundary is the trial/episode, and functional retention across an interruption has never been tested jointly** | ALS checkpoints include RNG state (`capture_rng_states`/`restore_rng_states`, `utils/checkpoints.py` L88–167) and E1 4/4 control≡resume bit-identical; Icarus checkpoints weights+config+learning state, hash-verified across processes; but Icarus's full simulation state (membrane/RNG/time) is absent by design and segmented stepping is **not** spike-equivalent (continuous 30/34/40 vs carried 51/28/46) → the equivalence boundary is the trial/episode |
| **C. Adaptation** | **3 — ALS demonstrated (bounded); Icarus's reversal is a negative result; integration untested** | ALS's reversal is measured (`evaluation/reversal.py`, residual-preference and trials-to-criterion metrics) and its adaptation is fast/precise with a measured tolerance profile and quantified collateral damage (0.735–1.000); Icarus's reversal **fails** (coincidence waste, traced at spike level) while its selective/graded erasure is demonstrated (P3 16/16, P4b 4/4) |
| **D. Joint substrate contribution** | **1 for information delivery and retained state; 5 for the contribution of *learned* state** | E0/E1: hybrid − ALS alone **+0.3538 ± 0.0919** (5W/0L/0T) and **+0.3923 ± 0.0919** through the documented routes, with shuffled-response and random-channel controls indistinguishable from ALS alone; E2-A/E2-R: stateful − stateless **+0.3286 ± 0.1611** (5W/0L/0T), reproduced on 100 new sequences with 12 seeds (Wilcoxon p=0.0004883, sign p=0.0004883, Holm p=0.00195). No experiment has ever varied *whether a substrate's learned state is present* |
| **E. Limitations** | **3** | Five material classes exist; the two that bind this design are: the ALS→Icarus path is a coarse three-slot rate modulation whose **learning-leverage has never been measured**, and the Icarus's within-trial state cannot be addressed (whole-trial simulator) |

### 3.2 A — what learning state actually exists, and who owns it

- **ALS (layer R, class 1).** The learned state is the **weight set** (optimiser updates under a
  cross-entropy loss) plus, within an episode, the recurrent SSM state. Weights persist across an
  800-episode curriculum and across checkpoints; the recurrent state is **reset per episode by
  design**. ALS's learning is **supervised** — the environment's reward is recorded but unused, and
  `policy_gradient_loss` exists but is not wired into any loss (`training/losses.py` L22). Learning is
  distinguished from memorisation by held-out decode, rule-conforming held-out cues and unseen-size
  probes. ALS's own audit classifies "learn from feedback" as *partially demonstrated* for this reason.
- **Icarus (layer I, class 1, bounded).** The learned state is the **synaptic weight matrix** (CSR),
  modified by a rate-form Hebbian rule `η·x·y` with V_CLIP clipping (`w_max=766`), confined to
  existing structural edges on the cue→1-hop pathway, and genuinely applied (`I5`). Acquisition is
  demonstrated in a narrow characterised regime (GNG521 cue+sugar → MN9 82–87 Hz; confirmatory P2
  8/8) with **cue-only retrieval** at 76–89 Hz, certified erasure (L6a 11/11; wide oracle 44/44),
  graded dose (P3 16/16) and selective multi-memory removal (P4b 4/4). Transfer is **weak**
  (held-out accessibility predictor 4/6).
- **Hybrid (layer C, class 2).** `OwnershipRegistry` gives every parameter exactly one owner
  (`ALS_GLOBAL` / `ICARUS_LOCAL` / `FROZEN`) and **raises** on a double registration; `UpdateArbiter`
  applies global-then-local updates and raises if a local update targets a globally owned parameter.
  The *mechanism* for jointly learning two substrates therefore exists and is tested; the *experiment*
  that exercises it has not been run.

**The specific state this experiment will treat as the learning state:** for the ALS, the weight
delta across the acquisition phase (with the recurrent state explicitly *not* counted as learning,
because it is reset per episode); for Icarus, the weight-matrix hash delta across acquisition, with
the edge count unchanged (plasticity never creates edges).

### 3.3 B — retention: what storage exists, and where the boundary is

| substrate | what is stored | what is verified | the boundary |
|---|---|---|---|
| ALS | model + optimiser + step + config + env + **RNG states** | hash-verified checkpoints; E1 4/4 control≡resume bit-identical; 12/12 seeds reproduce recorded metrics within 1e-6 from checkpoint+config | **no intra-episode resume**; the recurrent state is per-episode |
| Icarus | weights + config + learning state (`LearningController`) | hash-verified save/load, cross-process load, tamper detection, state export/import | **no membrane/RNG/time**; segmented stepping is not equivalent → **the equivalence boundary is the trial/episode** |

**Consequence for the design (binding):** the interruption in Phase 3 occurs at a **trial/episode
boundary**, never mid-trial. A mid-trial interruption is not supported by either substrate and is not
claimed. Storage is not memory: the retention endpoint (§6.2) measures *functional* retention and
separates it from restoration and from availability.

### 3.4 C — adaptation: the two substrates fail differently

- ALS can reverse a mapping, and the instrument already exists (`residual_preference_old_mapping`,
  `trials_to_criterion`). It can also be *hurt*: naive multi-task updates cause collateral damage of
  0.735–1.000, with measured mitigations (freeze partitions, rehearsal, balanced staging, per-step
  state-budget line search) that themselves carry measured residual cost.
- Icarus **cannot reverse**: the reversal is a traced negative result (arrivals +34%, spikes −45% at a
  ~300 Hz onset boundary; the GNG521 circuit is stable at 2.75× the crossing dose). Icarus *can*
  unlearn in a selective, graded, certified way.
- The ALS's **goal/progress signal is a correlate, not a cause** (PC1 8/8 decodable; PC2 causally
  used in 2/8 seeds) → goal/progress remains coordinator-owned and is not required by this experiment.

**Consequence for the design (binding):** the Phase-4 contingency change is expressed as a change in
the *outcome label* for an unchanged cue, so ALS's supervised learning is the mechanism expected to
carry the update. The Icarus's contribution to Phase 4 is *not* assumed; it is measured (its weight
hash and its probe response are recorded per phase) and its expected contribution is small. The
experiment therefore predicts a **phase-specific asymmetry**, which is the point of Phase 4.

### 3.5 D — joint contribution: what is already shown, and what is not

Already shown, with the controls that make it meaningful:

| result | value | control |
|---|---|---|
| hybrid − ALS alone (E0, real substrates, 5 seeds × 2 restarts) | **+0.3538 ± 0.0919**, 5W/0L/0T | response shuffled +0.3615; random channel +0.3385; ALS alone − shuffled +0.0077 (n.s.) |
| same through the documented routes (E1) | **+0.3923 ± 0.0919** | same signs, same significance |
| stateful − stateless hybrid (E2-A) | **+0.3286 ± 0.1611**, 5W/0L/0T | stateless 0.6714; history-shuffled and random-channel arms at baseline |
| E2-A on 100 new sequences, 12 seeds | 1.0000 ± 0.0000, 12/12; Holm p=0.00195 | all controls at the majority-class baseline (0.5909) |

The per-substrate pathway is explicit and measured:

- **ALS → Icarus:** the ALS's per-node drive → three population rates (cue / sugar / bitter). The
  reduction is *reported*, not assumed: the quantiser records the requested drive, the delivered rate
  and the within-population spread it discarded. The substrate's own three-slot limit is a constraint,
  not a choice.
- **Icarus → ALS:** per-node spike counts via an anatomical correspondence (cue / sugar / bitter /
  MN9_L), never pooled. Node identity is preserved and measured (a signal at ALS node 3 changes only
  Icarus neuron 3's drive; maximum change elsewhere 0.000e+00).
- **The feedback loop is bounded:** the accumulated trace plus the reverse channel is positive-gain,
  so a `tanh` on the activity encoder bounds the reverse injection; the information survives the
  bounded monotone map while the unbounded growth does not (a 2000-step run reached NaN without it).

**Not shown, and the precise gap this proposal addresses:** every completed experiment varied what the
Icarus *carries* (a stimulus response, or an activity state). None varied whether a substrate's
**learned state** is present, and none ran a learning→interruption→adaptation sequence. The
interaction between two learned states, and their behavioural attribution, are untested.

### 3.6 E — material limitations, classified

Only limitations that bind this experiment are listed. The failure mechanism is stated, not assumed,
and no implementation fix is proposed for a limitation that a design can avoid.

| # | limitation | class | how this design handles it |
|---|---|---|---|
| L1 | ALS has **no** external activity input port in its source at `b9c6d3d` (no `activity` symbol exists in `src/artificial_system`); the reverse channel reaches ALS through the E0-proven **reserved node-feature column** and a **reference patch** (`requirements/reference/ALS_activity_port.patch`) that the ALS agent has not adopted (REQ-ALS-1 outstanding) | 1 — missing information (at the ALS interface) | the experiment pins the delivery route it uses and treats the port adoption as a delivery-route upgrade with the same code path. This is a finding about the architecture's interface, not a mid-experiment repair |
| L2 | ALS→Icarus is a coarse three-rate modulation; its **learning-leverage is unmeasured** | 5 — information is used but produces an unmeasured effect | the **channel-leverage control** (§7.3) supplies the upper bound of what the ALS's learned drive could achieve, so a null C3−C1 interaction is attributable rather than ambiguous |
| L3 | Icarus's within-trial state cannot be addressed (whole-trial simulator; segmented stepping not spike-equivalent) | 2 — information exists but cannot be retrieved | the interruption is at a trial/episode boundary (§3.3); no claim is made about mid-trial resume |
| L4 | The substrate's retained state is swamped by a concurrent drive on the same population (E2-B: 36.7 retained spikes against ~870 driven) and destroyed by a distractor on the carrier population (separability 1.000 → 0.600, and **not** recoverable by training: 0/5 above baseline) | 3 — information is retrieved but not applicable | the probe reads the substrate at an **unstimulated** step (the E2-A route, which is the route that worked) and the gap contains **no carrier-population activity**; a distractor condition is not part of the primary experiment |
| L5 | A trained ALS exploits small residual signals, so a raw-logit "the ALS has forgotten" gate underestimates its competence (E2-B: `als_only` 0.7429 against a raw logit dependence of ~0.013) | 4 — information is applicable but not used as the gate assumed | every identifiability gate in this experiment probes a **trained** ALS, not raw logits |
| L6 | ALS has no persistent episodic store, no planner/goals, no reward-driven action selection; Icarus has no multi-step reasoning, one actuator and one cue class | 5 — not demonstrated | the task is built from the substrates' demonstrated envelopes only: no goal representation, no reward-driven policy, no multi-step inference |

## 4. The four experimental conditions

The conditions are a **2 × 2 factorial in whether each substrate's learning mechanism is permitted to
act**. Both substrates are always present and always exercised, so the behavioural outcome is defined
in every cell; what differs is which substrate contributes **learned state** to the decision pathway.
This reading matches the owner's condition definitions literally: C0 is the cell in which *neither*
substrate contributes learned state.

| cell | ALS learning | Icarus learning | what the cell isolates | the owner's label |
|---|---|---|---|---|
| **C0** | off (readout frozen at initialisation) | off (learning controller disarmed, pristine weights) | the untrained loop: innate/prior response and the substrate's own non-learned dynamics | *neither contributes learned state* — baseline |
| **C1** | **on** (outcome-supervised updates over the acquisition phase) | off | the ALS's learned state's contribution alone | *ALS only* |
| **C2** | off | **on** (Hebbian acquisition on the cue pathway) | the Icarus's learned association's contribution alone | *Icarus only* |
| **C3** | **on** | **on** | the joint contribution and the interaction | *jointly* |

**Equivalence guarantees (mechanically checked, not asserted).** Every cell receives an identical
task stream: the same sequences in the same order, the same stimuli and drives, the same outcome
labels, the same number of acquisition episodes, the same probe trials, the same evaluation split,
the same seeds, the same scorer and the same thresholds. The only difference is which learning
mechanisms are permitted to act. An **exposure ledger** records per cell: episodes presented, labels
supplied, drives delivered, acquisition trials run, probe trials run, and the weight-hash and
optimiser-step counts of each substrate; the ledger is compared across cells before any result is
read, and a difference fails the run as a design error.

**Information access.** The outcome label reaches the ALS in every cell that permits ALS learning, and
never reaches the Icarus in any cell: the Icarus learns only from co-occurrence between a cue and a
drive, which is its own mechanism. This asymmetry is a property of the substrates, not a privilege
granted to the joint condition.

**No privileged training.** C3 receives the same episodes, the same labels and the same drive budget
as every other cell.

## 5. Behavioural task

The task is built from the programme's existing instruments rather than a new environment: the real
sugar/bitter GRN populations of the Icarus snapshot, the anatomical correspondence (cue / sugar /
bitter / MN9_L), the E0-proven channel, the E2-A probe route, and the ALS's existing graph task
family. No new benchmark is invented.

**Task: cue–outcome conditioning with a cue-only probe, an episode-boundary interruption, and a
changed contingency.**

| phase | what happens | what is measured |
|---|---|---|
| **1 — initial experience** | N acquisition episodes. Each presents a cue population (sugar-like or bitter-like) and an outcome drive, co-occurring. The ALS receives the outcome label and updates its weights (its demonstrated supervised mechanism). The Icarus receives the co-occurrence on its plastic cue pathway (its demonstrated Hebbian mechanism) | the pre-experience probe response (the baseline for the learning contrast) and the per-substrate state identifiers |
| **2 — subsequent experience** | A cue-only probe: the cue population is stimulated **without** the outcome drive — the condition under which Icarus retrieval is demonstrated (76–89 Hz post-acquisition). The system's response is recorded | **learning**: the probe-response contrast after Phase 1 minus the same contrast before it |
| **3 — interruption** | At a trial/episode boundary: checkpoint both substrates, terminate the process, restore in a **fresh process**, then repeat the identical probe | **retention**: the post-restore probe response against the pre-interruption response, and against the pristine-restore control |
| **4 — changed conditions** | The outcome label for one cue flips, so the previously rewarded association is no longer correct. Fresh experience follows under the new contingency | **adaptation**: the post-change probe response against the pre-change response, plus the residual preference for the old mapping, plus which substrate's state changed |

**Why this task and not an elaborate one.** Each phase is answerable by an instrument that already
exists and has been exercised: cue-only retrieval (Icarus), supervised reversal with residual-preference
and trials-to-criterion metrics (ALS), checkpoint/restore with RNG capture (ALS), weight-hash
identity and tamper detection (Icarus), and the ALS's existing evaluation harness with held-out
splits and per-class reporting.

**Substrate-response caching.** The substrate's per-sequence responses are computed **after**
acquisition and cached, so the ALS's training epochs cost no substrate time (the E0 cached design).
This matters for independence (§9.3): the cached response already contains the learned state, so the
independent unit is the (seed, sequence) pair, never the training epoch.

**Sequencing constraint carried from E2.** The probe reads the substrate at an **unstimulated** step,
and the gap between acquisition and probe contains no carrier-population activity (L4). The substrate's
sugar signature is transient (dies within ~750 ms) while its bitter signature is self-sustaining, so
the probe gap is set from the measured window and the readout is reported **per class**, because the
retained signal is asymmetric by construction (the bitter history is decoded from a *present* residual,
the sugar history from an *absent* one — E2-A's own finding).

## 6. Learning, retention and adaptation measurements

All quantities are operational definitions over quantities the existing instruments already produce.
Every endpoint is reported **per class** and **per seed**, never as an aggregate alone.

### 6.1 Learning

| quantity | definition |
|---|---|
| **L1 — probe-response contrast** | `contrast = response(cue_probed) − response(matched_control_cue)` on the probe set, after Phase 1, minus the same contrast measured before Phase 1 on the same set. Reported for the substrate readout and for the ALS's logit contrast separately |
| **L2 — learned-state identifier (ALS)** | the SHA-256 of the ALS's parameter vector before and after Phase 1, plus the optimiser step count. A cell claiming ALS learning must show a non-zero step count and a changed hash |
| **L3 — learned-state identifier (Icarus)** | the Icarus's weight-matrix hash before and after Phase 1, with the edge count asserted **unchanged** (plasticity never creates edges). A cell claiming Icarus learning must show a changed hash and an unchanged edge count |
| **L4 — causal attribution** | after the learning measurement, the substrate's learned state is removed (Icarus: `erase()` on the acquired association; ALS: restore the pre-acquisition parameter vector) and the probe is repeated. The behavioural effect must **shrink by the amount predicted** by the pre-removal contrast. A behavioural effect that survives the removal is not attributed to that substrate's learning |
| **L5 — non-learning control** | the same probe on a cell in which the relevant learning mechanism was off (C0/C1/C2 as applicable). The learning contrast must exceed it by the preregistered minimum |

**"Learning occurred"** is asserted only when L1 > minimum effect, L2/L3 show the corresponding state
change, L4 shows the effect depends on that state, and L5 holds. A weight delta without a behavioural
effect is *memorisation without use*; a behavioural effect without an identified state is reported as
unattributed.

### 6.2 Retention — three separate measurements, not one

| quantity | definition | what it proves |
|---|---|---|
| **R1 — state restoration** | the checkpoint was written, its hash verified, and the restore completed without error in a fresh process | **storage only.** It is explicitly *not* evidence of memory |
| **R2 — memory availability** | the learned state is present and decodable after restore (Icarus weight hash equals the pre-interruption hash; ALS parameter hash equals the pre-interruption hash; the Icarus's cue-only response post-restore is separable from pristine) | the content survived. Still **not** evidence that it is used |
| **R3 — functional behavioural retention** | the probe response after restore matches the pre-interruption probe response (paired difference), **and** exceeds the pristine-restore control (same restore path, no learned content) | the capability. Only R3 may be described as retention |

The **pristine-restore control** is what separates "a file came back" from "the function came back": it
executes the identical restore path against an unlearned checkpoint. The ALS's contribution to R3 is
**weight-level** by construction (its recurrent state is reset per episode and is not restored), so R3
tests learned weights, not working memory — stated here so the claim is not over-read.

### 6.3 Adaptation

| quantity | definition |
|---|---|
| **A1 — post-change behaviour** | the probe-response contrast after Phase 4's fresh experience, against the same contrast before the change |
| **A2 — obsolete persistence** | the residual preference for the previously rewarded mapping after the change, using ALS's existing metric `residual_preference_old_mapping` on the probe set |
| **A3 — relearning cost** | episodes to criterion after the change, using ALS's existing `trials_to_criterion` metric |
| **A4 — attribution** | which substrate's state changed in Phase 4: the ALS's parameter-hash delta and optimiser steps; the Icarus's weight-hash delta and edge count. A behavioural change with no state change in either substrate is reported as **input-driven**, not adaptation |
| **A5 — expected asymmetry** | the preregistered expectation that ALS carries the update (it can reverse) and Icarus does not (its reversal is a traced negative), unless its association is explicitly erased. A pattern contradicting this is reported as a finding, not corrected |

## 7. ALS and Icarus contribution measurements

### 7.1 The primary contrast structure

Per seed, with the cell scores `s0, s1, s2, s3` from the primary endpoint:

| contrast | question |
|---|---|
| `C1 − C0` | does ALS learning change behaviour? |
| `C2 − C0` | does Icarus learning change behaviour? |
| `C3 − C1` | does adding Icarus learning to a learning ALS add anything? |
| `C3 − C2` | does adding ALS learning to a learning Icarus add anything? |
| **`I = (C3 − C1) − (C2 − C0) = C3 − C1 − C2 + C0`** | **the interaction** |

The primary endpoint is a **continuous** behavioural quantity (the probe-response contrast of §6.1),
which is what makes the interaction a meaningful algebraic quantity rather than a difference of
proportions.

### 7.2 What the interaction does and does not mean

**Appropriate for this task because:** the four cells differ in exactly one binary factor each, share
every other element of the protocol, and the endpoint is continuous and measured on the same probe set
in every cell. Under those conditions the interaction is the standard 2 × 2 additive interaction and is
the correct test of whether the combined operation exceeds the sum of the parts.

**Limitations, stated explicitly:**

1. `I > 0` shows an **additive departure**, not "synergy" in the strong sense. Complementarity — one
   substrate supplying information the other cannot obtain — also produces `I > 0`. The task's mechanism
   (§2, H2) is a *specific* kind of complementarity, and it is tested separately by the alignment
   probe (§7.3) rather than inferred from `I`.
2. The interaction's variance is the sum of four arms' variances, so its confidence interval is the
   widest in the family. The seed count is chosen for it (§9.2).
3. `I` is only meaningful if the four cells are genuinely comparable, which is why the exposure ledger
   check (§4) precedes the analysis rather than accompanying it.
4. **A positive interaction alone does not prove unified cognition.** It shows that in this task, on
   this substrate pair, with these controls, the joint condition behaves differently from the sum of
   the singles. It does not show generality, planning, reasoning, or autonomy.

### 7.3 Attribution probes (three, all preregistered)

1. **Channel-leverage bound.** Replace the ALS's drive with the *ideal* drive for the probe (the drive
   that maximises the substrate's readout for that cue) while keeping everything else identical. This
   is the upper bound of what the ALS's learned drive could achieve. If the ideal drive yields little
   more than C3, the ALS's learning is already near-optimal; if it yields much more, the ALS's learning
   is the bottleneck and the coarse three-rate channel (L2) is the limiting factor. This is what makes
   a null `C3 − C1` attributable instead of ambiguous.
2. **State-dependence probe.** Re-run the winning condition with the substrate's learned state removed
   (L4). The behavioural effect must disappear. This is the control against "the coordinator produced
   the result".
3. **Alignment probe.** Drive a *misaligned* population (the cue's drive routed to the other
   population) while holding the learned state fixed. Under the multiplicative Hebbian rule, the
   aligned condition must exceed the misaligned one. This is the direct test of H2's mechanism.

### 7.4 Per-substrate participation receipts (every run)

Each run records, per substrate: the Icarus's weight hash, edge count, total spikes and the per-node
response for the cued, driven and readout populations; the ALS's parameter hash, optimiser step count
and loss trajectory; and the channel's requested drive, delivered rate and discarded within-population
spread. A run in which a cell that claims learning shows no state change is a **failed run**, not a null
result.

## 8. Controls and failure criteria

### 8.1 Controls (each answers one named confound)

| confound | control |
|---|---|
| random or innate response | **C0** (both learning mechanisms off) as the floor; the majority-class rate of the **exact** test split, never 0.5; a constant-predictor check on the per-class split |
| previous state contamination | a fresh ALS initialisation and a pristine Icarus snapshot per seed, with the Icarus's pristine weight hash asserted and the ALS's checkpoint provenance recorded |
| unequal training exposure | the **exposure ledger** (§4) compared mechanically across cells before any result is read |
| unequal information access | the outcome label never reaches the Icarus; the ALS's label use is identical across cells; the channel's *content* is identical in all four cells, and only the learned states differ |
| substrate execution without contribution | the participation receipts (§7.4); plus the **shuffled-response** and **random-channel** controls already established in E0/E2, which separate "the substrate carries information" from "an extra channel helps" |
| coordinator producing the result independently | the ALS-only cell C1; the stateless analogue of the substrate's state (reset before the probe); and the channel-leverage bound (§7.3) |
| restoration reproducing a state without restoring functional influence | the **pristine-restore control** in R3 (§6.2) |
| behavioural change caused by altered inputs rather than learning | the probe input is byte-identical before and after each phase; only the learned state differs. An identical-input assertion is recorded per probe |
| a trained ALS exploiting small residual signals (L5) | every identifiability gate probes a **trained** ALS, and the gate is run on the **same population and split** the arms use |

### 8.2 Failure conditions, fixed before execution

A run set is **invalid** (a design error, no scientific result) if: the exposure ledger differs across
cells; any identifiability gate fails; any participation receipt is missing; the pristine-restore
control behaves like the learned restore; or the substrate's response is degenerate (an all-zero readout
or a constant prediction).

A run set is a **valid result** — including a null — if:

| outcome | the conclusion |
|---|---|
| `C3` indistinguishable from max(`C1`, `C2`) with `I`'s CI spanning 0 | **no integration advantage on this task**: the substrates are substitutable here, and the pair does not behave as an integrated loop |
| `C2 = C0` (Icarus learning changes nothing) | the Icarus's learned association is **not behaviourally relevant** in this configuration; report the substrate's acquisition receipt alongside, so "learned but unused" is distinguishable from "did not learn" |
| learning present in Phase 2 but absent in Phase 3 (R3 fails) | **retention failure**: the learned state is stored or restored but does not influence behaviour; localise it to the substrate boundary (trial-level equivalence) or the ALS's weight-level carry |
| Phase 4 indistinguishable from Phase 2 (no change, obsolete mapping retained) | **adaptation failure**: the obsolete association persists; ALS's reversal competence did not transfer to this task's conditions |
| the advantage is explained by exposure or information access | **design invalid**, not a result |
| `I > 0` but the alignment probe shows no dependence on alignment | H2's mechanism is **not** supported; the interaction is generic complementarity |

No criterion, threshold, arm or endpoint is changed after any result is read.

## 9. Statistical and repetition strategy

### 9.1 Protocol (unchanged from E0/E1/E2, so results are comparable)

Stratified train/validation/test split at the **sequence** level; checkpoint selection on validation;
the test split evaluated **once**; seeds repeated; **paired** per-seed differences with 95% confidence
intervals; the baseline is the majority-class rate of the exact test split; per-class reporting on
every arm; the identifiability gate measured on the same population and split the arms use; every
quoted number verified mechanically against the stored result file.

### 9.2 Repetitions, and why this number

The paired family is five contrasts (§7.1), so the weaker-assumption two-sided sign test's attainable
minimum p is `2/2^n` and Holm over the family of five requires `p_raw < 0.05/5`. That gives
`n ≥ ceil(log2(2·5/0.05)) = 8` seeds; **12 seeds** are proposed, matching the count E2-R adopted for
the same reason, with **2 restarts** per seed (a fresh process re-running the same seed).

- **Primary test:** Wilcoxon signed-rank (exact) on the paired per-seed differences.
- **Cross-check:** the sign test (weaker assumption), reported alongside; the two must agree in
  direction and significance, or the result is reported as unresolved.
- **Family-wise:** Holm correction over the five primary contrasts, with the corrected p reported.
- **Interval:** the 95% CI on the paired differences, and the sign test's floor stated in the report.
- **Symmetry:** the symmetry assumption is *checked*; when every difference is identical the
  distribution is a point mass and the check is reported as **degenerate, not failed**.
- **Per-seed values** are printed beside every aggregate, with the selected epoch/step beside any
  aggregate score, so a lopsided per-seed pattern cannot hide inside a mean.

### 9.3 Independence of repetitions (not repeated measurements)

- A **seed** fixes: the ALS's initialisation, the task-stream generation seed, the Icarus's acquisition
  seed and the evaluation split. Seeds are the unit of statistical replication.
- A **restart** re-runs the same seed in a fresh process with a different restart order.
- **Training epochs over a cached substrate response are not repetitions.** The cached response already
  contains the acquired state, so the independent unit is the (seed, sequence) pair. The report states
  the number of seeds, the number of sequences and the number of training epochs separately, so no
  count can be mistaken for another.
- **Phase-3 restoration is one restoration per (seed, condition)**, not a re-measurement of the same
  state: the pre-interruption and post-restore probes are paired within the seed, and the
  pristine-restore control is a separate condition-level measurement.

### 9.4 Cost (from measured figures, not estimates)

Measured: the real Icarus substrate is **40,290 neurons**, **0.279 s per trial** (20 ms trial); E2-A/E2-R used
100 sequences at ~25 minutes of substrate time; the ALS's training cost is minutes. The acquisition
phase adds plasticity-armed trials per sequence, so the substrate term is
`sequences × acquisition_trials × 0.279 s` per cell. **The per-trial cost must be re-measured on this
host and the sequence and trial counts fixed from that measurement before execution**; the proposal
does not assert a total runtime it has not measured.

## 10. Existing infrastructure limitations

Only limitations that materially prevent this experiment are listed. The failure mechanism is stated
first; the classification follows the five mechanisms in the brief.

| id | limitation | mechanism | consequence for this experiment |
|---|---|---|---|
| **L7** | No existing script runs a **multi-phase learning protocol** (acquire → probe → interrupt → adapt) over the four conditions. The completed integration experiments (E0/E1/E2/E2-R) are single-phase: a readout trained on precomputed substrate responses, with the substrate's state either present or reset | 1 — missing capability, not missing information | an **experiment harness** is required (§11.1). It is the experiment's apparatus, built from existing components, not new architecture |
| **L8** | `src/integration/icarus_real.py` exposes no learning control: no `acquire`, `present_cue`, `erase`, no `LearningController` arm/disarm, no checkpoint call — although `fly/api.py` v1.1.0 provides all of them and `fly/api.py`'s learning is genuinely applied | 1 — the capability exists on the substrate side but is unreachable from the Hybrid side | a **learning-control pass-through** is required (§11.2). Without it the Icarus's learned state cannot be created, armed, or identified from the Hybrid side |
| **L9** | `src/integration/als_real.py` exposes no checkpoint or restore call, although the ALS provides `capture_rng_states`/`restore_rng_states` and a complete checkpoint payload (`utils/checkpoints.py` L88–167), verified by the ALS agent as E1 4/4 control≡resume bit-identical | 1 — the capability exists on the substrate side but is unreachable from the Hybrid side | a **checkpoint/restore pass-through** is required (§11.3). Without it Phase 3 cannot be executed as an interruption |
| **L10** | The ALS→Icarus path is a coarse three-rate modulation (L2), and the Icarus→ALS path reaches ALS through a reserved column plus an unadopted reference patch (L1) | 4 — applicable but not used as intended | **not repaired**: the channel-leverage bound (§7.3) measures the ceiling, and the delivery route is pinned and reported |
| **L11** | The Icarus's retained state is asymmetric (transient sugar signature vs self-sustaining bitter signature) and is destroyed by carrier-population activity | 3 — retrieved but not applicable | the probe reads at an unstimulated step, the gap carries no carrier activity, and the readout is reported per class |
| **L12** | Neither substrate has a persistent episodic store, a planner, a goal representation, or reward-driven action selection | 5 — not demonstrated | the task is built from the demonstrated envelopes only; no goal or reward-driven selection is claimed or required |

**What is explicitly *not* a limitation of this experiment:** the absence of multi-step reasoning in
Icarus, the absence of a planner in ALS, and the absence of mid-episode resume. The task requires none
of them.

## 11. Minimum required implementation changes

Three changes, all inside the existing Hybrid repository, all additive. **None is implemented here.**
None modifies ALS or Icarus; none touches a frozen artefact; no new codebase, journal, state layer or
evidence framework is introduced.

### 11.1 The experiment harness

| question | answer |
|---|---|
| 1. What requirement cannot be satisfied now? | Running the four-condition, four-phase protocol with identical task streams, an exposure ledger, an interruption, per-substrate participation receipts, and an independent scorer (L7) |
| 2. Which component is responsible? | The Hybrid integration environment — it owns coordination and experimental execution |
| 3. Why is this not a measurement problem? | The phases *are* the experiment. No existing measurement can produce an acquisition→probe→interrupt→adapt sequence, because no existing code runs one |
| 4. Minimum intervention | One new harness module that composes the **existing** adapter (`ALSICarusAdapter`), the **existing** real-substrate shims (`RealALSShim`, `RealIcarusSubstrate`), the **existing** `PopulationRateQuantiser` and anatomical correspondence, the **existing** held-out evaluation protocol, and the **existing** `prototypes/verify_e0.py`-style number-verification pattern. It adds no component to the architecture |
| 5. How is it tested without changing unrelated behaviour? | The existing integration contract tests (30) and the real-substrate tests (9 + 9) must remain green and unchanged; the harness adds its own tests for the exposure ledger, the participation receipts, the pristine-restore control, the identical-probe assertion, and the refusal path when a substrate is unavailable. A dry run against the reference substrates completes with no state change |

### 11.2 Icarus learning-control pass-through (in the Hybrid's shim)

| question | answer |
|---|---|
| 1. What requirement cannot be satisfied now? | Creating, arming, erasing and identifying the Icarus's learned state, and checkpointing it, **from the Hybrid side** (L8) |
| 2. Which component is responsible? | `src/integration/icarus_real.py` — the Hybrid's own shim over `fly/api.py` v1.1.0 |
| 3. Why is this not a measurement problem? | The substrate's acquisition API is unreachable through the shim, so the Icarus's learned state cannot exist in the experiment at all. No measurement can recover it |
| 4. Minimum intervention | A thin wrapper exposing `LearningController` arm/disarm, `acquire`, `present_cue`, `erase` and `save_checkpoint`, delegating to the existing API. It must preserve the shim's existing trial-granular substrate path and the **disarmed-by-default** guarantee (the probe path never learns) |
| 5. How is it tested without changing unrelated behaviour? | A test that the probe path leaves the weight hash unchanged when disarmed (the guarantee already asserted for `I7`), a test that `acquire` changes the hash and `erase` restores it toward pristine, and the unchanged existing real-substrate tests as the regression guard |

### 11.3 ALS checkpoint/restore pass-through (in the Hybrid's shim)

| question | answer |
|---|---|
| 1. What requirement cannot be satisfied now? | Saving and restoring the ALS's model, optimiser, config and **RNG state** at the episode boundary, and doing it across a process boundary (L9) |
| 2. Which component is responsible? | `src/integration/als_real.py` — the Hybrid's own shim over the ALS's checkpoint utilities |
| 3. Why is this not a measurement problem? | Phase 3 is an interruption. Without a save/restore path there is no interruption, only a pause |
| 4. Minimum intervention | A wrapper over the ALS's existing checkpoint helpers, restoring RNG states as well as parameters, and returning the checkpoint's own hash for verification |
| 5. How is it tested without changing unrelated behaviour? | A test that a restore in a **fresh process** reproduces the pre-interruption probe response bit-identically, and the existing ALS-shim tests (9) unchanged |

**Not requested, and why:** REQ-ALS-1 (a first-class ALS activity port) is **not** on the critical path —
the reserved node-feature column is E0-proven and the reference patch is proven but unadopted; the
upgrade is a delivery-route change with the same experiment code (L1). REQ-ICA-2 and REQ-ICA-3
(per-neuron drive, per-timestep spikes) are phase-2 requests and are not needed at trial granularity
(L3). Implementing SC-1 or SC-2 from the R5 programme is outside this proposal entirely and is not
authorized.

## 12. Expected scientific conclusions under different outcomes

| observed pattern | conclusion | what it does **not** establish |
|---|---|---|
| `C3 > C1`, `C3 > C2`, `I` CI excludes 0, alignment probe positive, R3 passes, A1 shows adaptation | **the integrated pair produced learned, retained, adaptive behaviour exceeding either substrate alone on this task, with a measured supra-additive component** | generality, planning, reasoning, autonomy, or SiR Level 2. It is one task, one substrate pair, one encoding |
| `C3 > C1`, `C3 > C2`, but `I` CI spans 0 | the joint condition is better than either single substrate, but **no additive interaction** — the substrates' contributions are redundant | that the pair is a unified loop; two additive channels can produce this too |
| `C3 ≈ max(C1, C2)` | **no integration advantage**: on this task the substrates are substitutable, and the pair does not behave as an integrated loop | that the architecture cannot integrate; it bounds *where* an advantage can appear |
| `C2 = C0` with a clean Icarus acquisition receipt | the Icarus **learned but its learning was not behaviourally relevant** in this configuration | that Icarus cannot learn — its acquisition is separately demonstrated |
| `C1 = C0` with a clean ALS training receipt | the ALS's learning did not change behaviour at this scale: either the task is below its competence, or the channel cannot express the difference | that ALS cannot learn — that is separately demonstrated |
| learning present, R3 fails | **retention failure**: the learned state is stored or restored but does not influence behaviour after interruption; localise to the substrate boundary or the ALS's weight-level carry | that the substrates lack memory — retention is separately demonstrated within their boundaries |
| Phase 4 shows no change | **adaptation failure**: the obsolete association persists; ALS's reversal competence did not transfer to these conditions | that ALS cannot reverse — its reversal is separately measured |
| `I > 0` but the alignment probe is flat | the interaction is generic complementarity, **not** the multiplicative mechanism | H2's mechanism |
| the channel-leverage bound far exceeds C3 | the ALS→Icarus channel, not the substrates' learning, is the limiting factor | that the ALS failed to learn |
| any invalidity condition fires | **no scientific result** — the run set is void and the cause is reported | anything about the substrates |

**A failed experiment is acceptable if it resolves the question.** The above table is the preregistered
interpretation map, fixed in advance, so that whichever row occurs, the conclusion is already written.

## 13. Execution and authorization requirements

**Authorization sought (nothing below is authorized by this document):**

1. **A preregistration package, frozen and committed before any run:** the protocol, the four
   conditions, the phase definitions, the endpoint definitions, the thresholds and minimum effects, the
   seed and sequence counts, the gates, the failure conditions, and the interpretation map of §12.
   Thresholds and minimum effects are set from a **calibration probe on the reference substrates**, not
   from the experimental cells.
2. **An execution authorization record** naming the exact artefacts by SHA-256 (the harness, the two
   shim changes, the substrate snapshots, the protocol), the scope (4 conditions × 12 seeds × 2
   restarts, plus the control arms), and the explicit exclusions.
3. **The owner's explicit execution grant**, recorded verbatim, bound to those digests. The grant
   covers execution only; it does not authorize production changes, inference-semantics changes, a
   successor experiment, or any change to ALS, Icarus, or the frozen SLIC evidence.
4. **An independent review** of the preregistration and the harness before execution — the programme's
   established practice for every experiment that has followed this protocol.
5. **A fail-closed integrity verifier** (the `prototypes/verify_e0.py` pattern extended): it asserts
   the substrate repositories are untouched at the recorded commits, the exposure ledger is equal
   across cells, every participation receipt is present, every quoted number matches the stored result
   file, and the preregistered thresholds were not altered after the first result was read.
6. **An evidence freeze** after execution: a manifest of every artefact, a checker that fails if any
   frozen artefact changes, and a report that separates the endpoint results from the cross-run
   reproducibility.

**Standing constraints for the execution, restated so they cannot be lost:** ALS and Icarus are not
modified by us; the interruption is at an episode boundary only; no production state, journal, ledger
or promotion path is touched; the only labels used are the task's own outcome labels, used identically
in every cell, and they are the ALS's demonstrated training signal — no answer-key or accuracy
measurement is proposed; and the behavioural endpoint is a response contrast, not a benchmark score.

## Final recommendation

### OPTION B — READY WITH MINIMAL CHANGES

**The experiment is scientifically feasible with the existing architecture.** The three changes listed
in §11 are necessary, are confined to the Hybrid repository, and are indispensable for reasons that are
not measurement problems:

1. **The experiment harness** (§11.1) — because the acquisition→probe→interrupt→adapt protocol with
   four matched conditions does not exist in any form, and the phases are the experiment.
2. **The Icarus learning-control pass-through** (§11.2) — because the substrate's acquisition, erasure
   and checkpoint APIs exist at `fly/api.py` v1.1.0 but are unreachable through the Hybrid's shim, so the
   Icarus's learned state cannot be created or identified without it.
3. **The ALS checkpoint/restore pass-through** (§11.3) — because the ALS's complete, RNG-complete
   checkpoint mechanism exists and is verified, but is unreachable through the Hybrid's shim, so Phase 3
   cannot be an interruption without it.

**Not needed, and deliberately not requested:** a first-class ALS activity port (the E0-proven reserved
column suffices; adoption is the ALS agent's decision), per-neuron drive or per-timestep spike outputs
(trial granularity suffices), any new journal, state layer, evidence framework or codebase, and any
change to ALS, Icarus or the frozen SLIC evidence.

### What this recommendation does not establish

- It does not claim that SiR learns, retains or adapts. It claims the experiment is ready to be run.
- It does not claim the interaction will be positive. The mechanistic hypothesis (H2) predicts a
  supra-additive component because the Hebbian rule is multiplicative in pre- and postsynaptic activity;
  the null is preregistered and equally publishable.
- It does not claim Level 2, or any part of it. A positive result would establish a behavioural
  property of the integrated system on one task.
- It does not claim the ALS→Icarus direction is well-suited. That channel is coarse and its
  learning-leverage is unmeasured; the channel-leverage bound is designed to expose exactly that.

### The next step, and only this

Prepare the preregistration package and the authorization record for §13, and submit them for the
owner's review and grant. **Do not implement §11, do not run the calibration probe, and do not execute
any cell until that grant is recorded.**

---

**References (existing artefacts; no frozen evidence is duplicated here).** `HYBRID_ARCHITECTURE_REPORT.md`
§§20, 22–29 (adapter, E0, E1, E2, E2-A, E2-R, the interference findings) · `INTEGRATION_COMPATIBILITY_REGISTER.md`
(A1–A8, I1–I13, the M1 delivery verification) · `ALS_ICARUS_ADAPTER.md` (the five adapter questions, the
timing contract, the learning-ownership layers) · `OPTION_A_PLAN.md` (trial-granular integration, measured
costs, the four-arm discipline) · `E2_DESIGN.md` (the measured horizons, the signal-quality measurements, the
mandatory stateless control) · `artificial_cns/ALS_COGNITIVE_READINESS.md` (ALS capability inventory) ·
`fly-cognition/ICARUS_COGNITIVE_READINESS.md` (Icarus capability inventory, the negative reversal result, the
gaps) · `requirements/reference/ALS_activity_port.patch` and `requirements/reference/lif_stateful.py` (proven
but unadopted reference artefacts).
