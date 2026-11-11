# M1 Stage 3 — Negative Controls and Ablations

Each control names the alternative explanation it eliminates. Redundant controls are not added.

| control | eliminates |
|---|---|
| **memory-disabled** (no association registered / ALS working memory bypassed) | success from baseline policy or lucky layout, not memory — criterion A |
| **shuffled-cue** (REPLACE the association's cue with an unassociated one, not append) | retrieval driven by cue-novelty or fixed sequence rather than the learned association — load-bearing given single-readout MN9_L and weak transfer (WP2 P1 NEGATIVE) |
| **learning-disabled** | behavioural change from anything other than plasticity — criterion D |
| **random policy** | success from environment bias — criteria B/C |
| **greedy / planning-disabled** | success from reactive single-step behaviour, not planning/reasoning — B/C |
| **perturbation without replanning** | "replanning" that is actually unconditional re-execution — C |
| **intermediate information corrupted** | chain completion via shortcut that ignores the intermediate result — B |
| **observation-only reconstruction** | T2 success from re-deriving the location from current observations instead of memory — A |
| **state reset / restart-from-scratch** | resume success from re-exploration rather than state restoration — E |
| **uninterrupted twin** | resume artefacts of the comparison itself, not the interruption — E |
| **impossible-task stop-and-report** | false success / unbounded loops on unreachable goals — E |
| **wrong-cue probe** | elevated readout mistaken for retrieval (activity alone) — D/A |
| **innate-baseline probe** (pristine substrate, all four location cues) | pre-existing activity at MN9_L attributed to learning — D/A |
| **retention blanks + no-port stability** (5 trials, weight hash unchanged) | acquisition that is actually ongoing drift — D |
| **ALS-only / Icarus-only / stateless ablations** | integration benefit claimed without the other subsystem — E2E composite |

**Technically impossible controls (documented, not skipped silently):** mid-episode Icarus spike-level resume (segmented stepping is measured, not spike-equivalent — E scores task/trial boundaries only); full-drive acquisition control (forbidden — guard fires; the guard event itself is the recorded finding).

**Scorer guarantees (adversarial-tested in validation):** guard event + perfect retrieval ⇒ FAIL; incomplete task ⇒ FAIL; resumed run repeating a completed action ⇒ FAIL; shuffled cue accepted ⇒ FAIL; readout without registered association ⇒ INVALID.
