# SiR Hybrid — Shadow Evaluation Protocol: Acceptance Record

**Date:** 2026-12-24
**The accepted artifact:** `docs/SIR_HYBRID_PREDICTION_SCREEN_SHADOW_PROTOCOL_PROPOSED.md`
**as committed at `56dab53`** — accepted **as written**, with no
amendments.
**The owner's instruction, operative parts:** apply the protocol to the
next eligible configuration that arises under an existing authority;
freeze the manifest, the screen version, the verdicts and the evidence
before the outcome is known; the acceptance does not authorize a
workload, integration, or stage-2 admission; the screen remains
observational; complete the dedicated S7 mutation test before proposing
stage 2; report the first prospective result with the protocol's
denominators and measured costs even if no savings are confirmed.

## 1. The standing status

The shadow protocol is **ACCEPTED and IN FORCE** as an observational
procedure. The screen's verdicts are evidence only: they never gate, never
condition any authority, and never substitute for the capacity gate. A
configuration's own existing, unspent, uncontested authority remains the
only permission it needs.

## 2. The eligibility rule for "the next configuration that arises"

A configuration is ELIGIBLE for prospective screening exactly when:

1. a configuration manifest exists (or is written) for a run that some
   **existing authority** already permits — the shadow itself authorizes
   nothing and is never the reason a run proceeds;
2. that authority is **unspent and uncontested** — an authority whose
   resumption is itself an open decision (the stopped capacity
   characterisation's successor) is NOT eligible until that decision is
   separately taken;
3. the run has not started — the freeze must precede the outcome.

**No eligible configuration exists at the time of this record.** The
nearest candidate — a successor capacity configuration — is blocked by the
owner's own ruling (the 18 unspent executions do not establish permission
to resume; a fresh grant is required). The shadow ledger is therefore
opened EMPTY (§4).

## 3. The S7 mutation test — completed as directed

The dedicated constructed discriminator now exists in
`tests/test_prediction_screen_replay.py`:
`test_v3_s7_an_undeclared_arm_is_ruled_out` — a viable-form manifest
whose control arms include one absent from the bound verifier's
`CONTROL_ARMS` contract must return S7 RULED-OUT with the declared-arms
citation, and the un-mutated manifest stays PASS. **All seven checks now
carry constructed discriminators**; S7's historical discriminator (B3)
remains in the corpus. The stage-2 proposal's precondition ("complete the
dedicated S7 mutation test before proposing stage 2") is satisfied; this
record does not propose stage 2.

## 4. The shadow ledger — opened, empty

The ledger lives at
`results/prediction_screen_shadow/shadow_ledger.json` (working evidence;
its digests are pinned in the freeze commits as entries arrive). Its
initial state, by the protocol's own denominators:

| Denominator | Value |
|---|---|
| N screened | 0 |
| N proceeded | 0 |
| N ruled-out-and-proceeded | 0 |
| N passed-and-proceeded | 0 |
| N with observable outcomes | 0 |
| Prospective false-rejection rate | undefined (no RULED-OUT proceeded) |
| UNKNOWN rate per check | 0/0 for every check |
| Measured screening cost | 0.0 s (0 screenings) |
| Confirmed avoided worker-time | none |
| **Net measured savings** | **"no measured net savings yet"** |

The first prospective result will be reported with these denominators
filled, the frozen manifest and verdict digests, and the measured
screening cost — even if no savings are confirmed.

## 5. Governance

No workload is authorized by this record; no integration is performed
(the engine is unchanged at `19af7d4`'s content); stage 2 is not proposed.
The stopped NEXT-1 run, its grant and ledger, `fix/icarus-backend-
handoff`, and WP-GCD01 are untouched.
