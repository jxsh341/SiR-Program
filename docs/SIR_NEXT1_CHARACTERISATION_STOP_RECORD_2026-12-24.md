# SiR NEXT-1 — Capacity Characterisation Stop Record

**Date:** 2026-12-24 · **Branch:** `next/next1-r3`
**Decision:** the programme owner chose **(b) — the run stays stopped**.
**This record PRESERVES the grant, the ledger and the failure report by
digest; the artifacts themselves stay untouched in place.**

---

## 1. The grant and the run, in one paragraph

The single-use performance-characterisation authority was **issued at
commit `02f3659`** by the owner's explicit authorization ("the single-use
NEXT-1 run of up to 21 executions under the approved protocol and binding
reported at `16e7269`"), after the gate's own demand — the record's
protocol reference moved to `55a34ec`/`3f31990f`, that field only. The
gate then accepted **every bound identity live**: the exact committed
binding `7cb588c5…cd29`, the protocol pin cross-check (true), the
protected trust store `9ab48e89…adfc4`, the host `186833a1…77ea2`, the
icarus commit `0b912b6b…f9b5d`, all fourteen substrate identities, and all
three module digests. The permit minted; the plan total was exactly 21
(3×1 + 6×2 + 12×4 executions at 1, 2 and 4 workers).

## 2. The stop

**`the_StageNotPassed`** — the stage at 1 worker did not pass the
progression rules: **'no execution exception occurred'** (3 execution
exceptions); the harness exited with code 3.

- **Executions consumed: 3 of 21** (ids `01-000`, `01-001`, `01-002`;
  cells C0/C1/C2; seeds 0/1/2; at 1 worker) — **reserved and committed**
  in the hash-chained execution ledger, so counted as spends under the
  binding's own semantics ("only reserved and committed execution ids
  count as spends").
- **Executions completed: 0** — each crashed in ~5 s, before its output
  directory was created.
- **NEXT-1 units consumed: 0** (the characterisation consumes no
  experimental units by design).
- **No resource hard stop fired** (`the_hard_stop: None`; no paging; safe
  headroom maintained; worker isolation held).
- **The stop is durably recorded**: the trust store's hash-chained journal
  carries 8 lines (stage started → 3× reserved → 3× committed → stage
  failed progression), witnessed by the state record.

### The run's console output, verbatim (from the ephemeral scratch log)

```
STOPPED by the runtime enforcement
  - the stage at 1 workers did not pass the progression rules: ['no execution exception occurred']
the report: C:\Users\user\SIR program\results\sir_next1_real_capacity_characterisation\sir_next1_capacity_report.json
RUN_EXIT=3
```

## 3. The root cause

**A cross-repo API drift.** `src/integration/icarus_real.py:749` called
`FlySubstrate.from_snapshot(snap, backend=backend)` (backend from
`SIR_ICE_BACKEND`, default `reference`), but the live fly-cognition API at
the substrate-pinned commit `0b912b6b…f9b5d` has **never carried a
`backend` parameter** (`git log -S backend -- fly/api.py` is empty across
the whole history). `from_snapshot` forwards `**kw` into
`FlySubstrate.__init__`, which rejects it — `TypeError` in every
execution. The compiled pathway exists **only in the equivalence proof's
shadow tree, where `fly/api.py` is patched**; the live tree never got it,
and moving the fly commit would break the bound substrate identity.

**The gate could not see this:** the gate binds what the code *is*
(commits, digests, identities), not whether the pieces *work together*.
Both sides sit at their own bound revisions; they are simply incompatible
there. The test-double path that proves the gate never exercises the real
workload unit's import chain.

## 4. The fix — PROPOSED, on a side branch, NOT merged, NOT run

**Branch `fix/icarus-backend-handoff` at `1fee518`** (based on
`next/next1-r3`; not merged; the merge is the owner's decision together
with any resumption decision):

- The shim constructs the **reference** substrate plainly — no `backend`
  kwarg, the exact kwarg that crashed the run.
- The validation contract is unchanged: an unknown `SIR_ICE_BACKEND`
  value still raises `ValueError`.
- A request for the **compiled** pathway on the live tree **raises before
  any construction**, naming where the compiled pathway actually exists.
  A silent downgrade would make a failed acceleration look like a
  successful one — the shim's own declared principle.

**Verification on the branch:** `tests/test_icarus_backend_handoff.py`
4/4 (synthetic: no substrate load, no trial — the default and explicit
reference paths construct with no `backend` kwarg; the compiled request
raises before construction; the unknown value still raises). **The real
import-and-load probe: `load_real_icarus` on the real `run-007` snapshot
now succeeds in 0.4 s (40,290 nodes) — the exact call that killed all
three executions.**

**The fix changes no digest-bound file** (the protocol, the harness, the
authority module, the enforcement module and the binding are untouched).
It is nonetheless not applied to `next/next1-r3`: resumption is a separate
decision (below), and this branch keeps the proposal reviewable on its
own.

## 5. Whether the existing grant permits resumption — THE RULING

**No. The existing grant does not permit resumption after this failure.**
The 18 unspent executions do not establish permission.

Three independent grounds, each from the grant's own texts:

1. **The activation record (`02f3659`) states "ACTIVE FOR FIRST USE
   ONLY"** and "a hard stop or a failed check ends the run and is
   reported, never bypassed". The run HAS ended by a failed check;
   nothing in the grant re-arms it.
2. **`the_automatic_retry_prohibited: true`.** The stop was precisely a
   progression-rule failure; re-entering the 1-worker stage would be a
   retry of exactly what the gate stopped.
3. **`the_additional_repetition_requires_renewed_authority: true`.** Any
   execution beyond the stopped run's own trajectory requires renewed
   authority.

The **ledger mechanism** would admit a second invocation (18 of 21 remain
unspent, and the allowance is counted across invocations by design) — but
mechanism-permission is not grant-permission. **Resumption therefore
requires a fresh, explicit owner grant**, in one of two forms:

- **(i) A successor authority scoped to the remainder** — the recommended
  form: a renewed record (own digest, own allowance ledger) preserves the
  failed run's evidence untouched and states its own scope; or
- **(ii) An explicit written resumption authorization** recorded against
  the existing authority's activation state — possible, but it amends an
  issued record after the fact, the weaker form.

Either form should also decide the fix branch's merge, since resumption
without the fix would reproduce the same stop and spend more of the
allowance.

## 6. Preservation — the artifacts and their digests at the time of this record

| Artifact | SHA-256 |
|---|---|
| The issued authority (`authorization/sir_next1_performance_characterisation_authority_ISSUED_2026-12-24.json`) | `72ed1079441beb77fa7c65eac44d7d3f53ce8d3ae56e28f96bcec83b5e4e3607` |
| The failure report (`results/sir_next1_real_capacity_characterisation/sir_next1_capacity_report.json`) | `66c576d065ea59e36f85504747fcdf87e5755298911603fa955e548aca833aa8` |
| The execution ledger (`results/sir_next1_real_capacity_characterisation_execution_ledger/the_execution_ledger_72ed1079…e3607.jsonl`) | `810314f658304de983203c91eaa88f663ee9f347918edd4295d696650655cc66` |
| The protected anchor journal (`C:\Users\user\.sir\next1-capacity\ledger-trust\the_anchor_journal.jsonl`) | `9c461a3a0d6dfeb0c6ad9fcba134ae062863243b9d4958655cf892d5f953cbeb` |
| The protected state record (`…\the_trust_state.json`) | `57b602bb95beb81608202fddb24792090309485a48365c43b8a872b62e090954` |

Note the ledger's filename itself embeds the authority's digest
(`72ed1079…e3607`) — the allowance is named by the authority that spent
it, so a successor authority gets its own ledger and cannot inherit or
reset this one.

## 7. Governance

No workload has run since the stop, no NEXT-1 unit is consumed, no output
root beyond the stopped run's own report exists, neither substrate is
modified, and WP-GCD01 is untouched. No replacement grant is issued by
this record. The performance-characterisation authority remains issued
and spent to the extent of 3 of 21 executions; every further execution
awaits the owner's fresh, explicit decision.
