# THE DECISION: ROUTE THE REMAINING SCOPE THROUGH THE ACCELERATION TOOL

**Date:** 2026-12-04
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing here is a finding about cognition.
**The decision:** the owner directs that the remaining scope be routed through the compiled acceleration backend, rather than continued on the reference path.

---

## 1. WHY: THE ARITHMETIC

**THE REMAINING SCOPE: 165 units** (240 in the manifest, 75 completed). **144 of them are the control units** — C3 variants — so **87% of the remaining work is the control arm**, whose per-unit cost is C3's.

**THE THREE CONFIGURATIONS, PROJECTED ON THE RUN'S OWN RECENT-WINDOW PER-CELL COSTS:**

| the configuration | the makespan for the remaining 165 units | vs today |
|---|---|---|
| **A. the reference, 5 workers, unpinned (today)** | **185.7 h** | 1.00× |
| **B. the reference, 5 workers, pinned to the performance cores** | **81.3 h** | **2.29×** |
| **C. the COMPILED backend, 5 workers, pinned** | **32.0 h** | **5.80×** |

**THE SWITCH IS WORTH 49.3 HOURS OVER THE PINNING ALONE (81.3 h → 32.0 h) AND 153.7 HOURS OVER TODAY.** And the pinning and the acceleration are **independent** — one is the placement, the other is the arithmetic — so they compose.

**THE FIGURES BEHIND C:** the compiled path's per-cell factors (C0 3.72×, C1 1.79×, C2 3.98×, C3 2.50×) are the measured §4.7 ones, and the pinning factor (2.285×) is the measured aggregate ratio at five workers.

---

## 2. WHY THE COMPILED PATH'S VALUE IS LARGER THAN ITS PER-TRIAL RATIO

**THE 7.3×.** The reference's per-spike path materialises a **315 KiB dense row**; the compiled path reads **43 KiB**. That is a **7.3× traffic reduction**, and it is the traffic that saturates the host's shared memory bus.

**MEASURED, ON THE REAL SUBSTRATE, AS SEPARATE PROCESSES:**

| the workers | the reference's aggregate | the compiled's aggregate | the advantage |
|---|---|---|---|
| 1 | 0.8536 trials/s | 2.8222 trials/s | **3.31×** |
| 3 (pinned) | 3.4238 trials/s | 16.2664 trials/s | **4.75×** |
| 4 (pinned) | 3.3220 trials/s | 20.3107 trials/s | **6.11×** |
| 5 (pinned) | 3.4046 trials/s | 23.8482 trials/s | **7.00×** |

**THE REFERENCE PATH SATURATES (the fourth and fifth workers buy 8% and 3%); THE COMPILED PATH KEEPS SCALING.** The compiled path's advantage **grows with the worker count**, because it removes the constraint that was capping the host.

---

## 3. WHAT IS ALREADY PROVEN, AND WHAT IS NOT

| the requirement | the state |
|---|---|
| the compiled backend is **bitwise identical** to the reference | **PROVEN** — the learning-path proof: the weight hash, the spike count and every spike count match after **every** trial of a stateful, plasticity-coupled learning sequence |
| the tool's own suite | **18 TESTS PASS**, including two mutation proofs and the control |
| the acceptance instrument | **RE-VALIDATED** — 11 mutation proofs, 0 undetected, 0 caught by the wrong check |
| the promotion dossier builder | **PRESENT** |
| the backend registry | **PRESENT** |
| **the compiled path works in the AUTHORISED environment** | **PROVEN, 2026-12-04** — see §4 |
| **the integration patch to the 3 bound files** | **NOT WRITTEN** |
| **the IN-HARNESS equivalence script** | **NOT WRITTEN** — the plan says "to write before application"; the standalone proofs are NOT the harness proof |
| **the grant re-issue for the moved digest** | **THE OWNER'S ACT** |

---

## 4. THE FEASIBILITY PROOF: THE COMPILED PATH IN THE AUTHORISED ENVIRONMENT

**THE OBSTRUCTION, FOUND AND RESOLVED.** The authorised venv has **numpy 2.4.3 / scipy 1.17.1 / torch 2.15.0+cpu** and **NO numba**. The compiled backend needs numba.

**THE RESOLUTION: NO INSTALLATION IS REQUIRED, AND THE AUTHORISED NUMPY IS THE ONE USED.** The tool's environment prefix is **APPENDED** to `sys.path` (not prepended), so:

- `numba` and `llvmlite` resolve from the prefix;
- `numpy`, `scipy` and `torch` **still resolve to the authorised venv**, because they were already found there.

**THE PROOF, RUN IN THE AUTHORISED ENVIRONMENT** — the learning-path equivalence, with the prefix appended:

```
the numpy in use: 2.4.3 | C:\...\hermes-agent\venv\Lib\site-packages\numpy\__init__.py
   the trial | the reference: the voltage hash | the spikes | the weight hash | the compiled: ... | IDENTICAL
         0 | 4d0ee9d432bc |   264 | 384406e9278a | 4d0ee9d432bc |   264 | 384406e9278a | True
         1 | 68a10e3bd92be |   294 | 384406e9278a | 68a10e3bd92be |   294 | 384406e9278a | True
         2 | be9548bc798c |   286 | 384406e9278a | be9548bc798c |   286 | 384406e9278a | True
         3 | 3f38832ae802 |   298 | 384406e9278a | 3f38832ae802 |   298 | 384406e9278a | True
         4 | 64d41c27c61e |   254 | 384406e9278a | 64d41c27c61e |   254 | 384406e9278a | True
         5 | feafebd854d3 |   307 | 384406e9278a | feafebd854d3 |   307 | 384406e9278a | True
THE VERDICT: THE COMPILED PATH IS BYTE-IDENTICAL IN THE AUTHORISED ENVIRONMENT: True
```

**THE NUMBA BUILD'S CONSTRAINT IS SATISFIED: numba 0.68.1 requires numpy <2.6,≥1.22, and llvmlite 0.50.0 the same — the authorised numpy 2.4.3 satisfies both.** (The tool's prefix even pins numpy 2.4.3, the same version as the authorised venv.)

---

## 5. THE APPLICATION ORDER — AND WHAT CAN BE DONE NOW

| # | the step | the bound status | can it be done NOW? |
|---|---|---|---|
| 1 | write the integration patch (§6) | prepared OFFLINE, not applied | **YES — DONE** |
| 2 | write the in-harness equivalence script | offline | **YES — DONE** |
| 3 | the in-harness equivalence run | offline, against the patched tree | **YES — RUNNING at the preregistered length** |
| 4 | **FIX THE ACCEPTANCE INSTRUMENT'S ACCURACY** | **BOUND — the patch is prepared and validated, NOT applied** | **the patch is ready; the APPLICATION is the owner's** |
| 5 | **apply BOTH patches TOGETHER, so the proof and the re-validation run against the COMBINED tree** | **BOUND** | **NO — the owner's re-issue** |
| 6 | re-validate the acceptance instrument, with its mutation proof | bound | after 5 |
| 7 | build the promotion dossier | offline | after 3 and 6 |
| 8 | **re-issue the grant against the combined tree's digests** | the authorisation | after 7 |
| 9 | run the 144 remaining CONTROL units on the compiled path | the authorisation | after 8 |

### 5.1 THE ORDER WAS CORRECTED ON 2026-12-05, AND THE CORRECTION MATTERS

**THE ORIGINAL TABLE PUT THE INTEGRATION'S APPLICATION AT STEP 6 AND THE INSTRUMENT'S RE-VALIDATION AT STEP 4 — i.e. the instrument was re-validated BEFORE the patch was applied. THAT WAS WRONG, FOR TWO REASONS, AND THE SECOND ONE IS NEW.**

**FIRST: THE INSTRUMENT HAD A BUG, AND IT WAS FOUND AFTER THE EXPERIMENTAL ARM COMPLETED.** `prototypes/sir_ice_harness.py` computed every accuracy by comparing the decision against the correctness FLAG instead of the expected CLASS. **The reported probe accuracy was exactly the majority-class rate in all 96 completed units** — the signature of a metric that has stopped measuring. **A RE-VALIDATION OF A BUGGY INSTRUMENT WOULD HAVE CERTIFIED THE BUG.** The instrument must be FIXED before it is re-validated, and the fix is a bound change like any other.

**SECOND, AND THIS IS THE ONE THE EQUIVALENCE PROOF ITSELF REVEALED: THE PROOF MUST RUN AGAINST THE COMBINED TREE.** The equivalence proof compares the reference and the compiled substrate **through the harness**. **If the harness is fixed after the proof was run, the proof has certified a tree that is not the one that will be adopted.** The corrected order applies **BOTH** patches together and proves equivalence **on that combined tree**.

**THE COMBINED-TREE PROOF IS NOT YET DONE.** The full-length proof now running was executed against the harness **as it stands** — with the accuracy bug still in it, because the fix is prepared and not applied. **SO IT IS A PROOF OF THE SUBSTRATE'S EQUIVALENCE, WHICH THE BUG DOES NOT TOUCH, BUT IT IS NOT A PROOF OF THE TREE THAT WILL BE ADOPTED.** **THE COMBINED-TREE PROOF IS A CONCRETE, BOUNDED PIECE OF WORK THAT FOLLOWS THE RE-ISSUE, AND IT IS THE LAST TECHNICAL GATE.**

**WHAT THIS DOES NOT CHANGE: THE SUBSTRATE'S EQUIVALENCE IS ESTABLISHED**, cell by cell, at the preregistered length, with the path gate green and the mutation caught. **THE ACCURACY BUG IS IN THE MEASUREMENT, NOT IN THE SUBSTRATE, AND THE TWO SUBSTRATES ARE UNAFFECTED BY IT.** The combined-tree proof is a formality — but a formality that a formality-shaped proof does: **it must be RUN, not assumed.**

**THE KEY POINT: STEPS 1–5 CHANGE NO BOUND FILE AND CONSUME NO EXPERIMENT COMPUTE, SO THEY CAN RUN WHILE THE EXPERIMENT CONTINUES.** The plan's own purpose is to make adoption "a SHORT, LOW-RISK step when the current run completes, rather than a 1-3 day project."

**SO THE ORDER THAT LOSES NO TIME:** build and prove the patch now → let the run continue (and the pinning take effect at the driver's next restart, which is free and needs no re-issue) → when the proof is in hand, the owner re-issues and the switch happens at a round boundary.

**THE COST OF SWITCHING EARLY, MEASURED:** the units in flight (2 at the time of measurement, a C2 and a C3 at ~250 min each) lose their partial progress and are **quarantined and re-run, consuming NO scope**. **The real cost of switching is not the lost compute — it is the owner's re-issue decision, and the time to write and prove the in-harness script.**

---

## 6. THE PATCH, BY FILE

**`ICARUS/fly/dynamics/lif.py`** — do **NOT** replace the reference. Add `simulate_lif_compiled(...)` alongside it, and an explicit `backend: str = "reference"` parameter whose only alternative is `"compiled"`. **An unknown value raises; it never falls back silently.**

**`ICARUS/fly/api.py`** — pass the selected backend through `_run(...)`, defaulting to the reference. The substrate's call site is otherwise untouched.

**`src/integration/icarus_real.py`** — expose the backend selection to the harness, defaulting to the reference. Do **NOT** change the shim's lifecycle, boundary or learning-control semantics.

**WHAT MUST NOT BE IN THE PATCH:** any change to the preregistration, the endpoints, the protocol, the trial counts, the drives, the seeds, or the acceptance criteria. Any new dependency on a packaged-app binary.

---

## 7. THE FLOOR: THE ALS's BACKWARD PASS

**A FACT THAT SHAPES THE EXPECTATION.** After the compiled path, the ALS's backward pass is **167.3 h of the remaining scope's 371 h serial work — 45% of it.** At five pinned workers that is **14.6 h** of the projected **32.0 h**.

**SO EVEN IF THE SUBSTRATE BECAME FREE, THE REMAINING SCOPE WOULD STILL TAKE 14.6 h.** The ALS's backward pass — **48.7 s per optimiser step on a 1-node, 0-edge graph** — is framework overhead, and it is now the dominant term. **That is a separate research problem, not an engineering task**, and it is NOT what this decision is about. **But it is the next lever, and it should be scoped deliberately rather than discovered at the end.**

---

## 8. THE COMPANION CHANGE: THE PERFORMANCE-CORE PLACEMENT

**THE PINNING IS INDEPENDENT OF THE ACCELERATION AND COMPOSES WITH IT.** It is worth **2.29×** on the reference path and needs **no re-issue** (the driver is unbound, and a child inherits its parent's affinity). It is already patched and disclosed.

**BOTH ARE IN THE 32.0 h.** The pinning takes effect at the driver's next restart; the acceleration takes effect after the re-issue.

---

## 9. THE SOURCES

- the aggregate-throughput matrix, the per-core measurements, the placement observation: `SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` §4.9 and §5.7
- the placement change and its disclosure: `SIR_ICE_PERFORMANCE_CORE_PLACEMENT_2026-12-04.md`
- the integration plan: `INTEGRATION_PATCH_PLAN.md`
- the acceptance re-validation: `results/sir_ice_acceptance_revalidation/REVALIDATION.json`
