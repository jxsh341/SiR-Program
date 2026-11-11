# M1 Stage 3 — Independent Review of the Gate 1 Package

**Reviewer pass:** Hybrid-side independent review over the ACTUAL artefacts (source files, machine-readable JSON, the ten docs) — not the completion report. **No experiments were run.** Package under review: commit `f89ae9b` + the review amendments in this commit. Protocol: `M1-STAGE3-GATE1` v1.0.0.

## Verdicts

| review area | verdict |
|---|---|
| 1. Protocol consistency | **CONSISTENT** |
| 2. Experimental independence | **ADEQUATE — after adding the fresh-instance-per-unit rule (finding A below)** |
| 3. Capability attribution | **CONSISTENT** (B and E2E planning/reasoning attributed to the coordinator only, per OD-4(a)) |
| 4. Statistical adequacy | **ADEQUATE FOR FROZEN THRESHOLD VERDICTS ONLY — precision boundary now frozen (finding D below)** |
| 5. Acquisition safety | **CONSISTENT** (per-cue path only; entry-point allowlist; guard precedence; AST no-execution proof) |
| 6. Final Gate 2 readiness | **READY FOR INDEPENDENT REVIEW; Gate 2 remains NOT AUTHORIZED** |

## Findings examined (the reviewer's four issues)

### A. Experimental independence — finding confirmed and fixed in the protocol
Evidence from source, not assertion: `RealIcarusAssociativeMemory._load()` returns the cached `self._substrate` (`src/m1/real_icarus.py:81-83`) and `RealALSWorkingMemory._load()` caches `self._shim`. One adapter instance therefore holds one mutable substrate for life — seed values alone would NOT have established independent units if reps shared an adapter. The reference runner already does it right (`am` is constructed inside the seed loop, `src/m1/experiment.py:431-439`, fresh per seed, shared T1→T2 only within the unit under test). The frozen protocol now records the rule explicitly: **one fresh adapter instance per experimental unit** (new `RealIcarusAssociativeMemory` per acquisition rep; new `RealALSWorkingMemory(seed=500_000+i)` + new `RealIcarusAssociativeMemory` per task seed; T1→T2 sharing within a unit is the memory under test). Validator check `fresh_instance_per_unit_rule_present` PASS. Seed disjointness (blocks pairwise + vs. all historical spaces) PASS. Acquisition/probe streams separated; retrieval probes never counted as reps.

### B. Capability attribution — consistent
Grep over all Stage 3 docs finds no claim of ALS/Icarus reasoning. Criterion B's claim boundary states coordinator attribution (OD-4(a): explicit deterministic processor chosen for M1); journal events carry actor labels (`als` / `icarus` / `coordinator` / `environment`); the E2E integration-benefit claim requires ALS-only / Icarus-only / stateless ablations, so coordinator-only success cannot masquerade as integration. What the experiment can show: coordinator reasoning WITH real substrates in the loop; what it cannot: neural multi-step reasoning — stated.

### C. Adaptive learning interpretation — bounded correctly
Criterion D's primary endpoint is behavioural readout change over 8 independent acquisitions plus T2 behavioural use (criterion A), with learning-disabled, wrong-cue, innate-baseline and retention controls. Claim boundary: characterized GNG521-class regime only (OD-10(a)), n=1 exploratory, ALS episode-feature port-stepping an explicit limitation. The experiment measures changed retrieval behaviour within that regime — not general learning — and the docs say so.

### D. Statistical power — precision boundary now frozen
Exact CP widths computed and frozen into the prereg (`statistics.precision.cp_widths`): perfect n=5 → [0.478, 1.000] (width 0.522); perfect n=8 → [0.631, 1.000] (width 0.369); n=8 7/8 → [0.473, 0.997]. Verdict: n=5/n=8 support the pre-registered go/no-go thresholds (the env is deterministic per seed, so the sampled unit for D is the acquisition, n=8) but **cannot establish highly reliable performance** — the prereg now forbids reporting reliability estimates; reports must show threshold verdict + CI. Validator check `precision_block_matches_recomputation` PASS.

## Self-caught defect during this review
The first draft of the entry-point allowlist named `probe_retention`, which does not exist on the adapter (actual methods: `acquire`, `present_cue`, `erase`, `snapshot`, `restore`, `probe`, `acquire_location`, `retrieve_location`, `location_of`). Fixed to `acquire_location` / `retrieve_location` / `probe` before freeze; validator now pins the allowlist and excludes the full-drive `acquire` (`allowed_entry_points_per_cue_only` PASS).

## Validation state after review amendments
`ast-check` PASS (no execution path in generate/validate; subprocess allowlisted to read-only git). `validate`: **28/28 checks PASS, ALL_PASSED=True**, including the new fresh-instance, entry-point, and precision checks; `execution_authorized` still literally `false`; `results/m1_stage3/` still contains only the three protocol files — no experimental outcomes exist or were fabricated.

## Evidence boundaries (unchanged, re-verified)
Stage 2 verdict B preserved; reference A–E ≠ real-substrate A–E; Icarus n=8 report-only, raw JSON unrecoverable, authorization unresolved; ALS live inspection ≠ persistent memory/general reasoning; mapping demonstrated only in its characterized regime; coordinator reasoning explicit/deterministic; no general memory/reasoning claims; **Stage 3 has not been executed.**

## Recommendation
Gate 1 package is ready for independent review. Gate 2 execution remains gated on a separate explicit authorization after that review.
