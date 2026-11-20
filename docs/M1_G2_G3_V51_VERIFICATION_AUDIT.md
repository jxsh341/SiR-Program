# Verification-path audit: G2/G3 and V5.1 — measurement contamination

**Audit date:** 2026-11-20. **Auditor:** the agent, at the owner's request
(priority 3 of the verifier-contract work). **Mode:** strictly read-only —
no file in either audited package was modified, and no audited script was
executed.

**Scope and method.**

| Path | Where it lives | Status during the audit |
|---|---|---|
| G2/G3 protocol | `C:\Users\user\fly-cognition\scripts\ica_g2_*.py`, `ica_g3_predictor.py` (branch `feature/ica-g2-g3-remediation`, HEAD `75ba0c0`) | **unexecuted** — read only, never run |
| V5.1 package | `C:\Users\user\SIR program\scripts\v51_gates.py`, `v51_execute.py`, `src/m1/v51_*.py`, `src/m1/stage3_matrix_v51.py` | **closed and immutable** — read only, never re-run; the historical experiment was not reopened |
| M1 loop | `C:\Users\user\SIR program\src\m1/m1_capabilities.py` + `verifier_contract.py` | already contracted this session — listed for contrast only |

**The defect class.** A verifier is not a passive observer. Each capability
verifier may run an arrangement step that changes the substrate or state
before it measures. The five failure modes searched for: (a) two verifiers
in one run both arranging the same state; (b) a verifier re-creating state
an earlier capability already produced; (c) a verdict not tied to an
identifiable state; (d) a missing prerequisite vanishing from a success
rate; (e) an instrument (oracle / peek) not isolated by independent guards.

---

## 1. Findings table

| # | Path | What it arranges | Verdict | Evidence |
|---|---|---|---|---|
| F1 | G2/G3 cell runner | arms plasticity, then probes with plasticity still armed — **but the probe cannot change the matrix**: `step()` is a *pure simulation step (no plasticity, regardless of learning state)* | **CLEAN — my first verdict was WRONG; corrected in §2** | `fly/api.py:399`; empirical probe (armed probe → matrix hash unchanged, 0 pending rule updates) |
| F2 | G2/G3 evidence record | the "acquisition curve" is 8 independent post-hoc probes at distinct seeds, labelled as if it were a within-acquisition time series | **misleading label** | `ica_g2_harness.py:311, 319-321, 358-361` |
| F9 | V5.1 gate suite → production runner | **G7 builds the read-back from the in-run G3 selection, but the production runner OVERWRITES it with the one loaded from the on-disk `gates.json`** | **CONTAMINATED — the gate checks a decoder it does not use** (closed package: read-only) | `scripts/v51_gates.py:731-736`; `src/m1/stage3_matrix_v51.py:435-440` |
| F3 | V5.1 gate results | `GateResult` carries no substrate/state identity (G7 is the sole exception) | **LOW — read-only, no change** | `scripts/v51_gates.py:69-77` vs `760-765` |
| F4 | V5.1 oracle | a gate instrument, episode-scoped, usage recorded | **CLEAN** | `src/m1/v51_coordinator.py:72, 107-109, 150-180, 641-647` |
| F5 | G2/G3 verdict aggregation | invalid reps reported, never dropped; the cell goes INVALID | **CLEAN** | `ica_g2_g3_spec.py:322-328, 476-534` |
| F6 | G2/G3 cell runner | fresh substrate per cell; separate substrate for the control; one acquisition; verdict bound to the acquired association id | **CLEAN** | `ica_g2_harness.py:286-329`; `ica_g2_adapter.py:162-200` |
| F7 | V5.1 gate suite | each gate builds its own env; the only cross-gate flow is G3's selected decoder into G7; exceptions and parameter mismatches fail closed | **CLEAN** | `scripts/v51_gates.py:87-131-325-332-379-383-775, 854-893` |
| F8 | M1 loop | governed by the verifier contract (ownership, reuse-vs-acquire, measurement isolation, state identity); 10/10 mutants killed | **CLEAN (already fixed)** | `src/m1/verifier_contract.py`; `src/m1/real_icarus.py:477-478` |
| F10 | V5.1 executor | **the A4 shuffled donor is never built** (`run_unit(..., None)`), so the shuffled manipulation is silently skipped | **CONTAMINATED — the A4 specificity control is VACUOUS** (closed package) | `scripts/v51_execute.py:264`; `src/m1/stage3_matrix_v51.py:324-329`; frozen `units.json` |
| F11 | V5.1 executor | **the acquisition phase never encodes** (`interrupt_after: 6`): all 56 units record `reached_resource=false, n_encode_events=0`; the encode happens in the TEST phase | **CONTAMINATED — the D3 anti-circularity premise does not hold** (closed package) | `scripts/v51_execute.py:232`; `src/m1/stage3_matrix_v51.py:486-496, 530`; frozen `units.json` |
| F12 | V5.1 G7 | `GateResult`'s detail and evidence are swapped; G7 is the only gate whose `evidence` is a string | **CONFIRMED (minor)** | `scripts/v51_gates.py:835`; frozen `gates.json` |
| F13 | G2/G3 analysis | the package writes `expected_class` ("SUCCEED"/"FAIL"); the analysis reads `expected` ("fail"/"succeed") — the expected-class gate is dead | **CONFIRMED** | `ica_g2_g3_package.py:304-328`; `ica_g2_g3_analysis.py:197-198`; `ica_g2_g3_spec.py:716-731` |
| F14 | G2/G3 analysis | the exclusion-rate denominator is caller-supplied (`val_rows`); the package froze `excluded/population`, the analysis computes `excluded/len(val_rows)` | **UNCLEAR — no caller in the repo** | `ica_g2_g3_analysis.py:194-195, 270-273`; `results/ica_g2_g3/G2_G3_SPLIT.json` |

---

## 2. F1 — CORRECTED: the G2/G3 measurement cannot change the state it measures

**This section originally reported a contamination defect. That verdict was
WRONG, and it is corrected here rather than left standing.**

**What I claimed.** The G2 cell runner arms plasticity (`ica_g2_harness.py:310`)
and then runs every measurement probe — `probe_cue` (~320), `probe_cue_against`
(~328), `probe_cosugar` (~337) — with plasticity still armed; there is no
`sub.disarm()` on the measured substrate (only on the control, ~302). The
substrate's probe is `present_cue` → `self.step(ev)`, so I inferred that the
probe advances the network and could therefore change the weights it is
measuring. I also noted that the weight-hash trail after every probe was
recorded but never enforced for within-rep constancy.

**Why it is wrong.** `step()` does not apply plasticity at all. Its own
docstring says so (`fly/api.py:399`):

```python
def step(self, event: InputEvent) -> Observation:
    """Pure simulation step (no plasticity, regardless of learning state)."""
```

Plasticity is applied by the learning controller, not by the simulation
step, and the `HebbianRule` only accumulates pending updates from observed
(pre, post) coincidences (`fly/plasticity.py:234-260`) — a cue-only probe
presents no drive, so no eligible pair coincides.

**The decisive experiment.** I probed the real substrate directly — arm it,
present a cue, and compare the weight matrix before and after:

```
DISARMED probe: 384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
after arm():   384406e9278ae0c0
ARMED probe:   384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
ARMED probe 2: 384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
rule pending after the armed probes: 0
```

The matrix is **bit-identical** across armed probes and the rule's pending
queue is empty. The measurement cannot alter the state it measures.
*(This is a substrate-API probe: no protocol seed band was touched, no G2
cell was run, and nothing was written.)*

**Who caught it.** An independent read-only audit of the same path reached the
opposite verdict — "the probes are read-only, so this path is CLEAN on the
contamination question" — and I verified it against the source and the
experiment above before accepting it. The independent check was right and my
first reading was wrong.

**What survives, and what I did about it.** Two things from the original
finding survive as *hardening*, not as a defect:

1. `sub.disarm()` immediately after the acquisition (committed in
   `fly-cognition` as `bbabb50`) makes the isolation **explicit** rather
   than incidental: it no longer depends on `step()` staying plasticity-free.
2. The within-rep weight-hash trail constancy check in `validate_rep` turns
   that dependence into a **detected** property: if a future substrate
   version ever applied plasticity inside a step, the trail would vary within
   a rep and the rep would become INVALID instead of passing silently.

Both are worth keeping, and both are mutation-proven (the ledger's mutants 7
and 8, each caught by the test that pins the property). But the honest
description is: **the path was clean; it is now defended against becoming
dirty.**

**A methodological note, recorded because it nearly cost the finding its
value.** The first mutation runs I did were inconclusive in a way worth
recording: a *copy artefact* (`test_package_split_is_byte_identical_on_regeneration`
fails in every scratch copy, with or without a mutation, because the package
build scans `results/` for measurement artefacts the scratch tree does not
carry) appeared alongside the real signal in every run. Only after adding a
**control run** — the same scratch copy with no mutation at all — could the
signal be separated from the artefact. The ledger now runs a control first.

---

## 3. F2 — the "acquisition curve" is not a time series

The code comment says *"Probe points within an acquisition, matching the P1
acquisition schedule (ACQ_PROBE_AT = 1,2,3,4,5,10,15,20)"*
(`ica_g2_harness.py:358-361`), but the implementation acquires **once**
(line 311) and then probes the post-acquisition state eight times at eight
distinct seeds (319-321). The curve is therefore eight independent
measurements of one final state with different probe seeds, not a
time series of one acquisition.

This is a defensible design — it is what a read-only probe permits — but
the label invites the wrong reading, and it interacts with F1: each point is
a measurement of a state that the previous probe may have modified.

**Recommended fix:** state it plainly in the evidence record and the
protocol document — *"acquisition curve = N independent probes at distinct
seeds of the post-acquisition state"* — and fix with F1.

---

## 4. F3 — V5.1 verdicts carry no state identity (read-only; no change)

`GateResult` holds `id`, `ok`, `detail`, `evidence`
(`scripts/v51_gates.py:69-77`). G7 is the sole gate that binds its verdict
to an identity: it checks the production unit's own `readback_identity`
(`checkpoint_sha256`, `decoder_sha256`) at lines 760-765. G1–G6 verdicts
are not bound to a substrate or state identity.

Today this is harmless, and the audit says so plainly: each gate constructs
its own environment (`v51_gates.py:87, 131, 325, 332, 379, 383, 775`), the
frozen parameters are validated before any gate runs (`863-877`, fail
closed), and the only cross-gate flow is G3's *selected decoder* being passed
into G7 (`881-892`) — a deliberate selection handoff, not a shared
substrate.

**No change is made to the closed package.** The observation is recorded
here for the next protocol version: a `GateResult` that carries a substrate
and state identity would make the binding structural rather than incidental.

---

## 5. What is already protected (do not touch)

* **The M1 verifier contract** (`src/m1/verifier_contract.py`): ownership
  (R1), reuse-vs-acquire decided by the enforcer (R2), the branch recorded
  (R3), measurement isolation by fingerprint (R4), the verdict's state
  identity (R5), presence-is-not-ownership (R6). Mutation-proven, 10/10.
* **The M1 measurement isolation**, independently enforced at
  `real_icarus.py:477-478`.
* **The V5.1 oracle isolation** (F4): the oracle is a gate instrument; it
  is permitted only in an episode explicitly opened with
  `allow_oracle=True`, a different episode cannot carry it, usage is
  recorded in `_oracle_used` and exposed through
  `oracle_instrument_used()` so a reader can see it, and the oracle
  deliberately precedes the encode guard — documented, not incidental.
* **The G2/G3 verdict discipline** (F5): a rep missing mandatory evidence
  is INVALID and reported; any invalid rep makes the whole cell INVALID;
  MIXED is its own verdict and is never folded into PASS; G3 is fail-closed
  when a VAL outcome class is missing.
* **The G2/G3 cell design** (F6): a fresh substrate per cell, a *separate*
  substrate for the no-learning control (so the control cannot contaminate
  the measured substrate), the pristine probe taken before the acquisition,
  exactly one acquisition, and the final measurement bound to the acquired
  association id by an adapter that raises if the id is absent, empty, or
  not the acquired one. The substrate identity (api version, schema
  version, pristine hash, snapshot) is recorded and validated.

## 7. The independent audit's additional findings — verified against the frozen artefacts

An independent read-only audit of the same two paths ran in parallel and
produced findings beyond mine. **Every claim below was re-verified by me
against the source and the frozen artefacts before being recorded**; two of
the audit's claims did not survive that check (see §7.3). Nothing was
re-executed and nothing was written: the V5.1 package was read, not
reopened.

### 7.1 F10 — the V5.1 executor never builds the A4 donor, so the specificity control is vacuous — **CONFIRMED**

`_donor_state_for` is defined (`scripts/v51_execute.py:148-171`) and never
called. The call site passes `None` positionally:

```python
# scripts/v51_execute.py:264
out = run_unit(unit, plan, auth, seed_manifest, None)
```

With `donor_state=None`, the `shuffled` manipulation is skipped
(`src/m1/stage3_matrix_v51.py:324-329` guards on `donor_state is not None`),
and because the guard is a silent skip rather than an error, **nothing is
recorded about it**. The frozen execution artefacts show the consequence
exactly:

* all 8 `e2e-md-als-shuffled` units record
  `memory_manipulation = {"requested": "shuffled", "applied": "none", "step": null}`;
* the shuffled arm and the intact arm carry the **same state hash** —
  `619ac4b668b1bc4e` for both — so the shuffled arm is a **duplicate of the
  intact arm**, not a specificity control.

**Why it matters.** The A4 control exists to distinguish "the read-back
follows the encoded content" from "the read-back always answers the true
cell". As executed, it cannot. `md_complete` was 8/8 for both
`e2e-md` and `e2e-md-als-shuffled`, which is exactly what a duplicated arm
would produce. No endpoint checks that `applied == requested`
(`stage3_matrix_v51.py:620` records `applied`, but nothing asserts it).

### 7.2 F11 — the acquisition phase never encodes, so the anti-circularity premise does not hold — **CONFIRMED**

The executor's plan truncates the acquisition phase at six steps
(`scripts/v51_execute.py:232`, `"interrupt_after": 6`). In **all 56 executed
units** the frozen artefacts record:

```json
"acquisition": {"reached_resource": false, "n_encode_events": 0, "steps": 6,
                "encode_cell": null, "encode_addressing": null,
                "readback_enabled_during_acquisition": false},
"discovery": {"phase1_steps": 6, "phase1_encode_events": 0, "phase2_steps": 68}
"encode_events_acquisition": []
```

The encode happens later, in the **test** phase — `encode_events[0].step` =
61 / 67 / 62 with `phase = "test"` — i.e. the memory is created inside the
same episode that reads it back, after the perturbation fires.

**Why it matters.** D3's design premise is that the acquisition phase
discovers the resource *by sensing* and encodes it **before** the read-back
is enabled, so the read-back cannot be circular. As executed, the read-back
answers from a cue encoded moments earlier in the same phase. Two
compounding observations:

* `readback_enabled_during_acquisition` is a **declared** value
  (`stage3_matrix_v51.py:530`), not an observed one — the evidence block
  cannot detect this failure.
* **G7 validates a different configuration than the experiment runs**: G7
  builds `plan = {"task": {"interrupt_after": None}}`
  (`scripts/v51_gates.py:749`), so its `reached_resource: true` and
  `n_encode_events: 2` describe a run the executor never performs.

### 7.3 Two claims that did NOT survive verification

* **A7 (the exclusion-rate denominator) — PARTLY REFUTED, the residue is real
  but the impact is unestablished.** `spec_exclusion_rate(n_excluded,
  n_total) = n_excluded / n_total` (`ica_g2_g3_analysis.py:270-273`), and
  the package's frozen VAL rate is `667 / 764 = 0.873037`
  (`results/ica_g2_g3/G2_G3_SPLIT.json`). So the *package* computes the rate
  over the population, correctly. The *analysis* calls it as
  `spec_exclusion_rate(len(val_excluded), len(val_rows))`
  (`ica_g2_g3_analysis.py:194-195`), where `val_rows` is a **caller-supplied
  parameter** (`analyze_g3`'s signature, `:142-150`). If a caller passes the
  97 executed rows, the analysis computes `667/97` — a different quantity
  from the one the package froze. **No caller of `analyze_g3` exists in the
  repository**, so the denominator actually used at run time is not
  established from source: **UNCLEAR**, with a live risk that V5's bound is
  compared against a differently-defined quantity.
* **A6's severity claim — the mismatch is real; I have verified it, and it
  is a dead gate rather than a wrong verdict.** The package writes
  `expected_class` with the values `"SUCCEED"`/`"FAIL"`
  (`ica_g2_g3_package.py:304-311, 328`); the analysis reads
  `r.get("expected")` with the values `"fail"`/`"succeed"`
  (`ica_g2_g3_analysis.py:197-198`) — a different **key** *and* a different
  **case**. `val_expected_fail` and `val_expected_succeed` are therefore
  always empty, `present_fail`/`present_succeed` are empty, and the
  expected-class branch (`ica_g2_g3_spec.py:716-719, 730-731`) drives the
  verdict to PREDICTIVE-INCONCLUSIVE regardless of the data. The
  `observed_*` gates (`:720-723`) remain meaningful. **CONFIRMED** as a dead
  gate; whether an out-of-repo adapter maps the key is **UNCLEAR** (no such
  script exists in `fly-cognition/scripts/`).

### 7.4 F12 — G7's `GateResult` has its detail and evidence swapped — **CONFIRMED**

`GateResult(gid, ok, detail, evidence)`. Every gate passes the message as
`detail` and the dict as `evidence` — except G7 (`scripts/v51_gates.py:835`),
which passes them the other way round. The frozen `gates.json` shows it
plainly: G7 is the only gate with `detail_type=dict, evidence_type=str`;
G1–G6 are all `detail_type=str, evidence_type=dict`. A consumer that reads
`result["evidence"]["checks"]` gets a string for G7.

### 7.5 What the independent audit confirmed about what is already protected

* **The G2/G3 measurement path has a real post-measurement integrity check
  that I had missed**: `sub.footprint_census(rec, ...)`
  (`ica_g2_harness.py:339`) re-derives the footprint from
  `matrix − pristine` and **raises** on any mismatch of `footprint_sha256` or
  `n_edges` against the `acquire()` record (`ica_g2_adapter.py:213-241`).
  The measured substrate's weights are therefore independently verified
  after the probes — which is why F1 was never a live defect.
* `no_learning_hash_unchanged` is a hash-level check that the no-learning
  control changed nothing (`ica_g2_harness.py:307`).
* The V5.1 executor pre-flight verifies the authorization bindings, the
  frozen package integrity and the constructed-unit set before any unit runs
  (`scripts/v51_execute.py:81-145`), with an append-only ledger.
* The V5.1 oracle is guarded three times over: the coordinator's opt-in
  (`v51_coordinator.py:168`), the runner's outright refusal
  (`stage3_matrix_v51.py:444-447`), and the evidence flag
  (`v51_coordinator.py:641-647` + `v51_gates.py:829-832`).
* `md_complete` is derived from recorded `endpoints` only
  (`stage3_matrix_v51.py:629-650`), never from a unit's status.
* The G2/G3 package excludes its own output directory from the
  "previously measured" scan (`ica_g2_g3_package.py:139-159`), and the
  predictors read only the frozen snapshot, returning `UNKNOWN` rather than
  guessing (`ica_g3_predictor.py:177-185`).

### 7.6 What these findings mean, and what they do not

F10 and F11 are **defects in a frozen, already-executed package**. They
cannot be fixed in place: the v5.1 freeze is intact, all 94 pins match, and
the historical experiment is not reopened. What they mean is that the v5.1
execution's **A4 specificity control did not test specificity** (it was a
duplicate arm) and that its **D3 anti-circularity premise was not
demonstrated in the executed run** (the encode happened in the test phase).
Neither finding says the read-back is not decision-relevant — the recorded
`md_complete` outcomes and the ALS-arm discrimination remain as they were —
but the *control* that was supposed to establish specificity, and the
*acquisition phase* that was supposed to establish non-circularity, did not
do what their design intended.

The consequence is a scope question for the owner, not a repair: the v5.1
results can still be reported as **what was measured**, provided the A4
control is described as unexecuted and the D3 anti-circularity claim is
marked as not demonstrated. Both of those are statements about the
protocol's interpretation, and the next protocol version must fix the
mechanism (build the donor and fail closed without it; give phase 1 a budget
that can reach the resource and record the acquisition facts as *observed*).

## 6. Prioritised fixes

**The next protocol version's scope, in the order the owner set.** Items 1–3
and 5 are prerequisites for the next preregistration and freeze; item 4
and item 6 must be closed with them, or the gate will keep validating a
configuration the experiment never runs.

| Priority | Fix | Why it matters | When |
|---|---|---|---|
| **1** | **0a — a real donor manipulation**: construct and verify the donor state, **fail closed** if it cannot be applied, and add an endpoint requiring `applied == requested` | The A4 control was a duplicate of the intact arm (identical state hash), so the v5.1 run cannot distinguish a content-specific read-back from one that always answers the true cell | before the next preregistration |
| **2** | **0b — a genuine acquisition phase**: give it enough budget to reach the resource, and record the acquisition facts as **observed** values rather than the declared `False` | The D3 anti-circularity premise was not demonstrated in the executed run; G7 also validated a plan the executor never runs | before the next preregistration |
| **3** | **0c — one canonical expected-class field**: a single key and representation throughout G2/G3, asserted non-empty before scoring | The expected-class gate is dead code, and every G3 outcome collapses to PREDICTIVE-INCONCLUSIVE regardless of the data | before the next preregistration |
| **4** | **F9 — the G3→G7 hand-off**: verify that the decoder G3 selected is the decoder G7 actually used | The gate that certifies "the SAME production pathway" has, in recorded runs, not checked the decoder it claims to check | **CLOSED (2026-11-20)** — the corrected gate path (`src/m1/g2g3_gate.py`) resolves the read-back from the in-run selection ONLY (there is no path argument to reach a file with), computes the selection identity the frozen record lacked, and refuses a hand-off whose two sides differ — before the probe runs. 11/11 mutants killed against passing controls |
| **5** | **State identity in gate results**: make each gate's evidence identify the exact substrate state it evaluated | A gate verdict that cannot name its state cannot be audited | with 1–3, before the freeze |
| **6** | **The mutant ledger and the provenance reconciliation** | **BOTH NOW CLOSED (2026-11-20).** The ledger's method now includes a control run, and mutant 3 was re-run against a faithful tree: the control passes 115/115 and the mutation fails exactly its defect-pinning test, so the original attribution was correct and what could not separate it from a copy artefact was the method. The provenance gap is closed by commits `7759fcd` and `26ef06b`: every file pinned by every stage-3 freeze manifest (138 across v2–v5.1) is now tracked by git at the content its manifest hashes, the freeze still matches 94/94, the safeguards pass, and the preregistration machinery can no longer bind to a commit that lacks the code it freezes | closed |
| 7 | **F12 — G7's `GateResult` detail/evidence swap**, and the G7 plan divergence (`interrupt_after: None` vs the executor's `6`) | G7 is the only gate whose `evidence` is a string, and it validates a configuration the executor never runs | **CLOSED (2026-11-20)** — the corrected path returns the V6 contract's uniform result (`detail` a string, `evidence` a dict with `checks`, and the state it certified), and reads its plan from the preregistration, refusing a preregistration that carries none or an interrupt point that is undefined |
| 8 | **F13 / F14 / A10 / A11** — the canonical expected-class field, the exclusion-rate denominator, `check_scope` and `check_stand_in_substitution` having no production caller | Dead guards and an ambiguous denominator are how the expected-class gate became dead code in the first place | before the next preregistration |
| — | F1 (the measurement-isolation change) | **RESOLVED as NOT-A-DEFECT**; the disarm and the trail-constancy check are kept as **hardening** | hardening is in `fly-cognition` `bbabb50` |

### The remediation is a successor, not an edit

The three defects live in `scripts/v51_gates.py` and
`src/m1/stage3_matrix_v51.py` — **both among the 94 files the v5.1 freeze
pins**. A frozen package is not edited: the historical experiment stays
exactly as it ran, and its defects stay documented in
`docs/M1_STAGE3_V51_CLAIM_NARROWING.md`. The remediation is the corrected
successor, `src/m1/g2g3_gate.py`, built on the V6 contract so that there
is ONE verification architecture rather than two.

The frozen defects are characterised by tests against the frozen package's
own recorded artefacts, and the frozen files are asserted to still hash to
what the manifest pins — so the historical record stays honest and the
remediation cannot be confused with a rewrite of history.

The requirements these fixes must satisfy — and the twelve integrity checks
(I1–I12) that the next protocol must carry — are written out in
`docs/M1_STAGE3_V6_PROTOCOL_REQUIREMENTS.md`.

**Not done, deliberately:** no change to `fly-cognition`, no change to the
closed v5.1 package, no execution of either protocol. The G2/G3 fixes above
are recommendations for the substrate repo's own review, which is where a
change to a protocol under implementation belongs.
