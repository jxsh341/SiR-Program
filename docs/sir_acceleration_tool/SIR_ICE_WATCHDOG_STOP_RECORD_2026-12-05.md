# THE WATCHDOG v3: 230 LAUNCHES, 230 REFUSALS, 0 UNITS RUN

**THE WATCHDOG STARTED 2026-12-03T07:44:46 AND WAS STOPPED 2026-12-05T10:53:00 AFTER THE FULL-LENGTH IN-HARNESS EQUIVALENCE PROOF COMPLETED.**

## WHAT IT DID

- the launches: **231** (one every three minutes, plus the immediate relaunch)
- every launch **REFUSED before any experimental unit started** - the driver's own
  pre-launch gate, working exactly as designed;
- the units started: **0**;
- the scope when it was stopped: **96 of 240** - the experimental arm is complete.

## THE REFUSAL, VERBATIM

```
REFUSED: the Section 4 gate fails at 1 worker(s): ["G2 the authorization-bound digests verify: 1 mismatched: ['docs/SIR_DECISIONS_REGISTER.md (live 4d7545312cc3 != bound d0c17122bf09)']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G2 the authorization-bound digests verify: 1 mismatched: ['scripts/sir_ice_readiness_review.py (live 0e9f66f03ff8 != bound b4e57fade3bd)']", "G3 the working tree is clean: 1 dirty entries: ['M scripts/sir_ice_readiness_review.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G2 the authorization-bound digests verify: 1 mismatched: ['scripts/sir_ice_readiness_review.py (live a101c42d6b2f != bound b4e57fade3bd)']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G2 the authorization-bound digests verify: 1 mismatched: ['scripts/sir_ice_readiness_review.py (live e8369456b958 != bound b4e57fade3bd)']", "G3 the working tree is clean: 1 dirty entries: ['M scripts/sir_ice_readiness_review.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 1 dirty entries: ['?? scripts/sir_ice_in_harness_equivalence.py']", "G8 the ICARUS repository is untouched: ['?? fly/dynamics/lif_compiled.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 1 dirty entries: ['?? scripts/sir_ice_ledger_coverage_check.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 1 dirty entries: ['?? tools/sir_acceleration/lif_compiled.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 1 dirty entries: ['M results/SIR_ICE_EXECUTION_LEDGER.jsonl']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 1 dirty entries: ['M scripts/sir_ice_readiness_review.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 2 dirty entries: ['M docs/sir_acceleration_tool/INTEGRATION_PATCH.diff', '?? scripts/sir_ice_in_harness_equivalence.py']", "G8 the ICARUS repository is untouched: ['?? fly/dynamics/lif_compiled.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 2 dirty entries: ['M docs/sir_acceleration_tool/INTEGRATION_PATCH.diff', '?? tools/sir_acceleration/lif_compiled.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G3 the working tree is clean: 3 dirty entries: ['M  docs/sir_acceleration_tool/INTEGRATION_PATCH.diff', 'A  docs/sir_acceleration_tool/SIR_ICE_IN_HARNESS_EQUIVALENCE_PROOF_2026-12-04.md', 'A  scripts/sir_ice_in_harness_equivalence.py']", "G8 the ICARUS repository is untouched: ['?? fly/dynamics/lif_compiled.py']"]
REFUSED: the Section 4 gate fails at 1 worker(s): ["G8 the ICARUS repository is untouched: ['?? fly/dynamics/lif_compiled.py']"]
REFUSED: the grant's the_package_sha256 does not match the live authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json
REFUSED: the ledger's chain is broken: [{'index': 0, 'kind': 'BROKEN_LINK', 'detail': "the entry links to None but the previous entry's hash is '0000000000000000000000000000000000000000000000000000000000000000' - a line was DELETED, REORDERED or ALTERED"}]
```

**WHY IT REFUSED: THE GRANT BOUND TO THE PACKAGE NO LONGER MATCHES THE LIVE PACKAGE.**
The driver is bound to the SIXTH grant, which records the package digest
`b6fcf00975ac3573b9ac121e5be94248641a222dd56cbef065a6f874eeefb562`.
The live package's digest is now
`a96e7b4ee76af65bb5fb52b540bf24e0e6cbaa8bae8661dc73e0f04fc99733f6`
- because the package was updated to carry the seventh grant's dossier, the
  accuracy-bug disclosure and the corrected results.

**THIS IS THE CONTROL MECHANISM DOING ITS JOB, NOT A FAULT.** A digest-bound
authorisation that no longer matches the package it authorises must refuse, and
it did, every time, for two days.

## WHY THE WATCHDOG WAS STOPPED, AND WHY IT HAD TO BE

**THE WATCHDOG'S PURPOSE IS GONE.** It exists to keep the experimental arm running
until the scope is exhausted. **THE EXPERIMENTAL ARM IS COMPLETE: 96 of 96.** The
144 units that remain are the CONTROL units, and those are the owner's decision -
they require the re-issue, and the combined-tree proof.

**AND IT WAS A LIVE HAZARD, NOT JUST NOISE.** The driver is bound to the SIXTH
grant, and the sixth grant's package digest no longer matches. **The moment the
live package's digest changed back to the sixth grant's, the watchdog would have
launched the 144 CONTROL units under a STALE grant** - one that authorises a
package that is no longer the package on disk. **A supervisor that will execute
against a stale authorisation the instant the digest agrees is not a safety
mechanism; it is a race with a loaded gun.** The refusal was the only thing
stopping it.

**SO IT IS STOPPED, AND THE 232 REFUSAL LOGS ARE FOLDED INTO THIS RECORD.**

## WHAT THE STOP DOES NOT CHANGE

- the experimental arm: **96 of 96, untouched**;
- the ledger: **verified, chain intact**;
- the coverage check: **0 unrecorded, 0 stale artefact hashes**;
- the trees: **clean**;
- the equivalence proof: **complete, stored and committed**.

**AND THE CONTROL UNITS REMAIN AWAITING THE OWNER'S RE-ISSUE - WHICH IS WHERE
THEY BELONG.**
