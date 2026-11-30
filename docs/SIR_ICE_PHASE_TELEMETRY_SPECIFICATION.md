# SiR-ICE — PHASE-LEVEL TELEMETRY SPECIFICATION

**Status:** SPECIFICATION, frozen before implementation. **Date:** 2026-11-30.
**Owner directive:** phase-level telemetry is the next engineering priority. Its findings inform the development roadmap and the fundraising budget, because *"we need to know exactly what is consuming our computational resources before asking investors to finance more of them."*

**Why this exists.** The frozen cost model (`SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PERFORMANCE_ASSESSMENT.md` and `prototypes/sir_ice_cost_model.py`) located the bottleneck **by assumption and by isolated per-call probes**. The Hebbian investigation then measured the real thing and found the premise wrong by a factor that mattered: the index-map rebuild it had placed at ~73% of an armed trial's cost is **~3.4%** of the observed per-trial cost, and the optimisation that was exact and 38.7× on its hot function is worth **~0.6%** of the programme's wall-clock. The correction is recorded in `docs/SIR_ICE_COST_MODEL_CORRECTION_2026-11-30.md`.

**THE GOVERNING CONSTRAINT: telemetry must not change scientific behaviour.** It is observation-only. The decisive test is not "the tests pass" but **"the cell-run's evidence is byte-identical with and without it."**

---

## 1. What is measured

| stage | what is timed | where |
|---|---|---|
| **input preparation** | the ALS graph construction and the drive quantisation | `present_sequence` → `_to_als_graph`, `icarus_step`'s quantiser |
| **neural simulation** | the substrate's trial call | `present_sequence` → `icarus_step` |
| **plasticity** | **not separable at the integration boundary** — see §2 | offline paired probe |
| **ALS processing** | the ALS's forward pass and its backward/training pass | `present_sequence` → `als_step` |
| **adapter operations** | the encode/decode around the substrate call | `present_sequence` → the driver |
| **checkpointing** | serialisation (save) and restoration (load), separately | `checkpoint` / `pristine_checkpoint` / `restore` / `restore_in_fresh_process` |
| **verification** | hashing, state-identity computation, receipts and endpoint computation | the end of `run_cell_run` |
| **coordination** | the inter-process overhead of the fresh-process restore | the subprocess spawn in `restore_in_fresh_process` |
| **storage** | the writes of the evidence files and their byte counts | the `write_text` calls in the cell-run |
| **resource state** | peak and average RSS, CPU utilisation, disk I/O | sampled at phase boundaries, **never inside the hot loop** |

### 1.1 Both clocks, always

Every timed stage records **wall-clock** (`time.perf_counter`) and **CPU** (`time.process_time`), because they answer different questions: wall-clock is what a deadline sees, CPU is what a core is charged. A stage that is I/O-bound has a large gap between them; a stage that is compute-bound has almost none. That gap is itself one of the most useful diagnostics the telemetry produces.

### 1.2 Resource accounting

- **peak and average RSS** for the worker process, sampled at phase boundaries;
- **CPU utilisation** — the process's CPU time against its wall time;
- **disk I/O** — bytes written, counted at the point of writing;
- **process-level overhead** — the coordination stage, measured separately from the restoration it performs.

### 1.3 MEASURED versus ESTIMATED

Every number the telemetry emits is **MEASURED** and carries its own provenance: the stage, the call count, the wall total, the CPU total, and the host's identity. **The telemetry emits no estimates and no projections.** A projection is a separate artefact, computed afterwards from measured totals, and it must name the unit mix it assumes.

---

## 2. What the in-run telemetry cannot measure, and how that gap is closed honestly

**Plasticity is not separable from neural simulation at the integration boundary.** The substrate's `run_trial` (learning) and `step` (no learning) are two paths through the same call, and the internal split is not exposed by the substrate's API. Measuring it by differencing an armed cell against a disarmed cell would be an **estimate**, and this specification does not accept estimates where a measurement is available.

**The gap is closed by a SEPARATE, OFF-LINE probe** that never touches the experiment:

- it runs the **real** substrate with **paired** armed and disarmed trials on identical inputs and seeds, in a bounded number of trials;
- it reports the **measured** per-trial difference between the two paths as the plasticity cost;
- it runs **outside** the scope root, writes **no** cell-run, and is **never** counted against the authorisation's scope;
- it is a **measurement instrument**, not an experimental condition, and its results are labelled as such.

So: the in-run telemetry measures the substrate call as a whole; the offline probe decomposes it. **Both are measurements; neither is an estimate, and the two are never conflated.**

---

## 3. Where the telemetry lives, and why

**Inside `prototypes/sir_ice_harness.py`, which is authorization-bound.** A new module would be a new file outside the binding set, and the binding set is exactly where the code that runs inside the executed path must be anchored. Keeping the telemetry inside an already-bound file gives it the anchor without changing the package's shape.

**In a SEPARATE FILE, never inside `cell_run.json`.** The telemetry is written to `telemetry.json` in the cell-run's own output directory. Two consequences, both required:

1. **`cell_run.json` stays byte-identical with and without telemetry.** That is what makes the §5 test possible at all — and it is what keeps the evidence format, the evidence hashes and the ledger's binding to the artefact unaffected by instrumentation.
2. The telemetry is an **operational** artefact, not a **scientific** one, so it belongs beside the evidence rather than inside it.

## 4. The schema

```json
{
  "schema": "sir-ice-phase-telemetry-v1",
  "the_run": {"cell": "C3", "seed": 0, "restart": 0, "pid": 12345,
              "the_host": {...}, "the_python": "..."},
  "the_stages": {
    "input_preparation": {"n_calls": 60, "wall_s": 0.41, "cpu_s": 0.38,
                          "the_mean_wall_s": 0.0068, "bytes_written": 0},
    "substrate_trial":   {"n_calls": 2175, "wall_s": 15590.2, "cpu_s": 15580.1, ...},
    "als_forward":       {...}, "checkpoint_serialise": {...},
    "checkpoint_restore": {...}, "coordination": {...},
    "verification": {...}, "storage": {...}
  },
  "the_resource_samples": [
    {"at": "P1_end", "rss_bytes": 812345678, "rss_peak_bytes": 840123456,
     "cpu_s": 1200.4, "wall_s": 1240.9, "cpu_utilisation": 0.968}
  ],
  "the_totals": {"wall_s": 15659.0, "cpu_s": 15580.1},
  "the_provenance": "MEASURED - every value in this file was observed in this run"
}
```

**Every stage entry carries `n_calls`.** A stage measured once and a stage measured 2,175 times are not comparable, and a profile that does not say which it is will mislead exactly as the old cost model did.

## 5. THE ACCEPTANCE TEST — byte-identical evidence

The specification is satisfied only when this passes:

1. Run one cell-run with telemetry **disabled** and one with it **enabled**, on the same configuration, the same driver and the same seed.
2. Assert `sha256(cell_run.json)` is **identical** between the two.
3. Assert every other artefact the cell-run writes is identical.
4. Assert the telemetry file exists in the enabled run and does not exist in the disabled run.
5. Assert the enabled run's stage totals are internally consistent: the sum of the stages' wall time is ≤ the run's total wall time, and no stage is negative.

**A test that cannot fail is not a test**, so the acceptance test itself must be mutation-tested: with the telemetry's write suppressed, and with a stage's timer removed, the test must fail.

## 5a. THE TWO OUTPUTS, AND THEY MUST NEVER BE CONFLATED

A cell-run produces **two distinct artefacts**, and they are different kinds of thing:

| artefact | kind | what it is evidence about |
|---|---|---|
| `cell_run.json` | **SCIENTIFIC EVIDENCE** | the preregistered hypotheses: the endpoints, the ledger, the receipts, the probes |
| `telemetry.json` | **ENGINEERING EVIDENCE** | the programme: where the computational resources went |

**No telemetry value may enter an endpoint, an analysis, or a claim about what the experiment demonstrated.** A cost profile is not a finding about cognition.

This is not a formality. The failure mode is specific and foreseeable: a timing value makes a *story* — "the learning cells are slow because of X" — that a fact about the experiment does not. The separation is kept at the level of the **file**, so the engineering evidence can be collected, versioned and quoted without ever entering the scientific record, and so the scientific evidence's format and hashes are untouched.

The telemetry artefact declares its own kind in its own header, so that a file found on disk months later cannot be mistaken for experimental evidence.

## 6. What the telemetry must NOT do

- it must not touch the substrate's inputs, seeds, RNG state, or parameters;
- it must not alter the order of any operation;
- it must not sample resources inside the hot loop (the sampling cost would distort the very thing being measured);
- it must not write inside `cell_run.json`;
- it must not count against the authorisation's scope — it writes no `cell_run.json` and lives inside the unit's own directory;
- it must not be enabled or disabled by an environment variable, because the executed path's behaviour must not depend on ambient state. The switch is an explicit constructor argument whose default is **on**.

## 7. What this delivers, and what it does not

**Delivers:** a measured, per-phase cost profile of a real cell-run at the frozen parameters, on the real substrates, with both clocks and the resource accounting — from which the roadmap and the fundraising case can be built on evidence.

**Does not deliver:** a projection of the programme's total cost until the profile has been taken on a **real** cell-run at the frozen parameters and at least one of each cell type. The first such profile is the next engineering milestone after this specification's implementation.

**Does not resolve:** the ALS restoration defect, the C2 verifier defect, the memory guard, the disk headroom, or the authorisation. Those are independent, and the telemetry changes none of them.
