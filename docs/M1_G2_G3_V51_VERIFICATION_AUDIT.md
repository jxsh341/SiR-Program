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

## 6. Prioritised fixes

| Priority | Fix | Why it matters | When |
|---|---|---|---|
| **1** | ~~**F1**~~ — **RESOLVED as NOT-A-DEFECT**; the disarm and the trail-constancy check are kept as **hardening** | The probe cannot change the matrix (`step()` applies no plasticity; verified empirically), so the path was clean. The two changes remain worthwhile: they make the isolation explicit and detected rather than incidental | hardening is in `fly-cognition` `bbabb50` |
| **2** | **F2**: relabel the acquisition curve in the evidence record and the protocol document | A label that reads as a time series invites an inference the data does not support | with F1 |
| **3** | **F3**: carry a substrate/state identity in the gate result in the **next** protocol version | Makes the binding structural rather than incidental | next protocol version — **not** the closed v5.1 package |
| **3** | **F9**: the V5.1 production runner must use the read-back the caller supplies (or G7 and the executor must read the same run-local file), and the decoder identity must be asserted equal | The gate that certifies "the SAME production pathway" has, in recorded runs, not checked the decoder it claims to check: G7's `rb` is built from the in-run G3 selection, while the runner overwrites it with the on-disk one | next protocol version — **not** the closed v5.1 package |
| — | F4–F8 | already protected | no action |

**Not done, deliberately:** no change to `fly-cognition`, no change to the
closed v5.1 package, no execution of either protocol. The G2/G3 fixes above
are recommendations for the substrate repo's own review, which is where a
change to a protocol under implementation belongs.
