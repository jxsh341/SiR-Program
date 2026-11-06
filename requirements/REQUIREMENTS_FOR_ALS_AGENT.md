# REQUIREMENT FOR THE ALS DEVELOPMENT AGENT

**From:** Hybrid Integration Prototype
**Repository:** `C:\Users\user\Artificial Learning System\artificial_cns`
**Date:** 2026-11-06
**Status:** REQUEST — nothing has been changed in the ALS repository.

This document states one requirement. It does not ask for a redesign, and it
does not ask for any change to the ALS's architecture, learning rule, or
experimental results.

---

## REQ-ALS-1 — an external activity input port

### The need

The Hybrid Integration Prototype connects ALS and Project Icarus through a
translation layer (`src/integration/als_icarus_adapter.py`). One of its two
channels carries Icarus's neural activity back into the ALS.

The adapter delivers that activity as `graph.metadata['icarus_activity']` —
deliberately, so the ALS's own node features are **not** modified and the ALS
remains free to ignore it.

### The measured problem

The ALS does not read it.

- `grep -rn "icarus_activity" src/` → **no matches**.
- `grep -rn "metadata" src/` → matches only in the data loaders, the
  perturbation helpers and the schema definition. `GraphEncoder.forward`
  reads `node_features`, `edge_index`, `edge_features`, `node_mask` and
  `batch` — and nothing else.
- `data/schema.py` documents the field as "Free-form dictionary (kept out of
  the tensor interface)".

**Measured consequence**, from `prototypes/real_substrate_readiness_probe.py`
in the Hybrid Prototype:

```
real_als_params_total                : 21
real_als_params_with_nonzero_grad    : 21   <- the ALS trains fine
adapter_params_with_nonzero_grad     : 0    <- the activity encoder is inert
```

The `ActivityEncoder` is trained against a gradient that never arrives. The
reverse channel is a no-op against the real ALS.

### What is being asked

A **documented, optional way for the ALS to consume an external continuous
activity signal**, with the same guarantees the ALS already gives its other
inputs. Concretely, one of:

1. **A first-class field on `GraphData`** — e.g.
   `activity_features: Tensor | None = None`, of shape `[N, F_act]`, carried
   through `validate()`, `to()` and the data loaders, consumed by the encoder
   when present and ignored when absent; or
2. **A documented metadata convention** — the ALS states that a specific
   metadata key is a supported input, the ALS's encoder consumes it when
   present, and the convention is covered by a test.

Either is acceptable. The requirement is the **capability and the
contract**, not the mechanism.

### Constraints the ALS's own architecture imposes

- The ALS's input width is currently fixed at construction
  (`GraphEncoder(in_dim=...)`). Option 1 must not silently change that width
  for existing models; the activity width should be optional and
  zero when unused.
- **Node identity must be preserved.** The activity arrives per node, not
  pooled. The ALS's encoder already returns per-node embeddings `[N, H]`, so
  this fits its design.
- The activity must be **additive to the ALS's own features, not a
  replacement for them**. Concatenating onto `node_features` would break any
  ALS with a fixed input width, which is why the adapter uses a separate port.
- **The ALS's learning remains untouched.** The activity is an input; the ALS
  learns from it with its own BPTT as usual.
- **Additive only.** Existing experiments, frozen harnesses and historical
  results must remain bit-identical when the port is unused — the same
  discipline `fly/api.py` itself follows.

### What the Hybrid Integration Prototype will do

- Provide the adapter-side implementation and the ALS-side shim.
- Supply a contract test that fails on the current ALS and passes once the
  port exists.
- Not modify the ALS repository.

### Verification that closes the requirement

The probe's `adapter_params_with_nonzero_grad` goes from **0 to > 0**, and
the ALS's own test suite stays green with the port unused.

### A PROVEN REFERENCE IMPLEMENTATION IS INCLUDED (2026-11-06)

`requirements/reference/ALS_activity_port.patch` — 86 lines, two files, and
every claim below is **PROVED**, not asserted
(`prototypes/verify_req_als_1.py` → `prototypes/results/req_als_1_proof.json`):

| claim | result |
|---|---|
| **Additivity** — the ALS's own test suite is unaffected | **126 passed** before, **126 passed** after (run against COPIES of the repository; nothing was written to the ALS repository) |
| **Consumption** — the ALS's representation depends on the activity | max change **1.1663**; the port is not inert |
| **Learnability** — gradients reach the activity projection | **non-zero** on every `activity_proj` parameter |
| **Optionality** — a graph with no activity works unchanged | yes, logits `[1, 2]` |
| **Input width unchanged** | the projection is created only when `activity_dim > 0`, so an existing model keeps exactly its parameters |

The change is minimal: `GraphData` gains `activity_features: Tensor | None`
carried through `validate()` and `to()`; `GraphEncoder` gains an optional
`activity_dim` and **projects the activity and ADDS it after `input_proj`**.
Adding after the projection (rather than concatenating before it) is what
keeps the input width fixed — the constraint stated above, satisfied by
construction.

**Four of the ALS's test files were excluded from the additivity run**
(`test_coupling_rescue.py`, `test_curriculum_study.py`,
`test_readout_diagnostics.py`, `test_training_smoke.py`): they import
`pandas`, which is not in this environment, and a pandas collection error
aborts the whole pytest run. They were excluded **identically** in both
copies, so the comparison is exact; the 126 tests that do run are
unaffected. They should be run in the ALS's own `gpu_env`, which has
pandas.

**This patch is a proposal, not an application.** It has not been applied
to the ALS repository, and the ALS development agent owns that decision.
