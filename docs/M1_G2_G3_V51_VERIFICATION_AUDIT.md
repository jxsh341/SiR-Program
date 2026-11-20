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
| F1 | G2/G3 cell runner | arms plasticity, then **probes with plasticity still armed**; the resulting state trail is recorded but **never enforced** | **CONTAMINATED — fix before execution** | `ica_g2_harness.py:310, 319-324, 328, 336`; `fly/api.py:471`; `ica_g2_g3_spec.py:322-429` |
| F2 | G2/G3 evidence record | the "acquisition curve" is 8 independent post-hoc probes at distinct seeds, labelled as if it were a within-acquisition time series | **UNCLEAR / misleading label** | `ica_g2_harness.py:311, 319-321, 358-361` |
| F3 | V5.1 gate results | `GateResult` carries no substrate/state identity (G7 is the sole exception) | **LOW — read-only, no change** | `scripts/v51_gates.py:69-77` vs `760-765` |
| F4 | V5.1 oracle | a gate instrument, episode-scoped, usage recorded | **CLEAN** | `src/m1/v51_coordinator.py:72, 107-109, 150-180, 641-647` |
| F5 | G2/G3 verdict aggregation | invalid reps reported, never dropped; the cell goes INVALID | **CLEAN** | `ica_g2_g3_spec.py:322-328, 476-534` |
| F6 | G2/G3 cell runner | fresh substrate per cell; separate substrate for the control; one acquisition; verdict bound to the acquired association id | **CLEAN** | `ica_g2_harness.py:286-329`; `ica_g2_adapter.py:162-200` |
| F7 | V5.1 gate suite | each gate builds its own env; the only cross-gate flow is G3's selected decoder into G7; exceptions and parameter mismatches fail closed | **CLEAN** | `scripts/v51_gates.py:87-131-325-332-379-383-775, 854-893` |
| F8 | M1 loop | governed by the verifier contract (ownership, reuse-vs-acquire, measurement isolation, state identity); 10/10 mutants killed | **CLEAN (already fixed)** | `src/m1/verifier_contract.py`; `src/m1/real_icarus.py:477-478` |

---

## 2. F1 — the G2/G3 measurement can change the state it measures

This is the one finding that must be fixed before the protocol is executed.

**The arrangement.** `ica_g2_harness.run_cell` arms plasticity and then
measures with plasticity still armed:

```python
289     sub = substrate_factory()
...
310     sub.arm()
311     rec = sub.acquire(bodies, drive_bodies=tuple(drive_bodies), n_trials=dose,
312                        seed_base=seed_base + 4)
...
319     for i, point in enumerate(spec_probe_points(dose)):
320         p = sub.probe_cue(bodies, seed=seed_base + 100 + i)
321         curve.append(p["readout_hz"])
324         trail.append(sub.weight_hash())
...
328     final = sub.probe_cue_against(bodies, seed=seed_base + 999,
329                                   expected_assoc_id=acquired_id)
```

There is **no `sub.disarm()`** between the acquisition and the probes. The
only `disarm()` in the cell is on the *control* substrate, at line 302 —
`nsub.disarm()` — which is correct: the no-learning control must not learn.
The measured substrate is never disarmed.

**Why that matters.** The substrate's probe is not a read of the substrate;
it is a step of the simulation. `ica_g2_adapter.probe_cue` maps to
`sub.present_cue(...)`, and `present_cue` calls `self.step(ev)`
(`fly/api.py:471`) — it advances the network with the plasticity rule armed.
So the measurement runs the same mechanism whose output it is reading.

**The evidence is collected but never enforced.** The harness records the
weight hash after *every* probe point (the `weight_hash_trail`, line 324).
But `validate_rep` (`ica_g2_g3_spec.py:322-393`) and `rep_acquired`
(`396-429`) never test that trail for constancy within a rep. The trail is
read in exactly one place — `ica_g2_g3_spec.py:455-458` — where an
*identical trail across reps* is counted as a **stand-in** indicator. That
is the opposite direction: a stand-in returns a fixed location, so its
trail repeats. A probe-induced plastic change would produce a trail that
varies *within* a rep, which no criterion examines.

**The consequence.** If a probe changed the substrate, the change would be
visible in the stored data but would fail nothing: the rep would remain
VALID, the cell could still reach ACQUIRED-RELIABLE, and the verdict would
rest on a state that the measurement may have altered. That is precisely
the failure the M1 verifier contract now forbids (R4: the state is
fingerprinted before and after every measurement, and an unexplained change
is a recorded violation).

**The M1 path already does this correctly**, which is the contrast that
makes the gap visible:

```python
# src/m1/real_icarus.py:477-478
"weight_hash_unchanged": bool(trials)
and all(t["weight_hash"] == trials[0]["weight_hash"] for t in trials),
```

**Recommended fix (both parts, before any G2 execution).**
1. **Remove the cause:** disarm the substrate after the acquisition and
   before the measurement probes, so a measurement cannot alter what it
   measures. (This mirrors what the harness already does for the control.)
2. **Detect a recurrence:** add a `validate_rep` item that requires the
   weight-hash trail to be constant within the rep, and make a changed
   trail an **INVALID** rep — reported, not dropped, consistent with the
   protocol's existing discipline (F5).

The second part matters independently of the first: it is the check that
would catch a future substrate change that made the probe mutating.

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
| **1** | **F1**: disarm the measured substrate before the probes **and** enforce within-rep trail constancy as an INVALID-rep condition | The G2/G3 protocol is unexecuted. This is the last moment the fix is free. A verdict that can rest on a measurement-modified state is the exact defect class that produced the M1 stability-boundary misreading | before any G2 execution, before the freeze |
| **2** | **F2**: relabel the acquisition curve in the evidence record and the protocol document | A label that reads as a time series invites an inference the data does not support | with F1 |
| **3** | **F3**: carry a substrate/state identity in the gate result in the **next** protocol version | Makes the binding structural rather than incidental | next protocol version — **not** the closed v5.1 package |
| — | F4–F8 | already protected | no action |

**Not done, deliberately:** no change to `fly-cognition`, no change to the
closed v5.1 package, no execution of either protocol. The G2/G3 fixes above
are recommendations for the substrate repo's own review, which is where a
change to a protocol under implementation belongs.
