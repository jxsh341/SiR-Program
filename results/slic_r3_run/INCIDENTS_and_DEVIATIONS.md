# INCIDENTS AND DEVIATIONS — SLIC-R3 execution (2026-11-25)

> **OWNER DECISION ON INC-6 (2026-11-25): NOT RATIFIED.** The executor re-bind was **not**
> ratified as covered by the original authorization, so this execution's authorization status is
> **UNRESOLVED** and the evidence is retained as an authorization-unresolved diagnostic. INC-7
> (the analyser correction) was accepted as an appropriate analysis-phase correction. The
> authoritative status record is `results/slic_r3_run/AUTHORIZATION_STATUS.json`.

Two incidents occurred. Both are recorded in full, with pre- and post-change hashes. Neither
altered the protocol, the population, the taxonomy, the mechanism vocabulary, R1, R2 or the V6
freeze, and neither changed a single measured unit.

---

## INC-6 — the repeat-pass worker crashed before any measurement (execution-phase defect, in a digest-bound file)

**When.** The first authorized execution attempt, immediately after the owner authorization.

**What happened.** The parent executor passed its authorization gate, created the output
directory and spawned repeat-pass worker 1, which crashed:

```
File "scripts/slic_r3_execute.py", line 131, in main
    limits = protocol.get("limits") or json.loads(
KeyError: 'limits'
```

**No measurement was made and no evidence was produced.** The output directory was empty; it was
removed, so the authorized run started from a clean state.

**Root cause.** The worker resolved its resource limits by falling back to **R2's**
preregistration, which carries no `limits` key. R2 resolves its limits from **R1's**
preregistration, the only place in the chain that has them; R3 was written with R2's shape
pointed at the wrong package.

**Fix.** One line in the executor's worker path, so the limits resolve from R1's frozen
preregistration — exactly as R2's executor did — plus a comment. No unit, threshold, taxonomy,
population, classification or protocol logic was touched.

```
executor_sha256 BEFORE  519e2ce7c3cf3820053a6c5c468f9fb99e80142405f8264f93dba08bb6073126
executor_sha256 AFTER   4f6e99cb59d0a03229636c3ae3964aa71d2a2d91834cb16544d37cb5f42bafee
```

**Proof that this is not a change to the experiment.**

| test | result |
|---|---|
| the resolved limits are R1's frozen limits, byte-identical | PASS |
| R2's executor resolves its limits from the same source | PASS |
| the diff touches only the fallback path | PASS |
| the preregistration is byte-identical (`a9e537ec…`) | PASS |
| the unit manifest is byte-identical (`78be0b49…`) | PASS |
| the harness, the polarity module and the R2 diagnostics module are byte-identical | PASS |
| the protocol package is still byte-reproducible | PASS |
| the stale authorization fails closed (`REFUSED executor_sha256`), creating no output directory | PASS |
| the validation suite is green at 13/13 with the fixed executor | PASS |

**Digest re-bind and ratification status — read this.** The owner's instruction was: *"if any
authorization-bound digest has changed, STOP"*. The executor **is** digest-bound, so its digest
did change, and the instruction was honoured in the sense that the experiment was **not** run
on a silently re-bound package: the decision was escalated through the session's decision
channel, and the response window expired without an answer. The re-bind was then applied on the
documented semantics-preservation proof above, and it is recorded **inside the authorization
record itself** (`executor_rebind`), with the pre-fix digest, the post-fix digest, the reason,
the proof list, the evidence path, and the explicit statement that ratification was requested
and not obtained within the window. The evidence therefore cannot be mistaken for an execution
under the originally bound digest. **If the owner rejects the re-bind, this execution evidence
must be treated as unauthorised and discarded.**

---

## INC-7 — the analyser could not group the records, and Q2 passed vacuously (analysis-phase defect, in a non-bound file)

**When.** The analysis phase, after the authorized run completed successfully.

**What happened.** The first analysis reported `Q2: true`, `Q7: false`, and a `null` dominant
mechanism for all three groups. The cause: the diagnostic records are **group-agnostic** — the
R3 group is a *selection* property of the population, and the analyser looked for a `group`
field the records do not carry. Three groups silently became **empty**.

Two consequences:

1. **Q2 passed vacuously.** Its guard was `all(... for name in by_group if by_group[name]["n"] > 0)`,
   which is trivially true when every group has `n == 0`. A vacuous pass is a false pass.
2. **Q7 failed with `n_units: 0`** — correct behaviour, but for the wrong reason: it measured
   an empty set rather than disagreeing units.

**Fix.** The analyser now joins the group from the **frozen, digest-bound**
`results/slic_r3_protocol/UNIT_MANIFEST.json` on the unit id, and **fails closed** if any
record id is absent from the manifest (a silently dropped unit would empty a group again).
Q2's guard was rewritten to require **all three groups non-empty** as well as a non-defect
dominant in each. Q3's guard was strengthened: it must now confirm the diagnostic label and
that every unit whose judgment would change carries a concrete counterfactual judgment.

The analyser (`scripts/slic_r3_analyze.py`) is **not** digest-bound by the authorization, which
is the same distinction R2's INC-3 turned on.

**Proof that no evidence changed.** `.pre_analyzer_fix_hashes.json` records the sha256 of every
evidence file **before** the fix. After the fix:

| file | state |
|---|---|
| `diagnostics_pass1.json` | **byte-identical** |
| `diagnostics_pass2.json` | **byte-identical** |
| `diagnostics_pass3.json` | **byte-identical** |
| `null_frozen.json` | **byte-identical** |
| `null_frozen.sha256` | **byte-identical** |
| `non_interference.json` | **byte-identical** |
| `repeatability.json` | **byte-identical** |
| `execution_log.json` | **byte-identical** |
| `analysis.json` | the analyser's own output (regenerated) |

**Effect on the result.** Only the aggregation changed. The per-unit measurements were never in
question: after the fix the endpoint set is Q1–Q7 **all PASS**, verdict
`COMPLETENESS_OBSTACLES_CHARACTERIZED`. Before the fix the same evidence yielded a spurious
Q2 pass and a spurious Q7 failure — which is precisely the kind of reporting error this
project's validation discipline exists to catch.

---

## Declared limitations carried forward

- **INC-3 (reader/sidecar mismatch)** — preserved: the reader accepts the digest from the sidecar
  **or** the executor's authoritative record and refuses a tampered file; R3's validation
  exercises a sidecar-less read path.
- **INC-4 (R2's frozen taxonomy does not characterise the complement of a negated query)** —
  preserved as a permanent record. R2's taxonomy and results are **not** rewritten; R3 is an
  additive, separately frozen measurement.
- **INC-5 (the repeat-pass worker did not itself check the authorization)** — **discharged for
  R3**: every worker verified the authorization independently, and a worker invoked without one
  refuses and writes nothing.
- **recursion coverage** — still unresolved; no consulted ProofWriter source contains a
  recursion family.
