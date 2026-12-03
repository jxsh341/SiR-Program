# SiR-ICE: THE ACCELERATION BACKEND INTEGRATION PLAN (OFFLINE PREPARATION)

**Date:** 2026-12-03
**The kind of evidence this is:** AN ENGINEERING PREPARATION DOCUMENT. No bound file has been changed, and nothing here has been executed against the live experiment.
**The purpose:** make adoption of the compiled backend a SHORT, LOW-RISK step when the current run completes, rather than a 1-3 day project. Everything below is preparation that can be done while the run continues, because it changes no bound file and consumes no experiment compute.

## 1. WHY THE ORDER IS BLOCKED

The seal records each bound file's digest at execution start and the post-execution reconciliation compares against it. **Changing a bound file while the run is live invalidates the run's own evidence.** So the integration must be applied AFTER the run completes. Preparation is not blocked; application is.

## 2. THE APPLICATION ORDER

| order | the step | the bound status | the risk |
|---|---|---|---|
| 1 | **Confirm the run's reconciliation**: recompute all 47 bound digests against the seal, and reconcile the ledger against the scope. | read-only | none |
| 2 | **Apply the integration patch** to the bound files listed in §3. | **BOUND - the digest moves** | the grant is spent; a re-issue is required |
| 3 | **Re-issue the grant** for the new package digest, recording both packages and the dossier's proof that the outputs are identical. | the authorisation | a mechanical cycle, done before |
| 4 | **Run the in-harness equivalence script** (§4) against the new package. | offline | the real test of adoption |
| 5 | **Re-validate the acceptance instrument**, including its own mutation proof. | bound | a check that cannot fail is not a check |
| 6 | **Build the promotion dossier** from the equivalence result, the cost profile and the re-validation. | offline | the authority gate |
| 7 | **Re-measure the absolute timings on a quiet host.** | offline | the absolute numbers were taken under load |

## 3. THE PATCH, BY FILE

### 3.1 `ICARUS/fly/dynamics/lif.py` - the substrate's dynamics

**Do NOT replace the reference implementation.** Add a backend selection alongside it, defaulting to the reference:

- Keep `simulate_lif(...)` as the reference path, byte-identical to today.
- Add `simulate_lif_compiled(...)` (the fused compiled trial, as proven in `tools/sir_acceleration/sir_acceleration.py`).
- Add an explicit `backend: str = "reference"` parameter, with `"compiled"` as the only alternative. An unknown value raises, never falls back silently (R3).
- The compiled path must consume the same random stream, in the same order and the same sizes (pre-drawn from the same Generator).
- The compiler is forbidden from reassociating the reduction: no fast-math, no FMA contraction, and the reference's expression forms are preserved.

### 3.2 `ICARUS/fly/api.py` - the substrate's call site

- Pass the selected backend through `_run(...)`, defaulting to the reference.
- The substrate's call site is otherwise untouched, so the standalone equivalence proof transfers directly.

### 3.3 `SIR program/src/integration/icarus_real.py` - the driver shim

- Expose the backend selection to the harness, again defaulting to the reference.
- Do NOT change the shim's lifecycle, boundary or learning-control semantics.

### 3.4 The plasticity

- The compiled `apply` (the binary-search index lookup and the reference's update expressions) may be integrated alongside the reference, but it is **optional and low value**: the pending map is empty in the real protocol, so the index-map rebuild does not execute.

### 3.5 What must NOT be in the patch

- Any change to the preregistration, the endpoints, the protocol, the trial counts, the drives or the seeds.
- Any change to the acceptance criteria.
- Any new dependency on a packaged-app binary (the gate's git-execution failure on 2026-12-02/03 is the precedent).

## 4. THE IN-HARNESS EQUIVALENCE SCRIPT (to write before application)

The standalone proofs are not the harness proof. After application, run the real SiR-ICE protocol with the reference and the compiled backend, comparing artefacts at every cell type (C0, C1, C2, C3), and require **bitwise-identical artefacts**.

The script must be **interleaved** (one trial each, alternately), because a sequential measurement on a shared host is invalid - the live experiment's load changes underneath it, and the reference arm's own time doubled between two sequential runs.

The comparison must cover:

- the weight matrix hash after every trial;
- the spike counts and the spike times;
- the final weight matrices, compared as sparse arrays (never densified);
- the preregistered endpoints;
- a **mutation proof** of the acceptance instrument itself: a deliberately perturbed compiled path must be flagged, classified and refused.

## 5. THE ROLLBACK

- The patch is a bound-code change, so the rollback is a revert of the commit, a return to the previous package digest, and a fresh grant.
- **No unit is ever re-dispatched merely because a backend changed.** The consumed set is derived from the completed records, and a unit that completed is never re-run.
- If the equivalence fails at step 4, **do not adopt**. Record the failure in the dossier and remain on the reference path; the completed units remain valid under the previous package.

## 6. WHAT IS STILL UNKNOWN

- Whether the in-harness artefacts are byte-identical (step 4 is the proof that decides adoption).
- The absolute speedup on the real protocol, on a quiet host.
- The 144 control units' per-cell cost - to be measured in the gap after the experimental arm, not while the run is live.
