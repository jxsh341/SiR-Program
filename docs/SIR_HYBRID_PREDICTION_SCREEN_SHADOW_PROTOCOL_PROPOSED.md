# SiR Hybrid — Prediction-Screen Shadow Evaluation Protocol

**Status:** PROPOSED — AWAITING THE OWNER's DECISION. This protocol
authorizes no integration, no grant, and no workload. The screen runs in
**shadow**: advisory only, never a gate, never a condition of any
authority. The stopped NEXT-1 run, its grant and ledger,
`fix/icarus-backend-handoff`, and WP-GCD01 are untouched.

**Position in the four-stage proposal (`19af7d4`):** this protocol is
stage 1½ — after the prototype's acceptance as evidence, before stage 2
(requiring verdict records with execution requests). Its purpose is to
convert the retrospective V1–V5 result into **prospective** measurements:
predictions frozen before outcomes, false rejections counted when they
actually happen, and net worker-time savings computed from two measured
sides.

---

## 1. P1 — Freezing each prediction before the outcome is known

1. **The manifest is written and digest-bound first.** Every binding is
   resolved (a computed digest, never a plausible one; `null` + status +
   reason where genuinely unresolved). The manifest's own digest is
   computed.
2. **The screen runs once; the verdict record is written.** The record
   binds: the screen's version, the manifest's digest, the per-check
   verdicts with their evidence citations and consumed digests, and — for
   RULED-OUT — the monotonicity argument.
3. **The freeze commit** contains the manifest, the verdict record, and a
   one-line prediction statement, committed to `next/next1-r3` **before
   the configuration's execution begins**. Ordering is provable: the
   freeze commit precedes the run's ledger entries and any authority
   consumption the run records.
4. **Freeze integrity (inherited, unchanged):** the freeze never binds a
   digest of itself; the manifest binds the commits that last touch the
   bound files, never HEAD-at-build-time; two consecutive freezes of the
   same manifest produce identical bytes (convergence asserted); a frozen
   verdict is never edited — a defect is corrected by a NAMED CORRECTION
   RECORD that preserves the original.
5. **Version discipline:** every record carries the screen's version. If
   the engine changes mid-evaluation, the new version opens its own
   statistic — versions are never mixed in one rate or one savings sum.
6. **The S5 provisional rule (explicit, as directed).** The lifecycle
   contract is PROTOTYPE-DECLARED; until the substrate owner declares it:
   - S5 returns its verdict flagged `the_provisional: true`;
   - **a RULED-OUT whose ONLY decisive check is S5 is recorded as
     UNKNOWN(PROVISIONAL-INVARIANT)** — escalated to the substrate owner,
     never counted as a confirmed rejection, never counted in the savings
     numerator;
   - S5 may corroborate a rejection grounded in another check, and is
     then reported as corroborating-provisional.

## 2. P2 — Measuring false rejections and the UNKNOWN rate

**The denominators are the protocol's honesty.** Every screened
configuration is classified by what actually happened:

| Screen verdict | The configuration proceeds (under its OWN existing authority) | Counted as |
|---|---|---|
| RULED-OUT | and fails for the cited structural reason | **Confirmed rejection** → the savings numerator |
| RULED-OUT | and fails for a DIFFERENT reason | Partial confirmation — reported per-event, never summed |
| RULED-OUT | and produces its intended outcome | **False rejection** (prospective V1 event) — the most damaging outcome; the firing check is re-examined and reported as a criterion-relevant incident |
| PASS | produces its intended outcome | True negative |
| PASS | fails for a reason a declared check covers | **Missed rejection** — the screen's false PASS; reported per-event, informing coverage, not bounding admission in the shadow phase |
| UNKNOWN | — | The missing input is named; on supply, the screen re-runs and BOTH records are kept |

**The rates, defined:**

- **Prospective false-rejection rate** = RULED-OUT-but-succeeded ÷ all
  RULED-OUT-that-proceeded. Admission requires **zero** (V1, unchanged).
- **UNKNOWN rate per check** = UNKNOWN ÷ all screened configurations for
  that check. Bound: **20% per check, unchanged from `a1f40e8`** — except
  that UNKNOWN(PROVISIONAL-INVARIANT) events are ledgered under S5's
  provisional column and reported separately, not silently merged.
- **Missed-rejection rate** = PASS-but-structurally-failed ÷ all
  PASS-that-proceeded. Reported, not bounded, in the shadow phase — it
  measures the checks' coverage and feeds the next design revision.
- Each evaluation report states its denominators outright: N screened,
  N proceeded, N ruled-out-and-proceeded, N passed-and-proceeded, N with
  observable outcomes. A configuration with no observable outcome (never
  run, or run under an unverifiable regime) contributes to no rate except
  the UNKNOWN ledger.

## 3. P3 — Calculating net worker-time savings

Both sides MEASURED, or the net is not claimed:

- **Confirmed avoided worker-time** = for each confirmed rejection, the
  worker-time the run actually consumed before failing for the cited
  reason, read from the run's own durable records (the reserve/commit
  ledger, the run report's wall-clock fields). A rejection confirmed at
  construction time (before any worker starts — the B1 form) avoids the
  full planned worker-time, which is then **ESTIMATED** (plan × measured
  per-execution time when available) and labelled so.
- **Avoided-by-decision** = RULED-OUT configurations the owner declines
  to run. Reported separately, always **ESTIMATED**, never mixed into the
  measured net.
- **The screen's own cost (MEASURED)** = the per-screening wall-clock
  (as in V4) summed over all screenings in the window, plus the freeze
  overhead (one commit per prediction).
- **Net measured savings = Σ confirmed avoided − screen total cost.**
  Until the first confirmed save exists, the report says **"no measured
  net savings yet"** — the phrase is part of the protocol, per the
  standing rule that no net claim is made without measured cost on both
  sides.
- The 8 × ~55-min stateless burn and the 3-execution capacity stop are
  RETROSPECTIVE evidence and never enter a prospective net.

## 4. P4 — What the shadow must show before stage 2

Stage 2 (verdict records accompany execution requests) is proposed only
after the shadow phase shows, on configurations with observable outcomes:

1. **Zero prospective false rejections**;
2. **Every check's UNKNOWN rate within the 20% bound** (provisional-S5
   events ledgered separately);
3. **At least one confirmed rejection** whose avoidance is measured;
4. **No criterion-relevant incident** (a frozen verdict altered, a screen
   version mixed into a statistic, a rate computed without its
   denominator stated).

The minimum corpus size for the admission decision is an **open
decision** (§6): the recommendation is three configurations with
observable outcomes including at least one RULED-OUT-and-proceeded and at
least one PASS-and-proceeded, because a shadow evaluated only on
passing runs cannot measure the savings side at all.

## 5. The accounting reconciliation — the two counts, stated

- **V3's six mutations cover S1–S6** (S1 fabricated digest; S2 the
  run-005 substitution; S3 the pathway declared on run-005; S4 the
  backend kwarg on the viable tree; S5 the injected reset-after-restore;
  S6 the 24-vs-21 arithmetic). **S7 has no constructed mutation**: its
  discrimination was demonstrated historically — B3's pre-fix verifier IS
  the defective artifact, so the discriminator exists in the record
  rather than in a constructed test. The gap is named; before stage 2 the
  replay adds the dedicated S7 mutation (remove an arm from the
  verifier's declared contract at a post-fix revision) so all seven
  checks carry constructed discriminators.
- **V5's 28 evaluated cells = 4 configurations × 7 checks** —
  V-ICE137, B1, B2, B3 — every cell producing a verdict (PASS, RULED-OUT,
  or NOT-APPLICABLE), with **zero UNKNOWN cells**. Per configuration the
  NOT-APPLICABLE cells were: B1 (S7 — no control arms declared), B2 (S4 —
  no construction chain; S7 — no control arms), B3 (S4 — no construction
  chain). No cell was skipped or uncounted.

## 6. Open decisions

1. **The minimum shadow corpus size** for the stage-2 admission decision
   (recommendation: three observable-outcome configurations, mixed as
   above; the cost of each observed configuration belongs to whichever
   already-existing authority carries it — the shadow adds none).
2. **Who the substrate owner is for the lifecycle declaration** (the
   REQUEST's addressee), and the declaration's format — until delivered,
   S5 remains provisional exactly as specified.

## 7. Governance

The shadow phase changes no code (the engine exists at `19af7d4`), issues
no grant, runs no workload, and gates nothing. A configuration's own
existing authority remains the only permission it needs; the shadow's
verdict records are evidence, and the freeze commits are their ordering
proof. WP-GCD01, the stopped run, its grant and ledger, and the fix
branch are untouched.
