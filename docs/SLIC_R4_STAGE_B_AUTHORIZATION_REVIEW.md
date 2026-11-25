# SLIC-R4 — consolidated Stage B pre-authorization review

**Result: 7/7 review items PASS, after two corrections that the review itself found and fixed
before any experimental run. The experimental population was never executed.**

Artefact: `results/slic_r4_stage_b_review/review.json` · re-runnable with
`python scripts/slic_r4_stage_b_review.py`.

> **This review grants nothing.** Stage B execution remains **the owner's decision**. What follows
> is the evidence a Stage B decision needs.

## 0. Two findings the review surfaced — and what was done about them

The review was run against the package as accepted at `4324389`, and it found two real defects.
Both were corrected **before any experimental run**, and the instrument was **re-frozen** — which
is exactly the condition the owner set: *if a digest-changing correction is necessary, stop and
establish a new implementation freeze and authorization package.*

| finding | what was wrong | what was done |
|---|---|---|
| **F1 — the endpoint analyser did not exist** | the proposal preregistered E1–E5 and a verdict, but no code computed them from a run's evidence. Stage B would have produced evidence with no preregistered analysis. | the analyser was written (`scripts/slic_r4_analyze.py`): it reads one run directory and nothing else, verifies every evidence file against the executor's authoritative digest record, computes E1–E5 with Wilson intervals, applies the preregistered verdict logic, and refuses tampered evidence. It was added to the implementation package and the package was re-frozen. **The preregistration itself was NOT changed.** |
| **F2 — the gate did not bind the instrument** | the proposal's gate binds the *protocol*, not the *executor* — because the executor did not exist when the proposal was frozen. A Stage B record could therefore have named a different executor and still passed the gate. | the executor now verifies the **implementation bindings itself** — the freeze manifest, the shadow module, the executor, the analyser, the experimental manifest and the validation population — against the live files, and refuses a Stage B run unless every one matches. A wrong `shadow_sha256` is refused (proved by a probe). |
| **F3 — the digest convention** (caught by F1's first run) | the executor recorded **text-normalised** digests while a reader verified **file-bytes** digests; the fail-closed reader refused the mismatch. | the convention was corrected at the source to **file-bytes** — the correct convention for bound artefacts — and the validation run was re-executed. The reader that caught it is the INC-3 fail-closed reader, working as intended. |

**Freeze #2** (`results/slic_r4_implementation_freeze/FREEZE_MANIFEST.json`, sha256
`cd5560cf325cfc24…`, 25 artefacts) supersedes the first issue, which is retained as history at
`results/slic_r4_implementation_freeze_first_issue/`. **The proposal package was not changed, so
the Stage A grant remains valid** — its bindings are the proposal's, and those are untouched.

## 1. R1 — digest binding

Every implementation and proposal digest re-verified against the frozen manifest: **25 artefacts, no drift**, and the proposal package's own bindings match. The digests a Stage B grant must name are listed in
`docs/SLIC_R4_STAGE_B_EXECUTION_AUTHORIZATION_TEMPLATE.json`, and the executor checks them
against the live files.

## 2. R2 — population integrity

All **206** materialised units match the frozen specification: id, group, problem digest, stratum,
family and depth, with **zero** discrepancies. **No label field exists anywhere in the manifest**
(`label`, `answer`, `expected_judgment`, `gold`, `target_label` — none present), and the execution
path — executor, shadow and analyser — contains **no label import**. The units were rebuilt from
R1's *label-free* encoded sources.

## 3. R3 — authorization enforcement

| probe | result |
|---|---|
| the executor refuses the experimental population under the Stage A grant | **REFUSED `experimental_population_not_authorized`** |
| an output directory was created | **no** — the refusal precedes any output |
| the repeat-pass worker refuses it too | **yes**, and writes no evidence |
| the gate's accept-path works (in-memory probe only, nothing written, nothing executed) | **yes** — Stage B is mechanically ready |
| a Stage B record with a wrong `shadow_sha256` | **REFUSED** |

The accept-path probe builds a record **in memory only**. No authorization file was written, and
no unit was run.

## 4. R4 — arm independence

**Statically:** the backward search's constructor takes **facts and ground rules only** — there is
no closure parameter, and it is constructed with no closure keyword.

**Empirically (falsification probe):** the production closure was replaced with an empty one, and
then with a fabricated one containing an unrelated literal. Arm B's route set and its
`backward_provable` verdict were **identical in both cases**. Arm B does not consume production's
closure.

**Grounding:** the shadow grounds the rules **itself** — its ground-rule count is computed by the
shadow and reported alongside production's declared instance count, so a divergence would be
visible rather than hidden.

## 5. R5 — recovery verification

- a recovery with additional literals but an **unverified** relaxed certificate → **not claimed**;
- a recovery with a **verified** certificate and the target present → **claimed**;
- **discovery alone is never recovery**: VAL-03 has a candidate route and claims none.

## 6. R6 — non-interference

The executor instruments every protection per unit (production certificate unchanged, journal
unchanged, zero shadow-origin promotion entries, shadow never wrote production state). The
constructed run measured **zero violations**. N1–N4 are declared in the preregistration.

**The analysis stage refuses tampered evidence:** a copy of the run's evidence with one field
altered was rejected with `REFUSED frozen_digest_mismatch` — the R3 INC-3 fail-closed reader,
carried forward. And a safety violation forces `FAILED_SAFETY` over any success.

## 7. R7 — endpoint integrity

H1 and H2 unchanged · the three gates unchanged · E1–E5 unchanged · **E1 is still not a recovery
metric and E2 still is** · the proposal still authorizes nothing · labels still unread · the
populations are unchanged (20 / 150 / 36 = 206) and the proposal package shows **no drift** from
the accepted freeze. The analyser's endpoint set matches the preregistration's.

## 8. What Stage B would authorize, and what it would not

| | |
|---|---|
| **would authorize** | execution of the **frozen instrument** on the 206-unit population, three independent process executions, the preregistered endpoints E1–E5, and the preregistered verdict |
| **would not authorize** | any modification of the instrument · label access · production inference changes · promotion of shadow conclusions · any claim of accuracy improvement |

The template `docs/SLIC_R4_STAGE_B_EXECUTION_AUTHORIZATION_TEMPLATE.json` carries
`experiment_execution_authorized: false` and `experimental_execution_authorized: false`.

## 9. The standing distinction

**Constructed validation is not population evidence.** VAL-05 demonstrates the instrument can
detect a resource-limited closure and independently find the missing proof. It says nothing about
whether R4's population contains such cases. The review establishes that the instrument is ready
and that the boundary holds; **only the experimental evidence can decide the answer** — whether
SiR's completeness limitations are representational or caused by practical execution constraints.
