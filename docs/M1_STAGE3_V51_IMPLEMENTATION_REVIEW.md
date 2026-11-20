# M1-STAGE3-V5.1 — Consolidated Implementation and Package Review

**Protocol:** M1-STAGE3-V5.1 · **Status:** REVIEW COMPLETE — **NOT frozen, NOT authorized** · **Date:** 2026-11-16
**Reviewer:** Hybrid agent · **Scope:** the single consolidated review authorized by the owner directive of 2026-11-16

---

## 1. Verdict

| | |
|---|---|
| **D1–D3 corrections** | **COMPLETE and verified** |
| **G7 (production-pathway probe)** | **IMPLEMENTED and PASSING** — all ten assertions |
| **G1–G7 gate suite** | **ALL PASS** (`ALL_GATES_PASS`) |
| **V5.1 package** | **PREPARED** — draft manifest, 93 pins, real hashes |
| **Freeze** | **NOT performed** — `FROZEN_PROTOCOL_MANIFEST.json` does not exist |
| **Execution authorization record** | **NOT created** |
| **Experimental seeds** | **NOT accessed** |
| **56 experimental units** | **NOT executed** |

**M1 remains unqualified. SiR remains Level 1.** No scientific claim is made or supported by this review.

---

## 2. What was corrected

### 2.1 D1 — the ALS was never trained

**Defect.** The V5 runner constructed the frozen `RealALSWorkingMemory`, whose `load_real_als` never loads a checkpoint (`torch.load` appears zero times in `src/integration/als_real.py`). The ALS was randomly initialised: 0/871 read-backs carried a value, 0 encode events.

**Correction.** `src/m1/v51_als.py::V51ALSWorkingMemory` loads the ALS's delivered trained base checkpoint, restores it exactly (strict state-dict check — a partial restore raises `CheckpointUnavailable`), and is **hash-bound**: `require_checkpoint_sha256` refuses any other checkpoint. `node_feature_dim` (16) and `num_nodes` (100) are fixed to the checkpoint's own values so the port cannot silently truncate features.

The ALS repository is unmodified and clean (0 dirty files). The checkpoint is used read-only.

**The addressing is the decisive detail.** The trained ALS was trained in its own cue regime — a cue prototype in the observation's cue channels, marker channels clean, read back after N blank delay steps. Under that protocol a location occupies a cue slot and the identity decodes at 1.000 (delay 0–2), 0.953 (3), 0.891 (5–6) against a 0.125 baseline. **A flat one-node feature vector measures 0/8 at every horizon — it is the addressing, not the substrate.** V5.1 uses the native cue protocol end-to-end.

**Verified:** G7 check 1 — the unit's recorded checkpoint hash == the frozen hash.

### 2.2 D2 — no decoder was attached

**Defect.** The V5 runner passed a decoder-less read-back dict. A read-back with no decoder cannot name a cell, so even a working ALS could not have produced a location.

**Correction.** `load_frozen_readback(gates_path)` loads the **G3-fitted decoder** from the gate result, with the candidate, configuration, delay and threshold. There is **no decoder-less fallback path** — an ALS arm cannot run without it. The decoder's identity is pinned by hashing its canonical serialisation. Every unit additionally records `readback_identity` (candidate, config, delay, threshold, decoder hash, checkpoint hash): **a unit whose read-back identity cannot be stated is not evidence — it is visible as such.**

**Verified:** G7 check 2; `readback_identity` present on every unit.

### 2.3 D3 — the acquisition phase was circular

**Defect.** The V5 design required the agent to discover the resource, encode it, lose the belief, and retrieve it — but the discovery depended on the memory it was supposed to create.

**Correction.** The agent discovers the resource by **sensing its neighbourhood** (`r_sense = 1`); the cell enters the agent's **own belief map**, read through `perceived_resource_cell()`.

> **The legitimacy qualification is satisfied.** The discovery input is a perceived world feature obtained through the task's own `sense` action. It is not an oracle, not a privileged channel, not environment metadata, and not a world-derived coordinate. It is invalidated in the test phase, where the ALS read-back is the only remaining source.

**The acquisition phase runs with `als_readback = None`**, so the discovery *demonstrably* does not depend on the memory it creates. The encode addressing is supplied independently, through a separate `als_codebook` parameter — otherwise disabling the read-back would disable the encode, which would reproduce the circularity.

The phase boundary moved accordingly:

| | Phase 1 — ACQUISITION | Phase 2 — TEST |
|---|---|---|
| read-back | **disabled** | enabled |
| discovery | sensing → belief map → encode | location withheld |
| ends | at the **discovery** | at task completion |
| perturbations | P1-recoverable key loss | P1-memory (belief invalidation) |

The end condition is the **discovery, not the encode**: in an arm with no ALS there is nothing to encode, and an encode-based end condition would let that arm run the whole episode — picking the resource up and completing *before* the perturbation could fire. The end condition must be identical in every arm.

**Verified:** G7 checks 3 and 5.

### 2.4 Two corrections found in my own V5.1 code

Recorded rather than hidden.

**(a) The cue row was not being passed.** `present_cue` originally took the *cell* and looked the codebook row up internally, while the coordinator computed the row and discarded it — correct by luck, not by construction, with no check that the two codebooks agreed.

*Fixed:* `present_cue(cell, row)` now **requires** the row and **verifies** it against the adapter's own frozen codebook (length and element-wise tolerance `1e-9`), refusing a mismatch rather than presenting the wrong vector. The presentation is recorded in `last_present_cue` with the codebook index and the row hash.

**(b) The ORACLE was gated behind the encode guard.** In V5 the ORACLE branch sat *before* the `no_encode_yet` guard, so the best-possible-memory instrument could answer whenever the real memory would be asked. My first V5.1 version moved the guard ahead of it — making the ORACLE unable to answer in the very state it exists to probe, and breaking G4 and G5. *Fixed:* V5's ordering restored, with the isolation in §3.

---

## 3. ORACLE isolation — proven, not asserted

The ORACLE read-back answers with the **true resource cell**. It is a **gate instrument only**.

**Guard 1 — the production runner refuses it outright.** *Executed proof:*

```
GUARD 1: OK -- the runner refused the ORACLE:
   "the experimental runner refuses an ORACLE read-back: it is a gate
    instrument and must never run in an experimental arm"
```

**Guard 2 — the coordinator requires an explicit opt-in.** *Executed proof:*

```
GUARD 2: oracle_not_permitted_in_this_episode -> value: None
GUARD 2 (opt-in): value: [4, 4]  margin: 1.0
```

The default is `False`; only the G4 and G5 gate scripts set it.

**Guard 3 — every episode records the fact.** `oracle_instrument_used` is written into every episode's evidence, so an arm that somehow carried an oracle would be *visible in the record*, not merely unlikely.

**Verified:** G7 check 10 — the production `e2e-md` unit ran with `oracle_instrument_used: false`.

---

## 4. G7 — the production-pathway probe

**The owner requirement:** *"G7 must exercise the same production coordinator and read-back pathway used by the actual V5.1 experimental arms. Do not rely on a separately implemented calibration pathway."*

**How it is met.** G7 calls the **production runner** `run_arm_unit_v5` on the **real arm `e2e-md`** with a **calibration seed** (900), and reads the assertions out of that unit's **own recorded evidence**. It does not re-implement an episode. A separately implemented calibration pathway would test a path the experiment never takes — which is exactly how the V5 defects survived the V5 gate suite.

### The ten assertions — all pass

| # | Check | Evidence |
|---|---|---|
| 1 | `trained_checkpoint_loaded` | checkpoint hash == frozen hash `75942ba1…` |
| 2 | `decoder_attached_and_operational` | 14 cells, 14 prototypes, decoder hash recorded |
| 3 | `acquisition_reaches_resource_without_memory` | perceived `[4,4]` == truth `[4,4]`; **`readback_enabled_during_acquisition: False`** |
| 4 | `encoding_event_recorded` | 2 events, addressing `native_cue` |
| 5 | `encoded_cell_is_the_resource` | encoded `[4,4]` == truth `[4,4]` |
| 6 | `readback_returns_valid_value` | 23/23 trace entries carry a value; first `[4,4]`, margin 0.988 |
| 7 | `readback_decodes_the_true_cell` | decoded `[4,4]` == truth `[4,4]` |
| 8 | `readback_influences_action_selection` | target **with** read-back `[4,4]`; **without** it, `None` |
| 9 | `action_verified_against_ground_truth` | coordinator `[4,4]` == environment truth `[4,4]` |
| 10 | `oracle_not_used_in_production_unit` | `oracle_instrument_used: false` |

> **What G7 does and does not establish.** It establishes that the experiment **can test** the hypothesis — the pathway is wired. It does **not** establish that the hypothesis is true.

---

## 5. The gate suite

```
G1 PASS  no hidden coordinate reachable from the cognitive system
G2 PASS  memoryless completions 0/8 (must be 0)
G3 PASS  candidate C5 under CFG-TRAINED qualifies
G4 PASS  the post-perturbation state is solvable (4/4 oracle runs complete)
G5 PASS  arms differ on 3/3 calibration seeds
G6 PASS  every arm persists every diagnostic field
G7 PASS  the PRODUCTION pathway's complete encode -> retrieve -> decide -> verify chain works
STATUS: ALL_GATES_PASS
```

**G4 and G5 failed before the ORACLE-ordering correction and pass after it.** That is the correction doing real work, not a formality.

G3's selection (frozen before any experimental seed): **C5 / CFG-TRAINED / delay 6 / threshold 0.0**, held-out accuracy **1.0** over 448 instances, baseline **0.071**, donor control decodes to the donor cell in 448/448, shuffled hits the true cell in **0/448**.

---

## 6. The scientific design — unchanged

| | V5 | V5.1 |
|---|---|---|
| Arms | 7 (A1–A7) | **7 — identical** |
| Units | n = 8/arm, 56 total | **identical** |
| `readback_delay` | 6 | **6** |
| `r_sense` | 1 | **1** |
| `recovery_step_budget` | 40 | **40** |
| Primary endpoint | `md_complete` | **identical** |
| Statistics | McNemar exact, paired by seed, two-sided α = 0.05, b ≥ 6 of 8; Clopper-Pearson 95% CI per arm, no pooling | **identical** |
| Decision rules | as preregistered | **identical** |
| Seed allocation | arm *a* → env seeds `210+a*10 … 210+a*10+7`; ALS seed `42 + a*100 + i` | **identical** |

**No additional arms. No sample-size change. No endpoint change. No new research phase. No second review cycle.**

The seed allocation is shared with V5. This is legitimate: **no experimental seed has ever produced a scientific observation** (V5's execution was an implementation failure), and no outcome-dependent selection was made.

---

## 7. Integrity verification

| Artifact | State |
|---|---|
| **V5 frozen package** | **INTACT — 85/85 pins verify**; `execution_authorized: false` |
| **V4 frozen package** | **INTACT — 75/75 pins verify** |
| **V5 failed execution** | **INTACT** — `attempts.jsonl c74284fd…`, `units.json 52a03ac4…` |
| **V4 historical execution** | **INTACT** — `attempts.jsonl 31a8c6ee…` |
| **Authorization records** | **12 present, unmodified** — incl. `v5_execution_authorization_2026-11-16.json` (`ddb39279…`) |
| **ALS substrate repo** | **clean, 0 dirty files**; checkpoint used read-only |
| **V5.1 isolation** | own package dir, own modules, own gates; V5 files untouched |

The V5 failed execution was **not** overwritten, repaired, reinterpreted or merged with V5.1's evidence. The V5.1 freezer enforces this mechanically: `V5_EVIDENCE_BASELINE` pins the two V5 evidence files by hash and **refuses to freeze if either changes**.

### Test suite

`tests/test_m1_stage3_v51_parameters.py` — 5/5 pass (frozen values, missing-value refusal, wrong-value refusal, correct-value acceptance, checkpoint hash binding).

**Two pre-existing failures, disclosed:** `tests/test_m1_stage3_v3_preflight.py::test_preflight_v3_passes_on_frozen_package` and `::test_run_matrix_v3_dispatch_fail_closed`. Both assert against the **V3** manifest's pins for `src/m1/real_icarus.py` and `tests/test_m1_stage3_v3_preflight.py`. Those files changed in the **WP6-A/B** commit (`ec136e1`), *before* V5.1 existed. **Neither file is in the V5.1 change set, and the current values match the V5 manifest's pins exactly.** These failures are inherited from the V3→V5 lineage, not introduced here.

---

## 7a. Two corrections found by auditing the pinned artifacts

Found **after** the gate suite passed, by auditing the artifacts themselves. Both would have broken the freeze or the execution.

| | Defect | Correction |
|---|---|---|
| **1** | `scripts/v51_execute.py` bound its authorization against **V5's** manifest, preregistration and seed manifest — it would have verified the authorization against the wrong package | Corrected to V5.1's own paths; protocol id and banner corrected |
| **2** | `scripts/stage3_freeze_v51.py::freeze()` called `check_v4_evidence`, a function that no longer exists — the freeze would have raised `NameError` | Corrected to check the **V5** package, the **V5** evidence and the **V4** package |

**Both were caught by the freeze rehearsal:** the freezer was run against a **temporary** output path, exercising every line of `freeze()` without writing the real manifest.

```
OK   gates_all_pass: all 7 gates pass
OK   v5_package_intact: V5 package intact (85 pins verify)
OK   v5_evidence_unmodified: 2 V5 evidence files present and unmodified
OK   v4_package_intact: V4 package intact (75 pins verify)
OK   no_execution_dir: no V5.1 execution directory
rehearsal rc = 0   pinned files: 94   execution_authorized: False
real manifest written? False
```

**The executor's refusal was also verified:** with no authorization record it prints

```
V5.1 EXECUTION — authorized run
   REFUSED: no authorization record at .../authorization/v51_execution_authorization_2026-11-16.json
   No execution directory was created.
```

---

## 8. The V5.1 package — actual hashes

**Draft manifest** — `results/m1_stage3_v51/FROZEN_PROTOCOL_MANIFEST.DRAFT.json`
**94 pinned files. `execution_authorized: false`. NOT the frozen manifest.**

> The draft manifest's own SHA-256 is not quoted here, because this document is
> pinned *inside* that manifest — quoting it would create a self-reference that
> can never converge. The manifest's hash is computed from the file itself:
> `python scripts/stage3_freeze_v51_preview.py` prints it on the final line.

### The authorization binding targets

| Artifact | SHA-256 | Path |
|---|---|---|
| Preregistration | `b53a204295249e89814f8c5be787ef2e775b8f64a8af8037c1b26bfbc399f069` | `results/m1_stage3_v51/preregistration.json` |
| Seed manifest | `8339bc797baf5c088d5ca8e267f67bb05d422797a992b09c7a8600937156972f` | `results/m1_stage3_v51/seed_manifest.json` |
| **Runner** | `b2c3575ab111693c578bc2f7ea10f64876e29883b4638f794c04af321749dfd0` | `src/m1/stage3_matrix_v51.py` |
| **Coordinator** | `55c7aec952baa4c2257358f8d8634a8ac6849bf4c572f8518758f577b84d4bde` | `src/m1/v51_coordinator.py` |
| Adapter | `b7a4cd6780c6e3cedd09ef976a6809121344111a7b8386b8ea8a9a35e92a9904` | `src/m1/v51_als.py` |
| Parameters | `3622968077717d43ee94c6a5b0ab83206da5dba90244d40179bbea7da488c619` | `src/m1/v51_parameters.py` |
| Task | `39e283382119b12bdaacc38d82a5ff324de5a05de1b2fa1a116b0438e800476a` | `src/m1/v51_task.py` |
| Gate script | `d8884ad8cd2959201cee09bd72918b86cce424fcaaaebe16791604cbd52202d2` | `scripts/v51_gates.py` |
| Executor | `60bffaf1b9dea05e1edf55ea4a98f78d1df74babe9450e945ab38945ba74bb1e` | `scripts/v51_execute.py` |
| Freezer | `be7d6deafec0cd55b9d2a89a8744bd75bb1a655625734be474e0ebb386ffcbde` | `scripts/stage3_freeze_v51.py` |
| Gate results | `1e15e817e6d941f89481272200d5f8852d953f7294badadb8d24999b7e60232b` | `results/m1_stage3_v51/gates.json` |
| Validation report | `552e28098eab3b87322a0d5957b8ca4627fa420271ab1b59e9de09170ddbcbb4` | `results/m1_stage3_v51/validation_report.json` |

### The substrate

| | |
|---|---|
| ALS checkpoint | `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483` |
| G3-fitted decoder | `852838583b7bf80957e1f1fa2a8c6cf1fa545d866df56930b2ae35fe614e91b5` |

### The documents

| SHA-256 | File |
|---|---|
| `a6fd7cf4b7f175e9090e84ce16a0c30f3639bb8ae21ed882df4733585ef7c155` | `docs/M1_STAGE3_V51_DESIGN.md` |
| `0ccbfab5c592576506269d0c12c077152fe539fba358fb4c6fc5116a0a6449be` | `docs/M1_STAGE3_V51_PREREGISTRATION.md` |
| `deacee4ff475a0907ee74c5d408e99dc7653f18276e65d6370daabe84b046d6c` | `docs/M1_STAGE3_V51_ASSUMPTIONS_AND_RISKS.md` |
| `d8eafaff75faa54c2c32d4a3e43a53d2e8dc5f958eb8428632fb51ff0efb5545` | `docs/M1_STAGE3_V51_CHANGES.md` |

**These hashes are the DRAFT package's. The frozen manifest's hashes will differ** if the freeze is authorized, because the frozen manifest is itself a pinned artifact and the seed manifest must be finalized at freeze time. The hashes above are what the owner should check *now*; the frozen hashes will be presented separately.

---

## 9. Unresolved limitations

1. **The seed manifest is a DRAFT.** It carries the allocation rule and the arm seed blocks. The owner directive forbids accessing experimental seeds before a freeze+execution authorization, so the manifest is **finalized (and its hash bound) at freeze time**. The draft hash above will therefore change at freeze.

2. **G7 covers one calibration seed through one arm.** It cannot prove the wiring is correct for all 56 units. *Mitigation:* every unit independently records `readback_identity`, `readback_trace`, `encode_events`, `acquisition`, `discrimination` and `verification` — a defective unit is visible in the record, not merely improbable.

3. **The runtime reproduces the calibration's addressing, not the training's full distribution.** The pre-episode history is discarded at the encode and the protocol's pre-presentation blank applied, because the ALS's own `capture_trial_states` starts every instance from `model.initial_state(...)`. With the episode's pre-encode history retained, the delay-6 decode of the same cue degrades from `(4,4)` to the adjacent `(3,4)` — measured 2026-11-16. **This is a narrow, measured deviation from the raw training regime, and it is disclosed.**

4. **The ALS is held at the frozen horizon.** The adapter advances the ALS by exactly `readback_delay` blank steps and then holds, so a read-back taken later cannot drift out of the validated regime. The cost: if the task's true delay were longer, the system reads a held state rather than a continuing one. **A property of the frozen design, not an accident.**

5. **G3 selects the candidate and G7 tests it on the same calibration seeds.** G3's selection uses held-out instances (448) from the calibration set; the experimental seeds are disjoint. This is the standard calibration/evaluation split, but the calibration seeds are not independent evidence for the *selected* candidate.

6. **The two-phase structure defines the phase boundary by a perception event, not a memory event.** The end condition is identical in every arm — which is the point — but the phases are not separated by the memory operation itself.

7. **The seed allocation is shared with V5.** Legitimate, because no experimental seed has ever produced a scientific observation and no outcome-dependent selection was made. V5's evidence is preserved and never merged.

8. **n = 8 is not adequately powered for every plausible effect size.** An effect in fewer than 6 of 8 seeds will not reach significance, so a null result remains consistent with a small effect. Preregistered.

9. **Two pre-existing V3 preflight test failures** are inherited, not introduced (§7). They are not repaired here: repairing them would mean rewriting the V3 manifest or reverting the WP6-A/B changes, and neither is within this package's scope.

---

## 10. The authorization boundary as it stands

| | |
|---|---|
| **Authorized and complete** | D1–D3 implementation · G7 implementation · G1–G7 re-execution on calibration data · this consolidated review · preparation of the V5.1 frozen package |
| **NOT authorized, NOT done** | freezing V5.1 · creating the V5.1 execution authorization record · accessing experimental seeds · running the 56 experimental units |

**`FROZEN_PROTOCOL_MANIFEST.json` does not exist. `FROZEN_PROTOCOL_MANIFEST.DRAFT.json` does.** The draft carries `execution_authorized: false`, as the preregistration does.

**STOPPED.** Awaiting separate owner decisions on freezing and on execution.
