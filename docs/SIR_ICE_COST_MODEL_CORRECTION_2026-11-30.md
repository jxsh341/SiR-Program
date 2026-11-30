# SiR-ICE — COST MODEL CORRECTION

**Status:** a CORRECTION to the engineering record, not an updated estimate. **Date:** 2026-11-30.

> **This document supersedes a claim, and it does not rewrite the document that made it.** The claim is left standing in its original file, with this correction named beside it. A superseded assumption that is quietly edited is an assumption nobody can audit; a superseded assumption that is explicitly corrected is a lesson the programme keeps.

---

## 1. What was claimed

`SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PERFORMANCE_ASSESSMENT.md` §1 listed the **Hebbian index-map rebuild** as **bottleneck #1** of the SiR-ICE workload, at **0.307 s per learning-armed trial**, with the confidence recorded as **"high (repeated, consistent)"**. `prototypes/sir_ice_cost_model.py` encodes the same figure in its `MEASURED` table and builds the whole 240-unit envelope from it.

The consequence of that ranking, as it was carried into the programme's planning: **the index-map rebuild was treated as the dominant cost of the experiment** — the thing to optimise first, and the thing whose optimisation would materially shorten the programme. The O6 item in the performance assessment's optimisation shortlist is written on exactly that premise.

## 2. What was measured

The optimisation of that rebuild was carried out **independently of the experiment** (2026-11-30), in a scratch copy of the substrate, with the repository left untouched. The measurement is in `O6_HEBBIAN_EQUIVALENCE_DOSSIER.md` (this directory) and the patch in `o6_hebbian_patch.diff`.

| quantity | the prior assumption | the measurement | the correction |
|---|---|---|---|
| the index-map rebuild, per call | 0.307 s (measured in isolation — **this was always right**) | 0.2504 s steady-state | the per-call figure stands |
| the rebuild's share of an armed trial's cost | **~73%** (the cost model's implied share) | **~3.4%** of the **observed** per-trial cost | **the share was wrong by ~20×** |
| a stimulated trial | 0.114 s | **~7.2 s amortised per trial** in a real cell-run at the observed rate | **the per-trial cost was understated by ~63×** |
| the whole 240-unit envelope | ≈19.7 h CPU (96 units) / ≈147 h wall (240 units) | the observed 11-unit rate projects **≈261 h wall** at 4 workers; the programme's CPU is ≈1,044 worker-hours | the envelope was **understated by ~1.8×** |
| the optimisation's programme effect | "potentially dominant" | **≈5.9 worker-hours ≈ 0.6% of the programme** | the optimisation is **exact and nearly irrelevant to the wall-clock** |

**The per-call number was always correct. The SHARE was the assumption, and the share was wrong.**

## 3. The correction, stated precisely

1. **The bottleneck ranking in the performance assessment is SUPERSEDED.** The index-map rebuild is not the dominant cost of SiR-ICE. It is a real, measurable, and now **removed** cost worth ~3% of a learning cell's CPU.
2. **The cost model's per-trial figures do not describe the observed regime.** Its 0.114 s stimulated trial against an observed ~7.2 s amortised per trial is a **63× discrepancy**, and the model's basis for it is not established anywhere in the artefacts.
3. **The programme's envelope is not known.** Two projections exist — the readiness report's 147 h and the observed rate's ≈261 h — and they differ by 1.8×. The first 11 units were cheaper than the 240-unit mix (6 of 11 learning-armed against 48 of 240), so the truth is bounded by the two and not yet pinned. **Any figure quoted from now on must say which projection it is and which unit mix it assumes.**
4. **The cost profile — where the time actually goes — is UNKNOWN.** It has never been measured at the frozen parameters on the real substrates. That is the gap this correction creates, and it is the reason the next engineering priority is telemetry.

## 4. The engineering result, kept separate from its impact

**The optimisation is a validated engineering result and is retained as one.** The evidence is unusually strong, and it was independently re-verified:

- identical per-trial weight hashes, identical full sha256 of indptr+indices+data, identical spike counts, identical cue-only retrieval (0 Hz before; 83/82/79 Hz after, retrieved);
- exported matrices **byte-identical field-by-field** (indptr, indices, data, shape, nnz, dtypes);
- identical behaviour after `reset()`, checkpoint restoration, erasure, and a deliberate structural change;
- the substrate's suite **332 collected / 332 passed** on both the original and the optimised tree; the claim audit reports **0 failures**; the phase-4 close-out audit output is **byte-identical** between the two trees;
- the patch touches **no arithmetic, ordering or semantics line** — the delta fold, the V_CLIP clipping and the reconstruction are the original code;
- the one real hazard (a rule instance seeing a different matrix structure via `TrainingRun.load` with an externally supplied matrix) is closed by keying the cache on the structure, so it **cannot go stale silently**.

**And its programme impact is ~0.6%.** Both facts are true, and both must be reported. A validated optimisation and a useful optimisation are different things: this one is the former, and it would have been the latter if the cost model had been right.

**It is NOT adopted.** Adoption requires the Icarus substrate owner's sign-off, a numerics-equivalence gate in CI, review of the patch, and a fresh authorisation covering the modified file. **The evidence above was collected independently of that authorisation, and stays independent of it.**

## 5. What must not appear in investor-facing material

- **The ~73% bottleneck share, or any statement that the index-map rebuild dominated SiR-ICE's runtime.** It did not.
- **The 5.7 h, 19.7 h or 147 h envelopes presented as the programme's cost.** They are superseded projections from a model whose basis is contradicted by the observed rate.
- **Any optimisation quoted as "38.7× faster" without the 0.6% context.** The speedup is on the hot function; the hot function is not the programme.
- **Toy-system or single-cell timings presented as the programme's cost.** The 240-unit manifest is 96 experimental + 144 control, and the control arms differ in what they exercise.

## 6. The principle this establishes

**Optimise on measured computational evidence, not on assumptions about where the bottleneck ought to be.** A cost model is a hypothesis about where time goes, not a measurement of it. This one was built from timed probes of the real paths, which is the right method — and it still produced a wrong answer to the question that mattered, because a per-call measurement was silently promoted to a share of the whole.

The corollary is procedural: **before approving another optimisation project, measure the cost profile.** That is what phase-level telemetry is for, and its specification is `docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md` — frozen **before** the implementation, because a specification written after the implementation is a description, and because the telemetry must not change scientific behaviour, which can only be guaranteed by a criterion fixed in advance.

## 7. What this correction does NOT change

- The frozen scientific design, the preregistration, the frozen parameters, the endpoints, or the analysis.
- The authorisation state. The fifth grant is spent and a sixth is required; this correction is one more reason the package must be rebuilt, and it adds no requirement of its own.
- The two outstanding blockers — the acceptance instrument's defects (corrected, §D65) and the sixth grant (the owner's act).
- Any experimental evidence. No endpoint has been analysed and no result is claimed.
