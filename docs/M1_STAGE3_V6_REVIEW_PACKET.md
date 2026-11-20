# D7 — the independent read-only review packet

**What this is.** The material for the independent review of the frozen V6
package. The reviewer inspects the **exact frozen package** — identified by
the hashes below — and answers three questions. A successful review
establishes readiness for the authorization decision; **it does not
authorize execution**.

**What the reviewer must not do.** Write to the package, run the
experiment, consume a seed, or alter anything. The review is read-only.
The execution CLI refuses to run without a separate authorization record,
and no such record exists.

---

## 1. The package under review

| | |
|---|---|
| manifest | `results/m1_stage3_v6/FROZEN_PROTOCOL_MANIFEST.json` |
| manifest sha256 | `bd5fc52924711f18d27630609ca91b59064669b0cde2b2c906d3dda0852fcfa2` |
| pinned files | 30, by content hash |
| substrate | `fly-cognition` at `5a82c8f37f4119c20365cad58fe0b1e37e805479`, four files pinned by content |
| ALS checkpoint | sha256 `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483` |
| preregistration sha256 | `efe89d2f98af407865bfe42ed46a88f8d0fc30bc5512154614e1cb129d524209` |
| git commit | `503c8ff` (the code) — the frozen artefacts are committed on top |
| `execution_authorized` | **false** |

**The package was frozen once before and re-frozen.** The first freeze
(`be708227ba575ad053c2194a89f3b10fd9d04712ddbaacb9e8735f6ab1889d60`) was
deleted **deliberately and visibly** — commit `f193185`, with the reason in
the message — because the frozen package could not execute its own
preregistered experiment. The seven gaps that caused the deletion are
listed in §4, and the corrected package's readiness is answered
mechanically by `tests/test_m1_v6_execution_readiness.py`. The reviewer
should treat the first manifest as part of the record, not as a discarded
attempt: **a package that was frozen, found unable to run its own
protocol, and re-frozen is evidence that the freeze discipline works.**

## 2. Axis one — can the declared experiment be executed as specified?

The declared experiment: 8 replicates × 4 arms = 32 units; each replicate
is a distinct codebook cell; all four arms run at each cell; the seed band
is 10,500,000 + 10,000 × 8.

**What to check.**

1. **The preregistration's arms and the executor's arms are the same
   family.** `PREREGISTERED_ARMS` in `scripts/v6_executor.py` against
   `arms` in the preregistration. No arm declared that cannot be run; no
   arm run that was not declared.
2. **Every unit the seed manifest lists is runnable**: the arm is
   recognised, the encoded and donor cells are in the frozen 14-cell
   codebook, and the donor differs from the encoded cell.
3. **The CLI runs the manifest's units** — its own seed base, cue, encoded
   cell, donor cell and arm — and passes the preregistered `window_hops`.
   It randomises the arm order within each replicate, reproducibly from
   the band, and records the order.
4. **Every arm executes against the real substrate.** The readiness tests
   do this on a verification seed outside the protocol band, and write
   nothing into the protocol's execution directory.
5. **The acquisition budget is compatible with the frozen horizon**: the
   budget is 6 and the horizon is 6; the executor refuses a larger budget.

**The evidence to run.**

```
python -m pytest tests/test_m1_v6_execution_readiness.py -q
python scripts/stage3_freeze_v6.py freeze-check
```

## 3. Axis two — are the evidence and the decision rules internally consistent?

**What to check.**

1. **The endpoint's chance rate is 1/14** — the decoder names one of the
   frozen codebook's 14 cells — and the rule's thresholds were computed
   against it: the exact one-sided binomial p-values and the Wilson
   intervals are tabulated in the preregistration's `decision_rule`.
2. **The rule is coherent**: "demonstrated" requires ≥ 6 of 8 **and**
   p < 0.01; "not demonstrated" is ≤ 2 of 8; 3–5 of 8 is inconclusive.
   Check that the count thresholds and the p-values agree (at 3/8,
   p = 0.0155, which is why the rule uses the protocol's own 6-of-8
   convention rather than the p-value alone).
3. **The unit of analysis is the codebook cell, and the claim says so.**
   The ALS's trained configuration builds its base graph with
   `numpy.random.default_rng(0)`, so the read-back is deterministic given
   (cell, delay, budget): eight seed-replicates of one cell would be one
   observation counted eight times. The preregistration states this, and
   the eight replicates are eight distinct cells.
4. **An invalidated unit leaves the denominator and counts as a failure**,
   and the two views (capability-level evaluability and end-to-end) are
   both reported.
5. **The checks are enforced, not documented**: I1–I12 are mutation-proven
   (20/20 for the contract, 15/15 for the gate suite, each against a
   passing control), and the gate suite's own results pass the same
   uniform-result rule that refuses the frozen v5.1 G7's swapped fields.

**The evidence to run.**

```
python -m pytest tests/test_m1_v6_contract.py tests/test_m1_v6_gates.py -q
python scripts/mutation_check_v6_contract.py
python scripts/mutation_check_v6_gates.py
python scripts/stage3_freeze_v6.py freeze-check
```

## 4. Axis three — do the conclusions stay inside the permitted boundaries?

**What to check.**

1. **Each branch's permitted conclusions are stated before the run**, in
   the preregistration's `conclusions` block: positive, negative and
   inconclusive, each with its `may_say`, its `must_say_with_it` and its
   `may_not_say`.
2. **The negative branch carries the power limit**: with n = 8, an effect
   in fewer than 6 of 8 replicates will not reach significance, so a null
   result remains consistent with a small effect — and the protocol says
   so.
3. **The bounded-claim limitation is present**: the eight cells were
   *deliberately selected*, so the claim is bounded to those cells and to
   the tested codebook regime — not unrestricted generalisation to
   arbitrary cues or substrates. The decoder is bound to one checkpoint and
   one 14-cell codebook.
4. **Nothing claims Level 2**, in any branch.
5. **The secondary endpoints are descriptive only**, and are not corrected
   for multiplicity — and the primary endpoint is the one the rule applies
   to.

## 5. What the package deliberately does NOT establish

The gate suite establishes that the package satisfies its declared
structural and procedural requirements. It does **not** establish that the
hypotheses are true, nor that the experiment will produce interpretable
results. The review's conclusion should say the same about the package
itself.


## 7. Known historical exceptions — the stale v3 preflight pins

**Two tests in the repository's full suite fail. They are not V6 defects,
and the reviewer should record them as known historical exceptions rather
than as findings against this package.**

| | |
|---|---|
| failing tests | `tests/test_m1_stage3_v3_preflight.py::test_preflight_v3_passes_on_frozen_package` and `::test_run_matrix_v3_dispatch_fail_closed` |
| cause | the v3-era frozen package's **content pins are stale** — `src/m1/real_icarus.py` is pinned at `1bcec356c247…` but is now `a312a4437054…`, and the preflight test file itself is pinned at `f076ccf02f7c…` but is now `cd411d32302e…` |
| status | **pre-existing**, and verified as such |

**The provenance evidence.**

1. **Both mismatches existed at the pre-round commit `1cabafa`** — before
   any of this round's work: at that commit the two files already hashed
   to `a312a4437054…` and `cd411d32302e…`, exactly the "actual" values the
   preflight reports today, and already differed from the v3 manifest's
   expected values.
2. **Neither file was modified in the round that produced this package.**
   The commit `503c8ff` changed nine files — the preregistration document
   and JSON, the harness, two mutation scripts, `v6_execute.py`,
   `v6_executor.py`, `v6_contract.py`, and the new readiness test — and
   neither stale-pinned file is among them.
3. **The actual hashes are identical to those reported now**, so nothing
   about the two failures has changed since the pre-round commit.
4. **Neither the V6 nor the V5.1 integrity boundary depends on the
   superseded v3 preflight.** The V6 freeze verifies 30 pins
   (`V6 FREEZE_INTACT=True`), the V5.1 freeze verifies 94
   (`V5 FREEZE_INTACT=True`), and the safeguard consistency check passes
   across all three artefacts — with the two v3 failures present.
5. **The v3 package is a superseded protocol stage.** Its preflight
   verifies a freeze that the later v5.1 work replaced; the stale pins are
   the expected consequence of that replacement, not evidence of damage.

**What the reviewer should do with this.** Record the two failures as
known historical exceptions in the review's findings. They do not block the
authorization decision, and they should not be re-investigated as V6
defects on each pass.

**What was deliberately not done.** The stale v3 pins were **not**
refreshed, and the v3 preflight was **not** modified. Doing either would
have edited a superseded protocol's integrity record to make a test pass —
which would destroy the very provenance the exception depends on. The
untracked historical artefacts (`audit/`, `prototypes/results/pyg_*`,
`_probe_horizon.py`) were likewise left untouched rather than swept into
a commit.

## 8. The reviewer's output

A written assessment against the three axes, with:

* a finding per axis: **READY**, **READY WITH CONDITIONS**, or **NOT
  READY**, each with the evidence it rests on;
* any defect found, with the file and line, and whether it blocks the
  authorization decision;
* an explicit statement on whether the package can execute the declared
  experiment as specified, whether its evidence and decision rules are
  internally consistent, and whether its conclusions remain within the
  permitted claim boundaries;
* an explicit statement that the review **does not authorize execution**.

**A review finding is not a decision.** The authorization (D8) is a
separate owner decision, taken only after this review, and it is recorded
as a separate external authorization record bound to the frozen hashes.
