# M1-STAGE3-V5.1 — Design

**Protocol:** M1-STAGE3-V5.1 · **Status:** DRAFT — not frozen, not authorized · **Date:** 2026-11-16
**Supersedes:** M1-STAGE3-V5 (the authorized V5 execution was an implementation failure; no hypothesis was tested)

---

## 1. The scientific question — unchanged, narrowed

> Does trained ALS state provide causally useful, content-specific memory that enables successful task completion when the relevant information is unavailable through ordinary perception or the environment?

**What a positive result would mean.** Meaningful evidence for a **particular memory contribution within the integrated system**. It would **not**, by itself, demonstrate multi-step general reasoning, unified cognition, or AGI.

**What each arm is for:**

| Arm | Distinguishes |
|---|---|
| `e2e-md` (A1) | the complete system's performance |
| `e2e-md-als-off` (A2) | performance **without ALS** |
| `e2e-md-als-blanked` (A3) | performance **without accessible memory at retrieval** |
| `e2e-md-als-shuffled` (A4) | performance **with shuffled associations** |
| `e2e-md-no-perturbation` (A5) | performance **without perturbation** |
| `e2e-md-icarus-only` (A6) | the contribution of **Icarus-carried memory** |
| `e2e-md-stateless` (A7) | the relevant **experimental controls** |

The V5 formulation of the question — "does trained ALS memory make a measurable, causally necessary contribution to successful integrated cognition when the information cannot be obtained from the objective, the environment representation, or the coordinator alone?" — remains the underlying design constraint; the narrowed wording above is the owner's adopted phrasing for the scientific interpretation (owner directive, 2026-11-16).

**V5 did not answer this question.** Its execution was an implementation failure: the ALS was untrained, no decoder was attached, and the acquisition phase was circular. V5.1 repairs the wiring so that the question can be asked properly.

> **Resist the temptation to read successful wiring as successful cognition.** G7 establishes that the experiment *can test* the hypothesis. It does not establish that the hypothesis is true.

---

## 2. What changed and what did not

V5.1 is a **wiring correction**, not a redesign.

| | V5 | V5.1 |
|---|---|---|
| Arms | 7 (A1–A7) | **7 (A1–A7) — identical** |
| Units | n = 8/arm, 56 total | **n = 8/arm, 56 total — identical** |
| `readback_delay` | 6 | **6** |
| `r_sense` | 1 | **1** |
| `recovery_step_budget` | 40 | **40** |
| Primary endpoint | `md_complete` | **`md_complete` — identical** |
| Statistics | McNemar exact, paired by seed, two-sided α = 0.05, b ≥ 6 of 8; Clopper-Pearson 95% CI per arm, no pooling | **identical** |
| Decision rules | as preregistered | **identical** |
| Seed allocation | arm *a* uses env seeds `210+a*10 … 210+a*10+7`; ALS seed `42 + a*100 + i` | **identical** |
| ALS checkpoint | frozen adapter (never loaded one) | **the delivered trained checkpoint, hash-bound** |
| Decoder | none | **the G3-fitted decoder, hash-pinned** |
| Discovery | circular | **perception-based (sensing)** |
| Gates | 6 (G1–G6) | **7 (G1–G7)** |

**No additional arms. No sample-size change. No endpoint change. No new research phase.**

---

## 3. The task

GridFetch. The agent starts in the upper half, must find the key, open the door, locate the resource in the lower half, pick it up and deliver it to the goal.

### 3.1 Information hygiene (unchanged from V5)

- `objective()` exposes goals and constraints, **not** hidden resource coordinates.
- `known_grid()` exposes only what the agent has legitimately observed.
- Resource locations are not reachable through planner inputs, debug metadata or scenario configuration.
- The environment retains its ground truth for scoring; the cognitive system has no access to it.

**G1** verifies this by probing every channel the cognitive system can reach.

### 3.2 The two-phase structure (the D3 repair)

```
┌── PHASE 1: ACQUISITION ─────────────────────────────────────────────┐
│  read-back : DISABLED (als_readback = None)                         │
│  discovery : the agent SENSES its neighbourhood (r_sense = 1);       │
│              the resource enters its OWN belief map                 │
│  encode    : the perceived cell -> ALS, via the native cue protocol  │
│  ends at   : the discovery (perceived cell), NOT the encode          │
└──────────────────────────────────────────────────────────────────────┘
                    │  checkpoint (state-interface boundary)
                    ▼
┌── PHASE 2: TEST ────────────────────────────────────────────────────┐
│  read-back : ENABLED — the G3-fitted decoder is attached             │
│  perturbation : P1-memory invalidates the belief about the cell;    │
│                 the location is withheld                             │
│  recovery  : the agent must RETRIEVE the location from ALS to       │
│              reach the resource and complete the task                │
└──────────────────────────────────────────────────────────────────────┘
```

The end condition is the **discovery**, not the encode, so it is identical in every arm — including the arms with no ALS, where there is nothing to encode.

### 3.3 The legitimacy qualification

The discovery input must be information legitimately available to the system. It is:

> the resource cell as a **perceived world feature**, obtained through the task's own `sense` action, recorded in the agent's own belief map.

It is **not** an oracle, not a privileged channel, not environment metadata, and not a world-derived coordinate. In the test phase the belief is invalidated, so the ALS read-back is the only remaining source of the location — which is what makes the memory causally necessary.

---

## 4. The ALS read-back

### 4.1 The substrate

The ALS's **delivered trained base checkpoint**:

```
path   C:/Users/user/Artificial Learning System/artificial_cns/results/base/seed_000/checkpoint.pt
sha256 75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483
100 nodes, 16-dim node features
```

Loaded and restored exactly (strict state-dict check) and **hash-bound**: a different checkpoint is refused.

### 4.2 The addressing

The trained ALS was trained in its own cue regime — a cue prototype in the observation's cue channels, marker channels clean, read back after N blank delay steps. Under that protocol a location occupies a cue slot and the identity decodes at 1.000 (delay 0–2), 0.953 (3), 0.891 (5–6) against a 0.125 baseline.

A flat one-node feature vector measures **0/8 at every horizon**. It is the **addressing**, not the substrate. V5.1 therefore uses the ALS's native cue protocol end-to-end, with the frozen codebook G3 fitted. The encode and the decode share one codebook, and the adapter verifies the supplied row against it.

### 4.3 The decoder

The **G3-fitted ridge decoder**, loaded from the gate result and hash-pinned:

```
decoder_sha256 852838583b7bf80957e1f1fa2a8c6cf1fa545d866df56930b2ae35fe614e91b5
candidate      C5
configuration  CFG-TRAINED
delay          6
threshold      0.0
held-out accuracy 1.0 over 448 instances; baseline 0.071
```

The candidate list, measurement definitions, separation and stability requirements and the tie-break order were frozen before calibration. The selected quantity was fixed before any experimental seed was accessed. **If no candidate qualifies, G3 fails.**

---

## 5. The seven arms

| Arm | ALS | Icarus | Perturbation | Purpose |
|---|:--:|:--:|:--:|---|
| **A1** `e2e-md` | on | off | both | the memory-dependent condition |
| **A2** `e2e-md-als-off` | off | off | both | memory absent → degradation expected |
| **A3** `e2e-md-als-blanked` | on, blanked at retrieval | off | both | memory present but erased at retrieval |
| **A4** `e2e-md-als-shuffled` | on, donor state | off | both | memory present but naming the wrong cell |
| **A5** `e2e-md-no-perturbation` | on | off | none | control — not evidence of recovery |
| **A6** `e2e-md-icarus-only` | off | on | both | cross-substrate comparator |
| **A7** `e2e-md-stateless` | off | off | both | no memory at all |

**A6 is interpreted narrowly.** An ALS-vs-Icarus difference can help distinguish an ALS-specific contribution from a general memory effect, but it does **not** establish that ALS is generally superior. The claim stays bounded by the tested task, implementation and conditions. A non-significant A1-vs-A6 contrast is **not** evidence of equivalence.

**A3 and A4 must not be silently inert.** A3 blanks the ALS state at the retrieval moment; A4 restores a donor state captured at another seed's encode — present and non-empty, but naming the **wrong** cell.

---

## 6. Endpoints

### Primary: `md_complete`

Requires **all** of:

- `complete_after_perturbation`
- `memory_readback_used`
- `recovered_after_perturbation`
- `journal_chain_valid`
- `no_error_events`
- `repeated_completed_actions == 0`

**Derived from the recorded endpoints block only — never from the unit status.** (Frozen finding F1: the V5 executor treated the unit status as the scientific endpoint, which would have let a unit that failed for the wrong reason still count.)

### Statistics

McNemar exact, paired by seed, two-sided α = 0.05, requiring b ≥ 6 of 8 concordant pairs. Clopper-Pearson 95% CI per arm, no pooling. The minimum attainable two-sided p at n = 8 is 0.0078125.

### Decision rules

The preregistered rules in `results/m1_stage3_v51/preregistration.json` are carried forward unchanged from V5.

---

## 7. The seven mandatory gates

| Gate | Asserts | Status |
|---|---|---|
| **G1** | no hidden coordinate is reachable from the cognitive system | PASS |
| **G2** | the memoryless system fails within the recovery budget (0/8) | PASS |
| **G3** | the ALS read-back distinguishes the relevant memory conditions; C5 under CFG-TRAINED qualifies | PASS |
| **G4** | the post-perturbation state is solvable by at least one valid policy (4/4 oracle runs complete) | PASS |
| **G5** | the arms produce different trajectories (3/3 calibration seeds differ) | PASS |
| **G6** | every arm persists every diagnostic field | PASS |
| **G7** | **the complete causal pathway works, through the production pathway** | PASS |

**A failed gate means no progression**: no freeze, no review, no authorization, no execution.

### G7 in detail

G7 calls the **production runner** `run_arm_unit_v5` on the **real arm `e2e-md`** with a **calibration seed**, and reads ten assertions out of that unit's own recorded evidence:

1. `trained_checkpoint_loaded` — the unit's checkpoint hash == the frozen hash
2. `decoder_attached_and_operational` — the decoder and codebook are present and sized
3. `acquisition_reaches_resource_without_memory` — the acquisition phase reached the resource with the read-back **disabled**
4. `encoding_event_recorded` — an encode event exists, addressing `native_cue`
5. `encoded_cell_is_the_resource` — the encoded cell == the truth cell
6. `readback_returns_valid_value` — the read-back returns a value with a margin
7. `readback_decodes_the_true_cell` — the decoded cell == the truth cell
8. `readback_influences_action_selection` — the target is `[4,4]` **with** the read-back and `None` **without** it
9. `action_verified_against_ground_truth` — the coordinator's target == the environment's truth
10. `oracle_not_used_in_production_unit` — no oracle instrument was involved

**G7 does not re-implement an episode.** A separately implemented calibration pathway would test a path the experiment never takes — which is how the V5 defects survived the V5 gate suite.

### The ORACLE instrument

G4 and G5 use an ORACLE read-back that answers with the **true** resource cell — it stands in for the best possible memory, so that G4 measures only whether the post-perturbation state is solvable at all.

It is **unreachable from an experimental arm**, by three independent guards:

1. the production runner **raises** if the loaded read-back is an ORACLE;
2. the coordinator answers an ORACLE only under an explicit `allow_oracle=True` opt-in, which only the gate scripts set;
3. every episode records `oracle_instrument_used`, so an arm carrying one would be visible in the record.

---

## 8. Evidence and version separation

| | V5 | V5.1 |
|---|---|---|
| Frozen package | `results/m1_stage3_v5/` | `results/m1_stage3_v51/` |
| Gates | G1–G6 | G1–G7 |
| Execution dir | `results/m1_stage3_v5/execution/` — **immutable** | `results/m1_stage3_v51/execution/` — not created |
| Authorization record | `authorization/v5_execution_authorization_2026-11-16.json` | **none — not created** |
| Classification | authorized execution, implementation failure, **no hypothesis tested** | corrected implementation, **not frozen, not authorized** |

V5's evidence is not overwritten, repaired, reinterpreted or merged with V5.1's. V4's historical evidence is untouched.

---

## 8a. Three limitations preserved in the final scientific interpretation

These are **preserved, not eliminated**. The owner directed that they be carried into the final interpretation rather than removed by expanding the experiment, adding a gate, increasing the sample size, or redesigning.

**A — Fixed-horizon memory.** The ALS is held at the frozen horizon. The experiment therefore tests **retrieval under a controlled delay**, not indefinite memory persistence or unrestricted temporal continuity.

**B — Calibration versus experimental generalization.** G3 and G7 share the calibration seeds, although G3 uses held-out instances and the experimental seeds are disjoint. The **experimental results must remain the independent evidence** for the hypothesis.

**C — G7's limited coverage.** G7 validates one seed through one arm. The **per-unit diagnostic records** are what allow detection of whether the same causal pathway actually operates across the 56 experimental units.

---

## 9. The limits of what V5.1 can establish

Even with a clean result, V5.1 cannot establish:

- general reasoning
- persistent memory beyond the coordinator journal
- replicated acquisition beyond the single characterised configuration
- SiR Level 2
- that ALS is generally superior to other memory substrates

**M1 remains unqualified regardless of V5.1's outcome. SiR remains Level 1.**
