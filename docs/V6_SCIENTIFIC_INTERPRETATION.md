# V6 scientific interpretation — what the result changes, and what it does not

Status: consolidated 2026-11-23, at the owner's direction, after the V6 execution of 2026-11-22.
Evidence of record: `results/m1_stage3_v6/execution/`, `docs/M1_STAGE3_V6_EXECUTION_REPORT.md`,
twelfth manifest `0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53`.

This document is an INTERPRETATION of a completed experiment. It changes no result, no
acceptance criterion and no frozen artefact.

## 1. The question V6 answered

Since the V5.1 work, one question had remained open: **does ALS read-back actually follow
the content of the state installed into it, or does it return the originally encoded answer
regardless of manipulation?** V6 answered it positively, within the tested configuration.

The decisive observation is the contrast between the two principal conditions, over eight
distinct codebook-cell replicates each:

- **Intact 8/8** — the read-back returned the originally encoded cell.
- **Shuffled 8/8** — after a donor state was installed, the read-back returned the DONOR's
  cell instead of the encoded one.

A read-back that ignored the installed state would have returned the encoded cell in the
shuffled arm too. It did not, in any of the eight replicates. The preregistered decision
rule's `demonstrated` branch (exact one-sided p = 6.77603615458712e-10 against the frozen
1/14 chance rate, Wilson 95% [0.6756, 1.0], both decision views agreeing) is therefore a
statement about content-sensitivity, not about response consistency.

Two supporting observations from the same records: the blanked arm, which still performs
read-back but against a blank state, returned NO_CONTENT in 8/8; and the no-ALS arm
returned NO_CONTENT in 8/8 even though the world's canonical cell was available in its
no-read-back field. The answers the read-back arms produced were therefore not simply the
world's answer restated.

## 2. Capability position after V6

| capability or claim | position |
|---|---|
| ALS maintains experimentally manipulable internal state | demonstrated in prior work |
| ALS read-back follows installed content | **demonstrated by V6** |
| ALS content can be distinguished from the original encoded information | **demonstrated in the tested configuration** |
| General-purpose persistent memory | not established |
| Memory generalization beyond the 14-cell codebook | not established |
| ALS memory is necessary for successful task completion | not established by this experiment |
| General reasoning and planning | not established |
| Level 2 — Unified Cognitive Prototype | not achieved |

**Content-sensitive read-back is not a general-purpose memory capability.** That
distinction stays explicit wherever this result is cited.

## 3. What it changes for substrate-participation claims

V6 is the first result in this programme in which an installed internal state was shown,
across a replicated arm family and under a preregistered rule, to determine what the
system's own read-back pathway returns. That is a **necessary precondition** for any later
claim that ALS content participates in integrated cognition: a component whose state cannot
be shown to alter what the system reads out could never support such a claim.

It is not yet participation in behaviour. V6's endpoints are read-back outcomes, not task
actions or task success. Three specific gaps remain, and they are gaps in evidence, not
details to be assumed away:

1. **Necessity.** The experiment does not show that the task fails without the ALS. The
   secondary endpoints were descriptive only and are not the claim.
2. **Behavioural use.** Nothing in V6 shows the read-back's value changing an action in a
   task, only what the read-back returned.
3. **Scope.** All evidence is inside one trained checkpoint and one frozen 14-cell
   codebook, at the preregistered delay and configuration.

Accordingly, V6 does not alter the standing programme positions: M1 remains NOT QUALIFIED
on its own criteria, SiR remains at Level 1 (Experimental Integration), and Level 2 remains
the destination rather than an achievement. V6 adds a positive mechanistic result to the
evidence base; it does not promote the system.

## 4. What this does not license

No re-execution to "improve" the result, no post-hoc re-analysis against new thresholds,
and no new validation cycle justified only by the outcome being favourable. The result is
part of the evidence base now. Equally, a future negative or inconclusive result elsewhere
must be treated the same way: as evidence about SiR, not as a prompt to rebuild the
instrument until it agrees.

## 5. Where the next evidence comes from

The open questions are now scientific rather than procedural. Two lines, in the owner's
chosen order:

1. **Cognitive capability evaluation** — whether the integrated system can use its
   mechanisms on unfamiliar problems, using ProofWriter and FOLIO from Ben Lipkin's LINC
   repository, with SiR-only, assisted and external-baseline conditions kept strictly
   separate (see `docs/REASONING_EVALUATION_LINC_RECONNAISSANCE.md`).
2. **Memory-scope follow-ups, only if they become the limiting factor** — larger or
   untrained codebook cells, longer delays, and behavioural use of the read-back in a task.
   These are new experiments requiring their own preregistrations, not extensions of V6.

The V6 result is the foundation these stand on, not a result to re-litigate.
