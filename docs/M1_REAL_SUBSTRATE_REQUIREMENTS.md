# M1 — Requirements to send to the ALS and Icarus agents

**Status:** requirements only. Neither repository was modified; the Hybrid agent
must not patch them.

---

## To the Icarus agent

| id | requirement | why | evidence needed |
|---|---|---|---|
| REQ-ICA-M1-1 | A documented, **learnable** mapping from arbitrary task symbols (e.g. a grid location) to neural cue populations — or a demonstrated multi-cue discrimination capability (cue A vs cue B → different readouts) | the M1 memory criterion needs the resource's location encoded as a cue Icarus can acquire and retrieve; WP2 shows the demonstrated regime is GNG521-class only, transfer unproven (P1 NEGATIVE-ACQUISITION 4/6), reversal NEGATIVE | a preregistered multi-cue experiment with the frozen 41.5 Hz readout criterion |
| REQ-ICA-M1-2 | A preregistered protocol for the Hybrid contract probe's multi-repetition version (n=8, independent substrates, non-overlapping seed bases) — proposed in `docs/M1_ICARUS_CONTRACT_PROBE.md` §6 | the n=1 PASS is a single repetition; a rate claim needs the approved sample size | approval of the proposed protocol |
| REQ-ICA-M1-3 | State clearly what `save_checkpoint`/`load_checkpoint`/`export_state`/`import_state` cover (weights + config + learning state) and what they do not (membrane, RNG, time) | the continuity criterion must not silently claim full neural-simulation recovery | a doc line + a test pinning the boundary |

## To the ALS agent

| id | requirement | why | evidence needed |
|---|---|---|---|
| REQ-ALS-M1-1 | Expose the read-only inspection queries (`summary`, state norms, decode) on a **live** `SystemHandle` bound to the running session, not only from a checkpoint file — or document that checkpoint-based inspection is the intended interface | the M1 loop steps ALS live; the delivered `inspection.SystemHandle` is checkpoint-only, so live-session inspection currently degrades to norm/steps in the Hybrid port | a live-handle method set or a doc statement |
| REQ-ALS-M1-2 | A statement of which internal-state quantities may be exposed to a coordinator without violating the registered M1-c PC2 finding (phase decodable 8/8, causally used 2/8) | the coordinator must keep ALS state non-authoritative for progress; the boundary should be explicit on the ALS side too | a doc line in the subsystem API |
| REQ-ALS-M1-3 | Whether ALS can hold a *task-relevant* pointer across episodes (persistent episodic memory), or confirmation that it cannot (WP1: not demonstrated) | criterion A's ALS contribution depends on this | a verdict from the WP1 audit's open items |

## To the project coordinator

- Approve or amend the proposed n=8 multi-repetition protocol for the Icarus
  contract probe (`docs/M1_ICARUS_CONTRACT_PROBE.md` §6) before any expanded run.
- Decide whether M1 criterion E requires full neural-simulation recovery
  (REQ-ICA-M1-3), or whether cross-process task-boundary recovery suffices as
  preregistered.
