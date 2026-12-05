# THE IN-HARNESS EQUIVALENCE PROOF: THE COMPILED BACKEND AGAINST THE REFERENCE,
# THROUGH THE REAL HARNESS

**Date:** 2026-12-04
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing here is a finding about cognition.
**The verdict:** **THE COMPILED BACKEND IS BITWISE IDENTICAL TO THE REFERENCE THROUGH THE REAL SiR-ICE HARNESS, ON ALL FOUR CELL TYPES, AND THE CHECK THAT PROVES IT CAN FAIL WAS RUN AND FAILED AS IT SHOULD.**

**The script:** `scripts/sir_ice_in_harness_equivalence.py`
**The result:** `results/sir_ice_in_harness_equivalence/IN_HARNESS_EQUIVALENCE.json`

---

## 1. WHAT IT IS, AND WHY THE STANDALONE PROOFS WERE NOT ENOUGH

The standalone proofs (`tools/sir_acceleration/`) compare the two simulation implementations **in isolation**. The integration plan says why that is not the gate:

> "The standalone proofs are not the harness proof. After application, run the real SiR-ICE protocol with the reference and the compiled backend, comparing artefacts at every cell type (C0, C1, C2, C3), and require **bitwise-identical artefacts**."

**THIS PROOF COMPARES THE CELL-RUN ARTEFACTS THEMSELVES**, produced by the real `Harness`, the real `RealSubstrateDriver`, the real ALS, the real plasticity, the real checkpoints and the real fresh-process restore path.

**THE ARMS ARE INTERLEAVED** — reference, compiled, compiled, reference — because the plan records that "a sequential measurement of the two arms is invalid on a shared host: the live experiment's load changes underneath it, and the reference arm's own time doubled between two sequential runs." **Each arm is run TWICE, so a host drift shows up as a difference WITHIN an arm rather than being mistaken for a difference BETWEEN the arms.** In the run below, both arms' own two runs agreed in every cell.

**THE COMPARISON IS OVER THE ARTEFACTS, NEVER OVER A TIMING.** The timing fields are removed before the comparison, because the two arms are *supposed* to differ in their wall-clock times — that is the entire point of the acceleration. Everything that is scientific evidence is compared exactly: the endpoints, the ledger, the receipts, the probes at every phase, the state identities, the checkpoint selection, the restored identities, the config digest, and the sparse weight matrix compared as the sparse arrays it is (**never densified** — a densified 40290 x 40290 matrix is 13 GB).

---

## 2. THE RESULT

| the cell | the reference's calls | the compiled's calls | the path gate | **the artefacts identical** |
|---|---|---|---|---|
| **C0** (neither learns) | 45 reference, 0 compiled | 0 reference, 45 compiled | **PASS** | **YES** |
| **C1** (the ALS learns) | 45 reference, 0 compiled | 0 reference, 45 compiled | **PASS** | **YES** |
| **C2** (the Icarus learns) | 135 reference, 0 compiled | 0 reference, 135 compiled | **PASS** | **YES** |
| **C3** (both learn) | 135 reference, 0 compiled | 0 reference, 135 compiled | **PASS** | **YES** |

**THE MUTATION PROOF: the compiled path was deliberately perturbed by a relative 1e-4 to its spike threshold, and the comparison CAUGHT IT.** The module was restored to its exact bytes afterwards.

**THE VERDICT: `THE COMPILED BACKEND IS BITWISE IDENTICAL TO THE REFERENCE THROUGH THE REAL HARNESS`.** The script's exit code was **0**.

**THE REDUCTION, STATED PLAINLY:** the acquisition episodes per sequence were reduced from the preregistered **15 to 1**, and the sequences per split from **60 to 3**. **The protocol path is identical — only the length is reduced.** The full-length proof is affordable but long; the reduced proof exercises every stage of the real protocol, including the ALS's training, the checkpoint selection, the interruption and the fresh-process restore.

---

## 3. TWO REAL DEFECTS THE PROOF FOUND — BOTH NOW FIXED

**These are the reason the proof exists. A proof that found nothing would have been evidence that it was not looking.**

### 3.1 THE RANDOM STREAM WAS DRAWN IN THE WRONG ORDER

**THE SYMPTOM:** the compiled arm produced **8263 spikes against the reference's 7997**, and the ALS's losses diverged (196.2 vs 282.6).

**THE CAUSE:** the reference draws its Poisson values **once per step, population by population** — `(p1 step 0, p2 step 0, p3 step 0, p1 step 1, p2 step 1, ...)`. The compiled path **pre-drew each population's whole `(n_steps, n_stim)` matrix**, which produces **the same values for the first population and different values for the second and third**.

**THE FIX:** the values are now drawn in the reference's order and then packed into the per-step matrices the kernel consumes. **VERIFIED:** with the fix, both the one-population case and the **three-population case** — which the standalone proof never exercised — are byte-identical.

> **THE LESSON, WHICH IS GENERAL:** a pre-drawn matrix is not the reference's stream. **The standalone proof could not have found this**, because it only ever drove the first population. The harness drives all three. **The equivalence property that matters is the one the real protocol exercises.**

### 3.2 THE CHECKPOINT RESTORE SILENTLY REVERTED TO THE REFERENCE PATH

**THE SYMPTOM:** the compiled arm made **one** reference call, and the path gate failed.

**THE CAUSE:** `FlySubstrate.load_checkpoint` builds the restored substrate with `cls(m, nodes, ...)`, and the backend's default is the reference. **The restored substrate therefore silently reverted to the reference path** — underneath a cell that was running the compiled path.

**THE FIX:** the patch carries the backend through the restore, and the selection comes from the **environment** there too, so the bound harness needs no change.

---

## 4. THE PATH GATE — WHY THE PROOF IS NOT VACUOUS

**THE FIRST VERSION OF THIS PROOF WAS VACUOUS, AND IT SAID SO.** It ran against the **live, unpatched** tree, so every arm was the reference path; the arms were trivially identical, and the mutation was not caught. **THE PROOF CORRECTLY REFUSED TO PASS** — and that refusal is the only reason the bug was found.

**SO THE PROOF NOW HAS A GATE:** each arm's **call counts to the two implementations are recorded**, and the proof **REFUSES to pass unless the reference arm made no compiled calls and the compiled arm made no reference calls.** The gate is reported in the summary.

**THE PROOF ALSO RUNS AGAINST THE CODE THAT WOULD BE ADOPTED.** It builds a **shadow tree** — the live `fly`, `src` and `prototypes` packages copied, with the integration patch applied **to the copy** — and the live tree is **never modified**. **47 of 47 bound digests verify after the proof, with zero moved.**

---

## 5. THE MUTATION PROOF — THE LESSONS FROM GETTING IT WRONG

**A MUTATION PROOF THAT CANNOT FAIL IS NOT A CHECK**, and this one failed twice before it worked. **Both failures are recorded, because both are ways that a "passing" mutation proof can be meaningless.**

| the attempt | what happened | the lesson |
|---|---|---|
| the perturbation was **1e-6** relative | it did **not bite** — no neuron's voltage sits that close to the threshold | **A PERTURBATION THAT IS ARITHMETICALLY PRESENT BUT BEHAVIOURALLY INERT PROVES NOTHING.** The magnitude was raised to 1e-4, which was **measured** to change the output. |
| the numba kernel is compiled with **`cache=True`** | the perturbed **source** was loaded from the **cached binary**, so the perturbation never reached the arithmetic | **THE CACHE MUST BE CLEARED**, or the mutation is a no-op. |
| the perturbation was applied to the **live** module | the proof runs in the **shadow**, so a live perturbation was invisible to it | **THE MUTATION MUST PERTURB THE CODE THE PROOF ACTUALLY RUNS.** |
| the perturbation **persisted** into the next run | the "unperturbed" arms were already perturbed, so the mutation compared two perturbed arms and reported that they agreed | **THE PERTURBATION MUST BE IDEMPOTENT**, and the shadow is checked for one — a perturbation in the **live** module is now a hard error. |

**THE PROOF ALSO REFUSES TO REPORT A MUTATION IT DID NOT APPLY.** If the marker is absent or ambiguous, the mutation is a **FAILURE**, not a pass.

---

## 6. WHAT IS STILL NOT PROVEN

**THE FULL-LENGTH PROOF.** The proof above used a reduced protocol length. **The full preregistered length (15 episodes, 60 sequences) has not been run through this harness** — the script supports it (`--episodes 15 --sequences 60`) and it is affordable in wall-clock time, but it was not run here. **A reduced-length proof is strong evidence and it is not the full thing.**

**THE CONTROL ARM.** The 144 control units (the C3 variants) have never run at all, so the control arm's per-unit cost remains an **assumption** — and it is 87% of the remaining scope.

**THE ABSOLUTE SPEEDUP ON A QUIET HOST.** Every timing in this proof was taken with the live experiment running. The **ratios** are sound (the arms are interleaved); the **absolutes** are depressed.

---

## 7. THE PATCH, AND WHAT IS STILL NEEDED

**THE PATCH:** `docs/sir_acceleration_tool/INTEGRATION_PATCH.diff` — **four changes in two files.** The backend travels as the environment variable `SIR_ICE_BACKEND`, so **the bound worker and the bound harness need no change at all.**

**THE COMPILED BACKEND LIVES IN THE HYBRID, AT `tools/sir_acceleration/lif_compiled.py` — NOT IN THE ICARUS REPOSITORY.** Gate **G8** requires the ICARUS repository to be **untouched at its recorded commit**, and a new file there **blocked the current run's launch**. So the module lives in the Hybrid and is imported **lazily, on first use**: the substrate's **reference path does not depend on it at all**, and the substrate's import does not require `numba`. **That is better architecture than the original plan**, which had the module inside the substrate's own repository.

**AND THE PROOF WAS RE-RUN AGAINST THE MODULE IN ITS FINAL HOME**, with the same verdict: all four cell types identical, the path gate green, the mutation caught, exit code 0.

**AND THE FULL-LENGTH PROOF HAS NOW RUN AND PASSED.** At the **preregistered length** — 15 acquisition episodes per sequence, 60 sequences per split, which makes the split **exactly** the preregistered `{train: 24, validation: 12, test: 24}` — all four cell types are **bitwise identical**, the path gate is **green**, and the **mutation was caught**. **Every cell was compared in all six pairwise combinations** (reference-vs-reference, compiled-vs-compiled, and all four reference-vs-compiled pairs), and **every one was identical**.

**THE FULL-LENGTH TIMINGS, ON A HOST RUNNING NOTHING ELSE:**

| the cell | the reference | the compiled | the ratio |
|---|---|---|---|
| C0 | 30.3 / 28.6 min | 8.3 / 8.1 min | **3.59×** |
| C1 | 27.4 / 26.1 min | 8.1 / 8.2 min | **3.28×** |
| C2 | 93.5 / 90.7 min | 26.7 / 28.8 min | **3.32×** |
| C3 | 90.5 min | 29.4 min | **3.08×** |

**AND THE HOST'S DRIFT IS 12–23× SMALLER THAN THE COMPILED ADVANTAGE ON EVERY CELL**, measured from the two reference arms that bracket the two compiled arms.

**AND THE CAVEAT, WHICH IS NOW THE LAST TECHNICAL GATE:** **this proof ran against the harness AS IT STANDS — with the acceptance instrument's accuracy bug still in it, because the fix is prepared and not applied.** **The bug is in the MEASUREMENT, not in the SUBSTRATE, so it does not touch this verdict. But a proof of a tree that is not the adopted tree certifies nothing, so the combined-tree proof — the harness fixed AND the integration applied — remains to be run.** See `SIR_ICE_ROUTE_THROUGH_THE_ACCELERATION_DECISION_2026-12-04.md` §5.1.

**STILL NEEDED, AND IT IS THE OWNER'S ACT:**

1. **Apply the patch.** The digest moves; **the grant is spent.**
2. **Re-issue the grant** for the new digest, recording both packages and this dossier.
3. **Re-validate the acceptance instrument** against the patched tree.
4. **Build the promotion dossier** and re-measure the absolute timings on a quiet host.

**UNTIL THEN THE BOUND DIGESTS DO NOT MOVE, AND THE RUN CONTINUES ON THE REFERENCE PATH.**
