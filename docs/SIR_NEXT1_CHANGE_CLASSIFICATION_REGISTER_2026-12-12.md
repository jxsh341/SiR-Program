# NEXT-1 — Change Classification Register

> **THE GOVERNING ARTEFACT FOR THE THREE TRACKS.** **EVERY PROPOSED CHANGE TO
> NEXT-1 IS CLASSIFIED HERE **BEFORE** IT IS IMPLEMENTED, **BECAUSE **THE OWNER's
> RULE IS EXPLICIT: "**ANY PROPOSED CHANGE THAT AFFECTS EXECUTION IDENTITY,
> PROTOCOL SEMANTICS OR THE REQUIRED VERIFICATION PROPERTIES MUST BE EXPLICITLY
> CLASSIFIED BEFORE IMPLEMENTATION. **WE SHOULD NOT ACCIDENTALLY TURN AN
> OPTIMIZATION INTO AN UNREVIEWED PROTOCOL AMENDMENT.**"
>
> **THE FROZEN PACKAGE IS UNTOUCHED. NOTHING IN THIS REGISTER AMENDS IT.**

---

## 1. The three questions every change must answer

| The question | What it means |
|---|---|
| **Q1 — DOES IT AFFECT THE EXECUTION IDENTITY?** | **Does it change what the identity record binds — the code, the data, the configuration, the parameters, the protocol, the substrate — so that two executions under different answers are not the same execution?** |
| **Q2 — DOES IT AFFECT PROTOCOL SEMANTICS?** | **Does it change what the experiment MEANS — the arms, the sequence, the outcome, the acceptance criteria, the analysis?** |
| **Q3 — DOES IT AFFECT THE REQUIRED VERIFICATION PROPERTIES?** | **Does it change WHAT MUST BE PROVEN, HOW OFTEN, OR AGAINST WHICH REFERENCE — **AND THEREFORE WHETHER THE REVIEWER's ASSURANCE REQUIREMENTS ARE STILL MET?** |

**AND THE THREE DISPOSITIONS:**

- **A — **MAY PROCEED NOW AS INFRASTRUCTURE.**** **IT TOUCHES **NO** BOUND PATH,
  **CHANGES **NO** PACKAGE ARTEFACT, **AND IS ADOPTED BY THE **NEXT** PACKAGE ONLY
  AFTER REVIEW.**
- **B — **SPECIFICATION ONLY.**** **THE CHANGE IS DESIGNED AND DOCUMENTED HERE,
  **AND IMPLEMENTED **AFTER** THE INDEPENDENT REVIEW HAS ESTABLISHED THE
  PROPERTIES IT MUST SATISFY.**
- **C — **REQUIRES A NEW PACKAGE, A NEW IDENTITY AND A NEW REVIEW.**** **IT **MAY
  NOT** BE IMPLEMENTED INTO THE PACKAGE UNDER REVIEW, **AND ITS ADOPTION IS AN
  EXPLICIT, SEPARATE ACT.**

---

## 2. The register

| # | The proposed change | Q1 identity | Q2 protocol | Q3 verification | **Disposition** | The track |
|---|---|---|---|---|---|---|
| **R1** | **THE SUBSTRATE DATA's IDENTITY** — an exact file inventory, raw-byte content hashes, the location's classification, and a binding to the pinned code commit, verified before execution | **YES** — **THE IDENTITY MUST NOW BIND **THE DATA** AND NOT ONLY THE CODE** | **NO** — **THE DATA IS THE SAME DATA; **ONLY ITS IDENTITY IS ADDED** | **YES** — **IT ADDS A REQUIRED VERIFICATION** | **A** (the tooling) **+ C** (the binding) | **2** |
| **R2** | **THE INTERFACE AUTHORITY** — recording, explicitly, that the pinned commit's `FlySubstrate` interface is the authoritative one for NEXT-1, and that neither the pinned implementation nor the live tree may be silently substituted | **YES** — **IT IS A STATEMENT ABOUT WHAT THE SUBSTRATE **IS**** | **NO** | **NO** | **B** — **THE DETERMINATION IS DOCUMENTED HERE; **THE BINDING IS C** | **2** |
| **R3** | **THE SUBSTRATE PIN's DURABILITY** — the pinned commit `d403a39` lives on the Icarus repository's **feature branch** `feature/ica-g2-g3-remediation` and is **on no tag**, so it is not protected against loss or force-push | **YES** — **IF THE PINNED COMMIT MOVES, THE SUBSTRATE MOVES** | **NO** | **YES** — **AN UNPROTECTED COMMIT IS A PIN THAT CAN DISAPPEAR** | **A** (the tag may be created **now** — **it creates nothing in SiR and changes no package**) **+ C** (the manifest must name the tag) | **2** |
| **R4** | **THE LEDGER's EXTERNAL ANCHOR** — a committed head hash and entry count, at a fixed cadence, with preserved earlier anchors and a defined trust boundary | **YES** — **IT CHANGES WHAT THE EXECUTION's EVIDENCE IS BOUND TO** | **NO** | **YES** — **IT ADDS A REQUIRED VERIFICATION AND **DEFINES THE ATTACKER CLASSES** | **B** — **THE THREAT MODEL AND THE DESIGN ARE SPECIFIED NOW; **THE IMPLEMENTATION IS C** | **1 → 3** |
| **R5** | **THE VERIFICATION's COST** — caching the immutable blob digests so that the per-dispatch check re-hashes the loaded files instead of re-running `git show` per file, **AND caching the shadow scan's path resolutions per module object** | **NO** — **THE SUBSTRATE, THE CONFIGURATION AND THE PARAMETERS ARE UNCHANGED** | **NO** | **YES** — **IT CHANGES **HOW OFTEN** AND **AGAINST WHAT REFERENCE** THE CHECK RUNS** | **B** — **THE MEASUREMENT AND THE DESIGN ARE DONE; **THE IMPLEMENTATION WAITS FOR THE REVIEWER's ASSURANCE REQUIREMENTS (Q-R5), **AND THE PRE-DISPATCH ENFORCEMENT IS NOT WEAKENED** | **3** |
| **R6** | **THE D3/D5 ACCEPTANCE TESTS** — the realised-record independence test, the eight edge cases, and the label-permutation test | **NO** | **YES** — **THE ACCEPTANCE CRITERIA ARE THE PROTOCOL's** | **YES** | **C** — **AND THE OWNER HAS ALREADY RULED: "**I WOULD NOT SETTLE D3's CONSTRUCTION OR D5's DERIVATION UNTIL THAT REVIEW IS COMPLETE**" | **1** |
| **R7** | **THE REUSABLE INFRASTRUCTURE** — `infrastructure/` (the data identity, the read guard), outside every bound path | **NO** | **NO** | **NO** — **IT ADDS TOOLING, NOT REQUIREMENTS** | **A** — **MAY PROCEED NOW** | **2, 3** |
| **R10** | **THE DATA IDENTITY's **SCOPE** — **AN IDENTITY BUILT OVER **THE OBSERVED READ CLOSURE** (2 FILES) **RATHER THAN OVER A DIRECTORY LISTING** (1,078 FILES) | **YES** — **THE IDENTITY NOW BINDS **WHAT THE EXECUTION READS**, NOT A DIRECTORY** | **NO** | **YES** — **IT ADDS A REQUIRED VERIFICATION** | **A** (the tooling) **+ C** (the binding) | **2** |
| **R11** | **THE READ GUARD** — **THE EXECUTION's READS ARE OBSERVED **AT RUN TIME** AND **ANY FILE OUTSIDE THE BOUND IDENTITY IS REFUSED** | **YES** — **IT BINDS THE EXECUTION's ACTUAL INPUTS** | **NO** | **YES** | **A** (the tooling) **+ C** (the enforcement in the execution path) | **2** |
| **R12** | **THE GRADED LOCATION VERDICT** — **`IMMUTABLE_STORE` / `MUTABLE_WORKING_TREE` / `MUTABLE_ORDINARY_DIRECTORY`, **ESTABLISHED FROM **THE FILESYSTEM's ATTRIBUTES AND THIS PROCESS's ACTUAL WRITE ACCESS** | **NO** | **NO** | **YES** — **IT CHANGES WHAT "IMMUTABLE" MEANS** | **A** — **DONE** | **2** |
| **R14** | **THE CONTENT-ADDRESSED STORE** — **THE OBSERVED CLOSURE (3 FILES, 1,079,929 BYTES) **COPIED** INTO A DIRECTORY **NAMED BY ITS AGGREGATE DIGEST**, **THE FILES READ-ONLY, **THE DIGESTS VERIFIED INDEPENDENTLY, **AND **THE VERDICT GRADED (`IMMUTABLE_STORE` / `READ_ONLY_FILES_DIGEST_VERIFIED` / `MUTABLE`)** | **YES** — **THE EXECUTION's DATA PATH **CHANGES**, **AND THE NEXT PACKAGE MUST BIND THE STORE's IDENTITY** | **NO** | **YES** — **IT ADDS A REQUIRED VERIFICATION** | **A** (the store exists and is verified) **+ C** (the binding) | **2** |
| **R15** | **THE CLOSURE's COMPLETENESS **ACROSS THE EXECUTION PATH** — **THE CLOSURE IS **RE-DERIVED BY OBSERVATION** OF A LOAD **AND** A CUE-PRESENTATION AND ACQUISITION PATH, **AND THE READ GUARD COVERS `builtins.open`, `io.open` **AND** `os.open`** | **NO** | **NO** | **YES** — **IT ESTABLISHES **WHAT MUST BE BOUND** | **A** — **DONE** | **2** |
| **R16** | **THE REPRODUCIBLE INFRASTRUCTURE VERIFICATION** — **ONE COMMAND THAT RUNS THE TESTS, **RE-DERIVES THE CLOSURE, **RE-VERIFIES THE STORE **AND** RE-CHECKS THE FROZEN PACKAGE, **PRINTING **EVERY** NUMBER IT CLAIMS** | **NO** | **NO** | **NO** | **A** — **DONE** | **1, 2, 3** |
| **R13** | **THE INTERNAL-METADATA VALIDATION** — **THE VERIFIER REFUSES AN IDENTITY WHOSE **SCHEMA, SCOPE, FILE COUNT, TOTAL BYTES OR AGGREGATE DIGEST** DISAGREE WITH EACH OTHER** | **NO** | **NO** | **YES** — **IT ADDS A REQUIRED VERIFICATION** | **A** — **DONE** | **2** |
| **R8** | **THE 336-UNIT DESIGN** | — | — | — | **UNCHANGED — **THE OWNER HAS RULED: "**DON'T REDUCE THE 336 UNITS**" | — |
| **R9** | **THE VERIFICATION's STRENGTH** | — | — | — | **UNCHANGED — **THE OWNER HAS RULED: "**DON'T WEAKEN VERIFICATION**"** AND "**WE MUST NOT WEAKEN THE PRE-DISPATCH ENFORCEMENT MERELY TO RECOVER RUNTIME**" | — |

---

## 3. What R5 would actually save, **and why it is B and not A**

**THE MEASUREMENT, ON THE REAL PINNED SUBSTRATE:**

| The component of one verification | The measured cost | The share |
|---|---:|---:|
| **The 9 `git show` subprocesses** | **578.4 ms** | **76.7%** |
| **The shadow scan's 476 `_is_inside` path resolutions** (447 `sys.modules` entries × the pinned top-level names, at 0.35 ms each) | **164.8 ms** | **21.8%** |
| **The SHA-256 of the file's bytes, the `stat`, the dictionary building, the `sys.modules` walk** | **11.4 ms** | **1.5%** |
| **THE MEASURED TOTAL** | **754.7 ms** | **100%** |

**AND THE RECONCILIATION THE REVIEWER ASKED FOR: **THE "**648 ms**" WAS NINE
`git show` CALLS AT AN EARLIER MEASUREMENT'S **72 ms** PER CALL, **AND THE
"**820 ms**" WAS THE **WHOLE** VERIFICATION. **THE GAP WAS **NOT** UNEXPLAINED
WORK: **IT WAS **THE SHADOW SCAN'S **165 ms** OF PATH RESOLUTION, **WHICH WAS
THE **SECOND** REDUNDANT-WORK TARGET **AND **HAD NOT BEEN IDENTIFIED**.**

**SO THE 0.82 s IS **NOT** THE COST OF PROVING THE PIN — **IT IS THE COST OF
RE-DERIVING **AN IMMUTABLE FACT** (the blob at a fixed commit) **THROUGH A
SUBPROCESS, 2,055 TIMES PER UNIT.****

**THE DESIGN THAT PRESERVES THE PROPERTY EXACTLY:** **THE BLOB DIGEST AT A GIVEN
COMMIT **CANNOT CHANGE** — **THAT IS GIT's CONTENT-ADDRESSING** — **SO THE DIGEST
MAY BE RESOLVED **ONCE PER UNIT** AND SEALED INTO THE VERIFICATION EVIDENCE,
**AND THE PER-DISPATCH CHECK BECOMES "**RE-HASH THE LOADED FILE AND COMPARE IT
WITH THE SEALED BLOB DIGEST**", **WHICH IS **THE SAME COMPARISON** THE CURRENT
CODE MAKES, **ONLY WITHOUT THE SUBPROCESS.****

**THE PROPERTY THAT MUST NOT CHANGE — **AND IT IS THE ONE THE COLD REVIEW
FOUND MISSING: "**EVERY MODULE ACTUALLY LOADED FROM THE PINNED ROOT IS VERIFIED
AGAINST ITS OWN BLOB AT THE PINNED COMMIT, NOT ONLY AGAINST THE ENUMERATED
LIST**" (the module's own comment, at `prototypes/sir_next1_substrate_pinning.py`
line 265, recording the bypass where an in-place edit to a loaded-but-unenumerated
submodule was not caught).****

**THE CONSEQUENCE: **THE CHECKED PROPERTY IS **UNCHANGED**, **THE COST FALLS FROM
820 ms TO **UNDER 10 ms** PER DISPATCH, **AND THE 157.3 h RECOVERS.**

**BUT IT IS **B**, **NOT A**, **BECAUSE **THE REVIEWER MUST FIRST STATE **WHICH
VERIFICATION PROPERTIES ARE REQUIRED, **AT WHAT FREQUENCY, **AND AGAINST WHAT
REFERENCE** — **AND BECAUSE **A PER-DISPATCH CHECK THAT READS A **CACHED**
DIGEST IS A **DIFFERENT ASSERTION** FROM ONE THAT RE-READS THE BLOB, **EVEN
THOUGH THE TWO AGREE FOR EVERY REACHABLE STATE.**** **THE DISTINCTION IS THE
OWNER's STANDING RULE: **SEMANTIC EQUIVALENCE IS **NOT** AUTHORIZATION
EQUIVALENCE.**

---

## 4. The rule this register enforces

> **NO CHANGE IS IMPLEMENTED INTO THE PACKAGE UNDER REVIEW.**
> **NO CHANGE IS IMPLEMENTED BEFORE IT IS CLASSIFIED HERE.**
> **NO VERIFICATION IS WEAKENED TO RECOVER RUNTIME.**
> **NO UNIT IS REDUCED.**
> **AND EVERY CHANGE THAT REACHES THE PACKAGE DOES SO **THROUGH A NEW PACKAGE,
> WITH A NEW IDENTITY AND A NEW REVIEW — **NOT BY AMENDMENT.**

---

**NO EXPERIMENT WAS RUN. NO UNIT WAS LAUNCHED. NO AUTHORIZATION EXISTS OR IS
IMPLIED. **THE PACKAGE UNDER REVIEW IS UNCHANGED.**
