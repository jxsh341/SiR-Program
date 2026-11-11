# M1 — ICA-M1-1 location-mapping integration

**Status:** integrated. Mapping module `src/m1/location_mapping.py`; location-aware
API on `RealIcarusAssociativeMemory`; coordinator retrieval path wired and
journalled. Icarus source untouched (Icarus deliverable `8a757c7` has an empty
`git diff be845c0..HEAD -- fly/`).

---

## 1. Cue identities and provenance (read from the deliverable, not memory)

From `fly-cognition@8a757c7` `scripts/ica_m1_experiment.py:34-37`:

| location | GRN | cue body ids | innate MN9_L (Phase B, pristine) |
|---|---|---|---|
| L_A | GNG521 | `[15957, 16327]` | 0.0 Hz |
| L_B | GNG491 | `[14094]` | 0.0 Hz |
| L_C | GNG557 | `[12595]` | 0.0 Hz |
| L_D | GNG610 | `[128102]` | 0.0 Hz |

Evidence: `results/ica_m1/separability.json` — pairwise cosine/Jaccard = 0.0
across all six pairs, within-cue cosine ≥ 0.9991 (3 seeds each), all four
cues innately silent at MN9_L; unrelated-cue controls U1 (innate 72–79 Hz) and
U2 (silent) measured, so **neural activity alone is not evidence of
associative retrieval**. `results/ica_m1/association.json` — n=1: acquire L_A
→ 25-edge footprint `43313db60de5…`, cue-only retrieval 84.0 Hz ≥ 41.5,
wrong cue L_B 0.0 Hz, 5 blank trials weight-hash unchanged, guard silent.

Frozen parameters (unchanged): drive `sugar_R` 17 bodies at 200 Hz; readout
MN9_L = 10331; retrieval threshold **41.5 Hz**; learning rule, stability
guard and GNG521 protocol untouched.

## 2. Mapping implementation

- `location_id_for_cell(x, y)` — deterministic: stable sha256 over the cell
  coordinates folded onto the four gate-passing cue populations (the mapping
  Icarus's Phase A audit proposed). Same cell → same location → same cue,
  always; unknown location ids raise (no silent fallback).
- `mapping_table()` — the explicit, inspectable mapping with `mapping_id =
  "ICA-M1-1"`, `mapping_version = "8a757c7"`, per-location innate baselines and
  the source citation.
- `cue_for_location` / `grn_for_location` preserve cue identity exactly.

## 3. Retrieval semantics (B3)

`RealIcarusAssociativeMemory.retrieve_location(location_id, seed)`:
1. resolves the location id to its cue via the mapping;
2. presents the cue through the real `fly/api.py` v1.1.0 `present_cue`;
3. obtains the MN9_L readout;
4. compares against the **frozen 41.5 Hz** criterion — but only together with
   the association-registered check and the innate-baseline check
   (`lm.is_retrieval`): an elevated readout without a registered association
   for that cue is NOT retrieval (U1 showed innate 72–79 Hz is possible for
   non-location cues);
5. classifies the outcome as `correct_cue_retrieval` / `wrong_cue_or_not_retrieved`
   / `innate_activity` / `supported: False`;
6. records location identity from the **cue/association id**, never from the
   readout (single-readout limitation preserved), and journals the event with
   location id, GRN, cue ids, readout, threshold, classification, mapping
   id/version, task position and env state hash.

The coordinator's stage 3 resolves the resource's grid cell to a location id
and calls this path; the result lands in `state.icarus_retrieval` (owner:
Icarus), kept separate from `state.working_memory` (ALS) and
`state.retrieved_memories`.

## 4. Controls (B3/B4, D3)

- **Wrong-cue negative control:** presenting a never-acquired location's cue
  must read below 41.5 Hz with no registered association (real-substrate test
  mirrors Icarus Phase C's L_B control).
- **Innate-activity discrimination:** on the pristine substrate all four
  location cues read 0.0 Hz; the test asserts this baseline before acquisition.
- **Blank-trial stability:** 5 no-port trials must leave the weight hash
  unchanged and retrieval intact.
- **Stability-guard handling:** a guard firing is recorded as a finding with
  its numbers, never retried until it passes (as in the Stage 1 probe, where
  the whole-population drive fired the guard at 163,356 > 150,000).
- **Memory-disabled / shuffled-cue / learning-disabled** controls from the
  reference matrix are unchanged and still discriminate.

## 5. Scope limits (preserved)

- The Icarus location-association evidence is **n=1 exploratory**; the n=8
  protocol is reviewed with 8 required corrections and **NOT executed**
  (Work Package F: execution requires explicit authorization; the Icarus agent
  must deliver the corrected protocol first).
- Single MN9_L readout: location identity is carried by cue/association id,
  not by the readout.
- No claims of replicated acquisition, general spatial cognition, episodic
  memory, or general reasoning.
- Hybrid does not bypass the validated mapping with an alternative encoder.
