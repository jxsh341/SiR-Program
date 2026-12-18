# R8 verification index

**FOR THE OWNER's INDEPENDENT CHECK OF THE CRITICAL TRUST-BOUNDARY PROPERTIES.**

## THE IDENTIFIERS

| what | the value |
|---|---|
| **The R8 protocol revision** | `12de50a9b11b7f3ac3dfa21c98da2a0a22db2c66` |
| **R8's pinned implementation** | `e3886487b9c52ecc90f13bfebf83f8b23585fb17` |
| The trust-store implementation | `C:/Users/user/SIR program/scripts/sir_next1_capacity_enforcement.py` |
| The authority verifier | `C:/Users/user/SIR program/scripts/sir_next1_capacity_authority.py` |
| The R8 verification record | `C:/Users/user/SIR program/docs/SIR_NEXT1_CAPACITY_C14_CORRECTION_VERIFICATION.json` |
| The R8 protocol document | `C:/Users/user/SIR program/docs/SIR_NEXT1_CAPACITY_CHARACTERISATION_PROTOCOL.md` |
| The approved-binding record | `C:/Users/user/SIR program/docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json` |

**THE PINNED IMPLEMENTATION IS WHAT THE GATE RUNS.** THE BINDING RECORD READS THE PIN OUT OF THE PROTOCOL DOCUMENT RATHER THAN CARRYING A HAND-COPIED HASH, SO THE TWO CANNOT DISAGREE.

## THE COMMIT CHAIN, OLDEST FIRST

- `75b75526b81ffe8bbfde06474868f121566a7706` — Re-sign the approved-binding record against R7 and regenerate the proposal.
- `803fbb66cd47c7b24acea3fa200bb0c49c0ddd39` — Record the C13 correction verification and the defect-to-test mapping.
- `6f1d5e2831fdada289c0e54655c8aaf849c45b66` — Make the approved-binding test honour its own stated intent.
- `e3886487b9c52ecc90f13bfebf83f8b23585fb17` — CORRECT THE ANCHOR's STORAGE LOCATION AND THE INITIALIZATION PATH.
- `12de50a9b11b7f3ac3dfa21c98da2a0a22db2c66` — R8: MOVE THE ANCHOR OUT OF THE LEDGER DIRECTORY AND MAKE INITIALIZATION EXPLICIT.
- `6a9a18fa8b487579a15f0b31547242aac8147f80` — Teach C4's live-authority builder to name the protected trust store.
- `94f4e4d6eadef26868cb4d6a5c58fda04177a068` — Re-sign the approved-binding record against R8 and regenerate the proposal.
- `88a02f9580ef7cf8784be07fb5a77dfd8bf5938c` — Record the C14 correction verification and the defect-to-test mapping.
- `4ccc90210ee72d8cfb6e762fcbaf82dc7896cc51` — Audit the runtime-never-creates-the-store claim statically.
- `748f5346cf24453745c8ba4229b595ea0f87ab73` — Cross-check every frozen section 8 threshold against the code by value.
- `51622852e42b0bee3dde98e945ab0407b2fa2903` — Record the governance verification against the live state.
- `b64011bbdeb0f68aa7b44abc5b99a06c3bd720cb` — Prove the whole-repository failures are pre-existing by controlled comparison.

## THE CRITICAL PROPERTIES, MAPPED TO EXACT LOCATIONS

**EVERY LINE NUMBER BELOW IS THE LINE **AT THE PINNED IMPLEMENTATION**, AND IT IS IDENTICAL IN THE WORKING TREE — SO WHAT YOU INSPECT IS WHAT THE GATE RUNS.**

### **THE STORE IS PROVISIONED EXPLICITLY, NOT BY RUNTIME CODE.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_provision_trust_store`
- **the line at the pin:** 710
- **the line in the working tree:** 710 — **IDENTICAL**
- **what to check:** `the_provision_trust_store` IS THE ONLY FUNCTION THAT CREATES THE STORE. IT REFUSES OVER AN EXISTING STORE (LINE 730-743), CREATES THE DIRECTORY ONLY ONCE (LINE 744), AND GENERATES A FRESH `the_store_instance_id` FROM `os.urandom(32)` (LINE 748) — SO A RE-PROVISION ALWAYS YIELDS A DIFFERENT IDENTITY.

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '702,740p'
```

### **THE RUNTIME REFUSES A MISSING STORE RATHER THAN CREATING IT.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_TrustStoreLock`
- **the line at the pin:** 801
- **the line in the working tree:** 801 — **IDENTICAL**
- **what to check:** `the_TrustStoreLock.__enter__` CHECKS `is_dir()` AND RAISES `the_LedgerUnverifiable` IF THE STORE IS ABSENT. **IT CREATES NOTHING.** THE ONLY `mkdir` IN THE MODULE's RUNTIME PATHS CREATES THE *LEDGER's* DIRECTORY, AND IT IS REACHED ONLY AFTER THIS LOCK IS ACQUIRED.

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '793,831p'
```

### **THE STORE's IDENTITY IS BOUND INTO THE AUTHORITY AS A REQUIRED FIELD.**

- **the file:** `scripts/sir_next1_capacity_authority.py`
- **the symbol:** `the_ledger_trust_store_identity`
- **the line at the pin:** 480
- **the line in the working tree:** 480 — **IDENTICAL**
- **what to check:** IT IS A MEMBER OF THE REQUIRED-FIELD SET, SO AN AUTHORITY OMITTING IT IS REFUSED FOR BEING INCOMPLETE — NOT FOR A SUBSEQUENT MISMATCH.

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_authority.py | sed -n '472,510p'
```

### **THE STORE's IDENTITY IS RECOMPUTED DURING LIVE VERIFICATION.**

- **the file:** `scripts/sir_next1_capacity_authority.py`
- **the symbol:** `the_ledger_trust_store_identity`
- **the line at the pin:** 773
- **the line in the working tree:** 773 — **IDENTICAL**
- **what to check:** THE BINDING PASSES THE LIVE STORE's PATH (`the_paths.get("ledger_trust_store")`) AND THE AUTHORITY's CLAIMED IDENTITY. **THE GATE RECOMPUTES THE IDENTITY FROM THE LIVE STORE AND COMPARES.**

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_authority.py | sed -n '765,803p'
```

### **THE JOURNAL's HASH CHAIN DETECTS MODIFICATION.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_trust_journal_read`
- **the line at the pin:** 840
- **the line in the working tree:** 840 — **IDENTICAL**
- **what to check:** READS AND VERIFIES THE APPEND-ONLY CHAINED JOURNAL.

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '832,870p'
```

### **THE JOURNAL's LENGTH AND HEAD ARE WITNESSED SEPARATELY.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_trust_state_read`
- **the line at the pin:** 893
- **the line in the working tree:** 893 — **IDENTICAL**
- **what to check:** THE STATE RECORD HOLDS THE JOURNAL's EXACT LENGTH AND HEAD DIGEST — **WHICH IS WHAT DETECTS A VALID SUFFIX TRUNCATION, WHICH A HASH CHAIN ALONE CANNOT.**

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '885,923p'
```

### **THE CROSS-PROCESS LOCK LIVES ON THE PROTECTED SIDE.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_TrustStoreLock`
- **the line at the pin:** 781
- **the line in the working tree:** 781 — **IDENTICAL**
- **what to check:** THE LOCK FILE IS `the_trust_store_root()/the_trust_store.lock` — INSIDE THE STORE, NOT BESIDE THE LEDGER. **THE STORE's LOCK IS TAKEN FIRST, THEN THE LEDGER's LOCK, AND THAT ORDER IS FIXED EVERYWHERE.**

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '773,811p'
```

### **THE SPEND IS COUNTED FROM THE PROTECTED SIDE.**

- **the file:** `scripts/sir_next1_capacity_enforcement.py`
- **the symbol:** `the_ledger_state`
- **the line at the pin:** 1454
- **the line in the working tree:** 1454 — **IDENTICAL**
- **what to check:** TAKES THE STORE AS AN ARGUMENT AND DERIVES THE SPEND FROM THE PROTECTED ANCHOR.

```bash
git -C "C:/Users/user/SIR program" show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | sed -n '1446,1484p'
```

## THE LIVE TRUST STORE

| what | the value |
|---|---|
| **the live root** | `C:\Users\user\.sir\next1-capacity\ledger-trust` |
| **the live identity** | `9ab48e8940ad987fbcef61b1079c6c1f50bd706863e4b8c1f2225b1a100adfc4` |
| the root record | `the_trust_root.json` |
| the state record | `the_trust_state.json` |
| the journal | `the_anchor_journal.jsonl` |
| the protection applied | `the_windows_acl` — applied, recorded in the state file |

**THE STORE IS OUTSIDE THE REPOSITORY AND OUTSIDE THE LEDGER DIRECTORY.** ITS JOURNAL IS CURRENTLY EMPTY (0 BYTES), WHICH IS CORRECT: **NO WORKLOAD HAS EVER BEEN RESERVED.**

## THE FOUR PROPERTIES YOU CAN CHECK IN ONE COMMAND

```bash
cd "C:/Users/user/SIR program"
git cat-file -t 12de50a9b11b7f3ac3dfa21c98da2a0a22db2c66
git cat-file -t e3886487b9c52ecc90f13bfebf83f8b23585fb17
git show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_enforcement.py | grep -n "mkdir\|the_trust_store.lock\|is_dir()"
git show e3886487b9c52ecc90f13bfebf83f8b23585fb17:scripts/sir_next1_capacity_authority.py | grep -n "the_ledger_trust_store_identity"
```

## THE GOVERNANCE STATE AT THE TIME OF WRITING

- The authority is **PROPOSED and UNISSUED** — it lives in `authorization/ungranted/`, carries no approval signature, and grants no NEXT-1 execution authority.
- **No NEXT-1 unit has been consumed. No workload, worker or task has been created. The output root does not exist. The Icarus substrate is unmodified.**

## WHERE TO READ THIS FROM

**THE COMMITTEE's REPOSITORY INTERFACE CAN NOW READ EVERYTHING BELOW.**
THE BRANCH IS `next/next1-r3` IN `jxsh341/SiR-Program`.

**READ THIS INDEX AT THE BRANCH NAME `next/next1-r3`, NOT AT A COMMIT SHA.
A COMMIT CANNOT CONTAIN ITS OWN SHA, SO A FIXED SHA HERE WOULD ALWAYS POINT
AT A COMMIT THAT PREDATES THIS SECTION. THE BRANCH NAME ALWAYS RESOLVES TO
THE LATEST COMMIT, WHICH IS THE ONE CARRYING THIS SECTION.**

| the artefact | the ref to read it at |
|---|---|
| `scripts/sir_next1_capacity_enforcement.py` | `e3886487b9c52ecc90f13bfebf83f8b23585fb17` |
| `scripts/sir_next1_capacity_authority.py` | `e3886487b9c52ecc90f13bfebf83f8b23585fb17` |
| `docs/SIR_NEXT1_CAPACITY_CHARACTERISATION_PROTOCOL.md` | `e3886487b9c52ecc90f13bfebf83f8b23585fb17` |
| `docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json` | `e3886487b9c52ecc90f13bfebf83f8b23585fb17` |
| `docs/SIR_NEXT1_CAPACITY_C14_CORRECTION_VERIFICATION.json` | `next/next1-r3` |
| `docs/SIR_NEXT1_R8_VERIFICATION_INDEX.md` (this file) | `next/next1-r3` |

**THE FIRST FOUR ARE AT THE PIN BECAUSE THE PIN IS WHAT THE GATE RUNS. THE
LAST TWO WERE ADDED AFTER THE PIN, SO THEY ARE READ AT THE BRANCH HEAD.**

**EVERY LINE NUMBER IN THE PROPERTY TABLE ABOVE WAS RE-EXTRACTED FROM THE
BLOB THE REMOTE SERVES, NOT ONLY FROM THE LOCAL WORKING TREE — AND ALL EIGHT
MATCHED.** THE LINE REFERENCES ARE THEREFORE VALID FOR A READER WHO HAS ONLY
THE REMOTE.

**THE APPROVER's PRIVATE KEY IS NOT IN THE REPOSITORY AND WAS NOT IN THE
PUSH.** IT IS PROVISIONED AT `C:\Users\user\.sir\approver\approved_binding_private_key.pem`,
OUTSIDE THE REPOSITORY, AND `git ls-files` SHOWS **NO** TRACKED KEY FILE. THE
COMMITTED RECORD CARRIES ONLY THE KEY's FINGERPRINT
(`1df5d77a7aa9e81f7dea30ebb960554264f8384856fd1a46cedf03a19844bc87`) AND
ITS SIGNATURE — **WHICH IS EXACTLY WHAT MAKES THE APPROVAL
NON-SELF-APPROVED.**
