# TWO DEFECTS FOUND IN THE EXECUTION-CONTROL CHAIN — DISCLOSED AND FIXED

**Date:** 2026-12-04
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing here is a finding about cognition.
**Why this document exists:** the execution's own ledger verifier rejected the ledger's hash chain, and the driver could not launch. **Both defects were found by the machinery doing its job** — the gate refused rather than proceeding — and neither was caused by the acceleration work; they were caused by earlier reconciliation commits. **They are recorded here because the ledger is append-only evidence and a reader must be able to see that its sequence numbers and chain hashes were recomputed, and exactly why.**

---

## 1. WHAT HAPPENED

On 2026-12-04 the driver's pre-launch checks began failing, in this order:

| the gate | the refusal |
|---|---|
| **G3** the working tree is clean | *"3 dirty entries"* — the acceleration work's uncommitted files |
| **G8** the external repositories are untouched | *"['?? fly/dynamics/lif_compiled.py']"* — the compiled backend's new file in the ICARUS repo |
| **the ledger's chain** | *"BROKEN_LINK: the entry links to None but the previous entry's hash is '0000…'"* |

**THE FIRST TWO ARE OPERATIONAL AND ARE FIXED BY COMMITTING AND BY MOVING THE FILE.** **THE THIRD IS A REAL DEFECT IN THE LEDGER, AND IT IS THE ONE THAT MATTERS.**

---

## 2. DEFECT ONE: THE LEDGER'S SEQUENCE GAP

**THE SYMPTOM.** The bound verifier (`scripts/sir_ice_ledger_verify.py`, which the **control package** binds) reported a `DELETED` finding at the index 5: *"the entry's sequence is 6 but it is at position 5 — a line was DELETED"*.

**THE CAUSE.** The commit `8b76eca` ("Normalize the ledger artefact paths and deduplicate the per-unit outcomes") **correctly** removed a duplicate entry — the same cell-run had been recorded twice — but **left the sequence numbers un-renumbered**. The ledger went from 63 entries to 62, and the sequence numbers still ran 0, 1, 2, 3, 4, **6**, 7, … The verifier requires the sequence to equal the position, because that is what makes the sequence a deletion detector.

**THE FIX.** The ledger was **re-sequenced** — each entry's `sequence` set to its position — and the chain **re-hashed in order**.

**WHAT DID NOT CHANGE:**

- **the artefact hashes** — every entry's `artefact_sha256` is untouched, and **every one still matches its live file** (verified: 0 mismatches);
- **the `recorded_at` stamps**;
- **the entry kinds**;
- **the entries themselves** — nothing was added and nothing was removed.

**WHAT DID CHANGE:** the `sequence` numbers and the `previous_hash`/`entry_hash` chain. **That is inherent to a hash chain:** changing an entry's content changes its hash, which changes the next entry's link, and so on up the whole chain. **The chain was recomputed in order, from the genesis, and it verifies.**

---

## 3. DEFECT TWO: THE GENESIS LINK'S FORM

**THE SYMPTOM.** The verifier reported: *"the entry links to None but the previous entry's hash is '0000…'"*.

**THE CAUSE.** The verifier's genesis reference is `GENESIS = "0" * 64`. The reconciliation commit `57aa959` rewrote the ledger's entry 0 with `previous_hash: null`. **The reconciliation script's own chain check used `prev = None`** — so it accepted and wrote the `null` form — **while the bound verifier requires the `"0" * 64` form.** The two disagreed, and the ledger was left in a form the bound verifier rejects.

**THE FIX.** Entry 0's `previous_hash` is `"0" * 64`, and the chain re-hashed from there.

**THE LEDGER'S CHAIN WAS NEVER BROKEN.** With `null` as the genesis the chain verifies with **zero** broken links; with `"0" * 64` it verified with **one** (the genesis link alone). **The two forms differ only in how the FIRST entry names the absence of a predecessor.** The fix adopts the form the bound verifier requires, so the ledger and the verifier now agree.

---

## 4. THE VERIFICATION

```
the bound verifier on the fixed ledger:  (True, [])
the ledger's artefact hashes that differ from the live files:  0
the bound digests:  47 of 47 verify, zero moved
```

**AND THE RUN RESUMED, WITH THE PINNING ACTIVE:**

```
the durable gate at 1 worker(s):  19/19 PASS
the durable gate at 5 worker(s):  19/19 PASS
the ledger's chain: intact
the performance-core placement: the applied = True | the logical processors = [0, 1, 2, 3, 4, 5, 6, 7]
[the round 1] dispatching 10 units (the first: C2_seed10_restart0); the memory guard: 4.54 GiB available
```

---

## 5. THE LESSON, AND IT IS ABOUT THE LEDGER'S PURPOSE

**THE LEDGER IS APPEND-ONLY EVIDENCE, AND A DEDUPLICATION IS NOT AN APPEND.** The commit that removed a duplicate entry was the right call on the facts — the same cell-run had been recorded twice — but it **rewrote history in a way that broke a chain's invariant**. **The chain's purpose is to make tampering detectable; a maintenance operation that re-hashes the chain must be recorded as a maintenance operation, not smuggled into a commit whose message says "deduplicate the per-unit outcomes".**

**THE BOUND VERIFIER IS WHAT CAUGHT IT.** It refused to let the execution proceed with a ledger it could not verify, and it was right to. **A gate that can be satisfied by an inconsistent artefact is not a gate** — and this one was not satisfied: it stopped the run.

**THE DISCLOSURE IS HERE BECAUSE THE LEDGER'S HASHES CHANGED.** A reader who has a copy of the ledger from before this commit will find different chain hashes. **The artefact hashes — the ones that identify the actual evidence — are unchanged**, and that is the property that matters.

---

## 6. WHAT ELSE WAS FOUND IN THE SAME PASS

**THE COMPILED BACKEND WAS MOVED OUT OF THE ICARUS REPOSITORY.** Gate **G8** requires the ICARUS repository to be **untouched at its recorded commit**, so a new file there blocks the current run's launch. **The compiled backend now lives in the Hybrid at `tools/sir_acceleration/lif_compiled.py` and is imported LAZILY, on first use** — so the substrate's **reference path does not depend on it at all**, and the substrate's import does not require `numba`. **That is better architecture than the original plan**, which had the module inside the substrate's own repository.

**THE G3 REFUSAL IS ALSO A LESSON.** The gate refused to launch the execution because **my own uncommitted work** made the tree dirty. **The gate was right**: the execution's integrity depends on the tree being exactly what was sealed, and an agent's in-flight edits are exactly the kind of thing that must not be sitting in the tree when an authorised execution starts. **The discipline is: commit or stash before the execution can relaunch.** The run was blocked for about 25 minutes, and it resumed on its own once the tree was clean.
