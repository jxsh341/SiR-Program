# SiR Hybrid — Prediction-Screen Framework

**Status:** PROPOSED — AWAITING REVIEW. This document implements nothing,
executes nothing, grants no execution authority, and modifies no
authorization record.
**Boundary:** engineering pre-simulation screening only. It rules
configurations out of simulation on structural evidence; it makes no
scientific prediction and never substitutes for the capacity gate, which
remains the sole binding authority at execution time.
**Relationship to other workstreams:** the stopped capacity run, its
records, and the branch `fix/icarus-backend-handoff` are untouched;
WP-GCD01 is untouched.

---

## 1. The measured motivation

Three compute burns in this programme's own record share one structure:
each was a **configuration defect discoverable from structure alone** —
without running a single trial.

1. **The capacity characterisation's first run (2026-12-24, MEASURED).**
   The gate accepted every bound identity, and all 3 executions of the
   first stage crashed in ~5 s each on `TypeError:
   FlySubstrate.__init__() got an unexpected keyword argument 'backend'`.
   3 of the single-use 21 executions were consumed; zero measurements
   were produced.
2. **The `stateless_substrate` control arm (commit `529d07d`, MEASURED).**
   Failed 8 times out of 8 at ~55 minutes of three-worker compute each
   (≈ 7.3 worker-hours), because `reset()` raises on any
   checkpoint-restored substrate — a lifecycle invariant the protocol
   violated structurally.
3. **The verifier's layout mismatch (same commit, MEASURED).** 103
   failures reported against 103 valid units — the identity parser
   returned the seed directory's name as the cell — and a membership
   defect that would have failed all 144 control units for the wrong
   reason. The verification instrument, not the science, produced the
   failures.

A prediction screen is the formal instrument that catches this class
**before** simulation: a declared set of structural checks over a
configuration manifest that returns one of three verdicts, with the
evidence that justifies it.

## 2. What the screen is, and is not

- It is a **pre-simulation filter over configuration manifests**. It never
  executes the substrate, never runs a trial, and never consumes an
  allowance.
- It is **not the gate**. The capacity gate remains the binding authority
  at execution time. The screen runs earlier, over structure, and its
  verdicts are advisory to the configuration's owner — they never
  authorize anything.
- It is **not a scientific prediction**. A screen PASS means "no
  structural objection was found", never "this configuration will work".

### The two asymmetries (the framework's core semantics)

- **A1 — Positive-evidence rule-out.** RULED-OUT requires positive,
  machine-checkable evidence derived from digest-bound inputs. Absence of
  a reason to rule out is never a rule-out. (This is the strict inverse of
  the R9.1 enforcement lesson: "nothing detected" is neither "verified"
  nor — here — "rejected".)
- **A2 — Unknown escalation.** UNKNOWN — an input that is missing or
  unverifiable — never silently degrades to PASS and never becomes
  RULED-OUT. It is recorded with the named missing input and must be
  resolved before the configuration is simulation-ready.

## 3. The seven checks

Each check states what it consumes, what it proves, the form of its
decisive evidence, and when it must return UNKNOWN.

### S1 — Identity and provenance

- **Consumes:** the manifest's bound digests and commits; the live files.
- **Proves:** the configuration names exactly what exists.
- **Decisive evidence:** any digest or revision mismatch, in the gate's
  own measured refusal form ("expected X, observed Y"). This check reuses
  the gate's existing machinery — it is the gate's identity verification
  run pre-simulation over the manifest's claims.
- **UNKNOWN:** never — this check is total.
- **Grounding:** every substrate identity and module digest in the
  capacity binding has been verified live at least once (MEASURED:
  14 substrate identities, 3 module digests, the binding record).

### S2 — Population manifest

- **Consumes:** the bound snapshot's population manifest (derived from the
  audited connectome data, digest-bound as an artifact) and the
  configuration's declared required populations and neurons.
- **Proves:** the required populations exist in the bound snapshot.
- **Decisive evidence:** measured absence from the audited manifest.
- **EXISTING RESULT:** run-007 is the GRN-seeded depth-2 closure and the
  only snapshot containing the cue, sugar and bitter populations **and**
  the MN9_L motor neuron — MEASURED: run-005 contains none of them. A
  configuration binding run-005 for cue-driven acquisition or MN9_L-readout
  work is RULED-OUT decisively, before any simulation.
- **UNKNOWN:** the manifest for a snapshot that has not been generated.
- **Minimal change required:** the population manifest currently lives in
  a source docstring; it must become a digest-bound, separately stored
  artifact (REQUESTED — a request on the snapshot's owning workstream, not
  an assumption).

### S3 — Connectivity reachability

- **Consumes:** the bound connectivity matrix and the configuration's
  declared pathways (source population → readout, with any declared hop
  or weight constraints).
- **Proves:** the declared pathway exists in the connectome.
- **Decisive evidence:** exact graph computation on the bound matrix — no
  directed path within the declared constraints, or zero in-synapses to
  the required target from the required source class. The run-007 matrix
  (MEASURED: 40,290 nodes) is the substrate; reachability is arithmetic,
  not estimate.
- **UNKNOWN:** never for a declared pathway. A configuration that declares
  no pathway constraint yields NOT-APPLICABLE for this check (recorded,
  not silently skipped).

### S4 — Interface compatibility

- **Consumes:** the public signatures of every module pair the
  configuration binds (the integration layer's call sites against the
  dependency API at the pinned revision).
- **Proves:** the configuration's code paths are call-compatible with the
  bound dependencies.
- **Decisive evidence:** a required parameter absent from the callee's
  signature at the bound revision. MEASURED FORM: the capacity stop's
  `TypeError … unexpected keyword argument 'backend'`, with
  `git log -S backend -- fly/api.py` empty across the fly repository's
  whole history at the pinned commit `0b912b6b`.
- **UNKNOWN:** a call site behind dynamic dispatch the static checker
  cannot resolve — the checker must name the unresolved call site rather
  than guess.

### S5 — Lifecycle invariants

- **Consumes:** the substrate's declared lifecycle contract and the
  configuration's protocol (what resets, restores or rebuilds what, in
  what order).
- **Proves:** the protocol never violates a declared invariant.
- **Decisive evidence:** a protocol step that provably violates a declared
  invariant. MEASURED FORM: `reset()` on a checkpoint-restored substrate
  with no captured pristine reference — the root cause of the 8 × ~55-min
  burn; the correction (capture the pristine matrix at construction) is
  the invariant's positive form.
- **UNKNOWN:** an invariant not yet declared. Declaring lifecycle
  invariants is the substrate owner's work — a REQUEST with status
  REQUESTED until delivered, never an assumption.
- **Minimal change required:** the lifecycle contract must be written down
  as a versioned, digest-bound declaration (currently implicit in code).

### S6 — Accounting feasibility

- **Consumes:** the execution plan, the allowance it runs under, and —
  when measured — the per-execution capacity numbers.
- **Proves:** the plan fits its envelope.
- **Decisive evidence:** pure arithmetic against the allowance (a plan
  totalling 24 executions under a 21-execution authority is RULED-OUT with
  no further evidence).
- **UNKNOWN:** the capacity half. **The per-execution throughput is not
  yet measured** — the characterisation that would measure it is stopped.
  Until a measured throughput exists, S6's capacity half returns UNKNOWN
  for every plan, and every number in a schedule built on it is ESTIMATED.
  This is the screen consuming the characterisation's outputs when they
  exist, and saying plainly that they do not exist yet.

### S7 — Verification-semantics alignment

- **Consumes:** the configuration's cell/arm layout and the verifier's
  declared arms and parse rules.
- **Proves:** the results the run produces will be verifiable as run.
- **Decisive evidence:** a cell or arm absent from the verifier's declared
  tuples, or a parser/layout mismatch. MEASURED FORMS: the compound cell
  `C3/shuffled_response` absent from the verifier's membership test (it
  would have asserted zero optimiser steps — the opposite of the arm's
  meaning, failing all 144 control units for the wrong reason); the
  identity parser returning the seed directory's name as the cell (103
  reported failures against 103 valid units).

## 4. Verdict semantics

| Verdict | Meaning | Required record content |
|---|---|---|
| RULED-OUT | At least one check returned decisive evidence | The check, the evidence citation (input digests + the exact machine-checkable fact), and the monotonicity argument: why no other aspect of the configuration could resurrect it |
| PASS | Every applicable check ran and found no decisive objection | Per-check results with their input digests. **Not a prediction of success; structural clearance only** |
| UNKNOWN | At least one check could not evaluate | Every missing or unverifiable input, named. Resolved before the configuration is simulation-ready |
| NOT-APPLICABLE | A check's subject is absent by declared design | The declaration that makes it inapplicable |

The verdict record is append-only evidence and persists the digests of
every input it consumed, so any verdict can be re-derived later. (The
WP4-G1 loss — raw n=8 JSONs unrecoverable after deletion — is the
cautionary standard: a verdict whose inputs were not persisted is a
verdict that cannot be audited.)

## 5. Inputs and outputs — the contract

**Input: the configuration manifest**, containing resolved digest bindings
for: the substrate snapshot and its population manifest; the connectivity
matrix; every code module revision the run will execute; the lifecycle
contract version; the execution plan (executions per worker level); the
allowance reference; the verifier version; and the declared pathways and
invariants. Unresolved bindings carry `null` plus a status and a reason —
never a plausible-looking digest that was not computed.

**Output: the verdict record**, containing: the overall verdict; the
per-check results (verdict, evidence citation, consumed-input digests,
checker version); the screen's own version and the manifest digest; and
for RULED-OUT the monotonicity argument. The record is the artifact of
record; the screen's decision is never delivered as prose alone.

## 6. Worked example — retrospective, on existing results

Apply the screen to the stopped capacity run's configuration as it stood
at commit `02f3659`:

| Check | Verdict | Evidence |
|---|---|---|
| S1 identity | PASS | The gate verified every bound identity live (MEASURED: `the_valid = True`; the binding `7cb588c5…`; 14 substrate identities; 3 module digests) |
| S2 population manifest | PASS | run-007 carries the cue, sugar and bitter populations and MN9_L (MEASURED, audited manifest) |
| S3 reachability | PASS | The declared cue populations come from the audited M1 `LOCATION_CUES` mapping; the substrate constructs from the real snapshot (MEASURED: 40,290 nodes) |
| S4 interface | **RULED-OUT** | `icarus_real.py:749` calls `from_snapshot(snap, backend=backend)`; the fly API at the bound commit `0b912b6b` has no `backend` parameter (`git log -S backend` empty across history; `from_snapshot` forwards `**kw` into `__init__`, which rejects it). **Monotonicity:** the crash is in substrate construction, upstream of every trial — no choice of seeds, worker counts or thresholds can avoid it |
| S5 lifecycle | PASS | The capacity protocol builds a fresh substrate per execution; it never resets a checkpoint-restored substrate |
| S6 accounting | UNKNOWN | The allowance half passes (21 = 3+6+12, arithmetic); the capacity half is UNKNOWN — per-execution throughput is unmeasured (the characterisation exists to measure it and is stopped) |
| S7 verification | PASS | The capacity verifier's identity contract matches the plan's execution-id scheme (`01-000…`) |

**Overall verdict: RULED-OUT at S4.** Applied before launch, the screen
would have stopped this configuration at zero simulation cost — before the
3 executions were spent — and the record would have named the exact
call-site/signature pair to repair.

**Honesty note, stated in the same breath:** the S4 check class exists
*because* of this failure — this worked example demonstrates the verdict
form and the decisiveness standard retrospectively, not that a deployed
screen would have existed. The honest valuation of the screen's worth is
the validation plan's replay (§7 V1–V3), not this example.

## 7. Validation plan — does the screen save compute without rejecting viable configurations?

**V1 — Retrospective replay on real outcomes (the false-rejection test).**
Run the screen, unmodified, against every configuration that historically
produced valid results — the SiR-ICE configuration that produced 137 real
units with 0 verifier failures is the anchor case — plus every other
recoverable historical configuration. Acceptance: **zero RULED-OUT
verdicts on known-viable configurations.** Any RULED-OUT on a
known-viable configuration is a screen defect and blocks adoption.

**V2 — Retrospective detection on real burns (the true-positive test).**
Reconstruct the manifests of the three measured burns — the backend drift,
the stateless-substrate reset defect, the verifier layout mismatch — and
require RULED-OUT with a decisive citation for each. Acceptance: 3/3
detected, each by the check class named in §3.

**V3 — Mutation testing (the discriminator discipline).** For each check,
take a known-viable configuration and mutate exactly the aspect that check
governs: bind run-005 instead of run-007 (S2); pass a kwarg the bound API
lacks (S4); drop the pristine capture before a reset (S5); inflate the
plan to 24 executions (S6); remove a compound arm from the verifier's
tuples (S7). Acceptance: each mutation flips the verdict to RULED-OUT with
the correct citation, and the un-mutated configuration is PASS. A check
that cannot discriminate its own aspect is not admitted to the screen.

**V4 — The savings accounting.** Savings = the compute not spent on
RULED-OUT configurations (MEASURED historical units: the ~55 min/arm
three-worker burn; the 3 crashed capacity executions) minus the screen's
own measured cost per screening. The only potentially expensive check is
S3's reachability over the 40,290-node matrix; the validation must MEASURE
it, and the preregistered bound is: S3's measured cost must stay below 1%
of one arm's worker-time, else the cost model changes and this document's
savings claim is void. Every number in the final accounting is labelled
MEASURED or ESTIMATED.

**V5 — UNKNOWN-rate governance (preregistered here, before any run).** The
screen's UNKNOWN rate is itself a metric. Acceptance bound: if any single
check returns UNKNOWN for more than 20% of the validation corpus, the
screen's inputs are under-specified — repair the screen's input contracts
before trusting its PASSes. A high UNKNOWN rate is a defect of the screen,
never a licence to simulate blind.

**Overall acceptance (preregistered):** the screen is admitted to the
toolchain only if V1 shows zero false rejections, V2 detects 3/3 burns
with decisive citations, V3 shows every check discriminates, and V4 shows
positive net savings on the historical corpus under the measured cost
model. Failure of any acceptance condition returns the screen to design —
it does not soften the bound.

## 8. What this document does not establish

- It implements nothing: every check is specified, none is built, and no
  checker code exists in this commit.
- It grants no execution authority and modifies no authorization record;
  the capacity gate remains the sole binding authority at execution time.
- It establishes no scientific result: a screen PASS is structural
  clearance only, and S6's capacity half is UNKNOWN until a characterised
  throughput exists.
- It does not touch the stopped run, its records, `fix/icarus-backend-
  handoff`, or WP-GCD01.

## 9. Recommendation

**READY WITH MINIMAL CHANGES.** The seven checks are specified; the
decisive-evidence forms for four of them (S2, S4, S5, S7) are already
measured from real burns; S1 reuses the gate's existing, live-verified
machinery; the evidence sources for S2 and S3 (the audited manifest, the
bound 40,290-node matrix) exist. The minimal changes — listed, not
implemented — are:

1. Implement the seven checkers and the verdict-record format as the
   screen's engine (a future, separately authorized implementation phase).
2. Produce the population manifest as a durable, digest-bound artifact
   (S2) — REQUESTED from the snapshot-owning workstream.
3. Write the lifecycle contract as a versioned, digest-bound declaration
   (S5) — REQUESTED from the substrate-owning workstream.
4. Measure the per-execution throughput by completing the capacity
   characterisation (S6) — the stopped run's own successor decision.

Each change is indispensable to its check; none is implemented by this
document; and the acceptance conditions of §7 are preregistered now,
before any screen run, so the screen's own admission is held to the same
standard it applies to configurations.
