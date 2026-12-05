# THE EXPERIMENTAL ARM'S COMPLETION, AND THE THIRD LEDGER DEFECT

**Date:** 2026-12-05
**THE KIND OF EVIDENCE THIS IS:** OPERATIONAL AND ENGINEERING EVIDENCE. **Nothing here is a finding about cognition.**
**Why this document exists:** the execution's authorised scope was exhausted and the ledger was found to be **missing 38 of the 96 completed units**. Both facts are recorded here, and so is the repair.

---

## 1. THE EXECUTION IS COMPLETE

```
the scope consumed: 96 of 240
the experimental arm: 96 of 96 consumed
the completed units: 96
the failed units: 0
the cells: C0 24, C1 24, C2 24, C3 24
```

**THE EXPERIMENTAL ARM IS COMPLETE, WITH ZERO FAILURES, AND THE DRIVER EXITED CLEANLY** — it did not crash, it consumed its authorised scope and stopped. **The 144 units of the confirmatory arm remain unexecuted, and they require a separate authorisation**; they are the units the successor package covers.

**THE SEAL HOLDS.** The 47 bound files verify against the seal, with zero moved, and the seal's own record says `the_seal_is_INTACT_at_seal_time: True` with zero violations.

---

## 2. THE THIRD DEFECT: THE LEDGER WAS NOT RECORDING THE COMPLETED UNITS

**THE SYMPTOM.** 96 units completed. The ledger held **58** cell-run entries. **38 completed units had no ledger entry at all.**

**THE CAUSE — AND IT IS A REAL DEFECT IN THE CONTROL CHAIN, NOT A COSMETIC ONE.** The ledger's append path is `scripts/sir_ice_guarded_launcher.py`'s `record_unit_outcome`. **The v2 driver does not use the launcher.** It calls the scheduler's `execute()` directly, and the scheduler does not append to the ledger. So from the moment the v2 driver took over, **every unit it completed was executed correctly and recorded nowhere.** The 58 recorded units span 2026-11-30 to 2026-12-03T19:34; the 38 unrecorded ones span 2026-12-03T21:57 onward. **The boundary is the driver handover.**

**WHY THIS MATTERS MORE THAN THE OTHER TWO DEFECTS.** The ledger is the append-only record that ties *what the execution did* to *the bytes that show it did it*. A unit that is not in the ledger is a unit whose evidence exists on disk but is **not bound into the chain** — so a reader could not detect its removal or tampering from the chain alone. **The evidence was never at risk; the RECORD of it was incomplete.**

**THE REPAIR.** The 38 units were appended using **the launcher's own `record_unit_outcome` function — the same code path that should have run**, not a reimplementation of it. The units were appended in **the order they completed**. Each entry carries:

- the unit's directory,
- the status `COMPLETE`,
- the artefact's path, and
- **the artefact's sha256, computed from the live file.**

**THE VERIFICATION:**

```
the ledger's entries: 62 -> 100
the bound verifier: (True, [])
the completed units still NOT recorded: 0
the artefact hashes that differ from the live files: 0
```

**Every one of the 96 completed units is now in the chain, every artefact hash matches the live bytes, and the bound verifier accepts the chain.**

---

## 3. WHAT WAS NOT DONE, AND WHY

**THE REGISTER WAS NOT APPENDED TO.** The register is a **BOUND** file, so appending to it moves the package's digest and invalidates the grant that authorises the execution in progress. That is why `reconcile_to_register_rows` **returns the rows as text and does not write them**: the operator appends them to the register **after** the execution completes, and the package is re-frozen afterwards. **That is the designed sequence, and the execution has now completed, so the reconciliation is ready to be applied** — as part of the re-freeze that the re-issue requires.

**THE BOUND FILES WERE NOT TOUCHED.** The 47 bound digests verify, unchanged. **The ledger is UNBOUND**, which is exactly why it could be appended to without invalidating anything — the launcher says so in its own docstring.

---

## 4. THE LESSON

**A CONTROL CHAIN HAS A PATH, AND EVERY LINK ON IT MUST BE EXERCISED.** The launcher seals, runs, verifies and **records**. The v2 driver used the launcher for the **first two** and reimplemented the third by calling the scheduler directly. **The reimplementation was functionally equivalent for the science — the units ran correctly, produced correct artefacts, and consumed the correct scope — but it was NOT equivalent for the control chain, because the recording step lives in the launcher.**

**THE FAILURE MODE IS WORTH NAMING EXACTLY: THE REIMPLEMENTATION WAS MORE PERMISSIVE THAN THE ORIGINAL.** The driver's own scope accounting was authoritative and correct. But the ledger — the append-only chain — was downstream of a component the driver bypassed. **A reimplementation that is equivalent in behaviour can still differ in what it records, and the difference is invisible until something counts.**

**THE DETECTION WAS A COUNT, NOT A CRASH.** Nothing errored. The run completed, the scope was consumed, the seal held, and the driver exited cleanly. **The defect was found because someone counted the ledger's entries against the completed units** — 58 against 96. **The counting is now a standing check, and it is cheap.**

**AND THE PROOF THAT THE REPAIR IS RIGHT IS THE VERIFIER.** The chain was rebuilt by the bound code path, and the bound verifier accepts it. The repair did not require a reimplementation, an exception, or a special case.

---

## 5. THE STANDING CHECK, ADDED

**THE COMPLETED-UNITS-VERSUS-LEDGER-ENTRIES RECONCILIATION IS NOW PART OF THE READINESS VERIFICATION.** It is a count, and it must be **zero**. It is cheap enough to run at every gate, and it is the check that would have caught this on the day.
