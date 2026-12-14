# NEXT-1 — Response to the Independent Technical Review R2

> **THE RESPONSE TO **THE REVIEWER's OWN REVIEW**, **AND **THE WORK PROGRAMME FOR
> **THE NEXT PACKAGE.** **IT IS AN **UNBOUND** DOCUMENT: **IT IS **NOT** PART OF
> ANY PACKAGE, **AND **IT CHANGES NOTHING IN **THE R2 REVIEW TARGET**, **WHICH
> IS PRESERVED EXACTLY AS SUBMITTED.**
>
> **THE REVIEW: "NEXT-1 Independent Technical Review — R2", **VERDICT: **RETURN FOR
> REVISION.**** **THE REVIEW TARGET: `review/next1-technical-review-r2` @
> `cf7e9346867fe250c4995e7ac6003a088804d6dd`; **THE ANNOTATED TAG
> `next1-prereg-submitted-r2` RESOLVES TO `e0f7306f4f66fcfeb3a3df86b14dca0584472e6c`** —
> **AND THE REVIEWER WAS RIGHT THAT **THE TWO MUST NOT BE CONFLATED.** **THE
> PROTOCOL DIGEST UNDER REVIEW: `e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`.**

---

## 1. What the review settled, and what it left open — **acknowledged**

| | The reviewer's disposition | Our state |
|---|---|---|
| **D1** | **SETTLED: 336** | **ACCEPTED — **THE 312 MAIN PLUS 24 AUDIT UNITS ARE **UNCHANGED**** |
| **D2** | **SETTLED: +0.25**, the +0.10 magnitude criterion unchanged | **ACCEPTED** |
| **D3** | **SETTLED BY THE REVIEW** — **a deterministic mapping regenerated per seed, held fixed across matched conditions for that seed, with the master seed determining the per-seed mappings, and the checker independently reconstructing the realised table from raw trial records** | **THE DESIGN IS **THE NEXT PACKAGE's ACCEPTANCE CRITERION** — **NOT YET IMPLEMENTED** |
| **D4** | **OPEN — **THE OWNER MUST PUBLISH** | **⚠️ **REQUIRES THE OWNER** — **THE PERMUTATION SEED MUST BE FIXED AND BOUND INTO THE FINAL MANIFEST BEFORE EXECUTION** |
| **D5** | **SETTLED BY THE REVIEW, WITH A PROVENANCE CONDITION** — **a cue-specific magnitude established independently of the outcome labels, deterministic derivation, bit-identical drives for the same cue across outcome classes, and a four-part independent test** | **THE DESIGN IS **THE NEXT PACKAGE's ACCEPTANCE CRITERION** — **NOT YET IMPLEMENTED** |
| **D6** | **OPEN — REQUIRED BEFORE EXECUTION** | **OUTSTANDING — **THE FULL E1 PROOF AGAINST THE ADOPTED COMBINED TREE** |
| **D7** | **OPEN — **THE OWNER MUST APPLY** | **⚠️ **REQUIRES THE OWNER** — **THE PROGRAMME REGISTER ENTRY MUST BE PRESENT IN THE FINAL PACKAGE** |
| **D8** | **SUPPORTED, NOT APPROVED** | **THE MECHANISM STANDS; **THE APPROVAL **IS WITHHELD **PENDING **THE DATA BINDING **AND** **AN EXPLICIT ACCESS BOUNDARY** |
| **D9** | **OPEN — NOT SELECTED**; **D9-a, D9-b, D9-c AND D9-d ARE ANSWERED** | **ACCEPTED. **THE REVIEWER IS RIGHT THAT **NO MEASURED CPU/GPU DIVERGENCE DISTRIBUTION EXISTS**, **AND **THAT SELECTING A TOLERANCE WITHOUT ONE WOULD BE **ARBITRARY** — **SO **NONE IS SELECTED** |

**THE REVIEW'S CENTRAL ASSESSMENT IS ACCEPTED: "**THE CENTRAL SCIENTIFIC DESIGN
REMAINS VIABLE […] **THIS IS NOT A REJECTION OF NEXT-1's SCIENTIFIC QUESTION OR
EXPERIMENTAL DESIGN.**"**

---

## 2. The findings, and their state

| # | The finding | The state |
|---|---|---|
| **1** | **THE 28 FRESH-CHECKOUT FAILURES ARE AN UNRESOLVED PACKAGE-VERIFICATION DEFECT** | **✅ **IMPLEMENTED AND VERIFIED** — **SEE §3** |
| **2** | **D3's CRITERION DOES NOT ESTABLISH INDEPENDENCE OF THE REALISED ASSIGNMENTS** | **🟡 **THE DESIGN IS SETTLED BY THE REVIEW; **THE IMPLEMENTATION IS OUTSTANDING** |
| **3** | **D5's CRITERION DOES NOT CONSTRAIN **THE PROVENANCE** OF THE DRIVE MAGNITUDE** | **🟡 **THE DESIGN IS SETTLED BY THE REVIEW; **THE IMPLEMENTATION IS OUTSTANDING** |
| **4** | **THE LEDGER's INTERNAL HASH CHAIN IS NOT AN EXTERNAL TRUST ANCHOR** | **🟡 **Q-TS IS **SETTLED: **AN INDEPENDENT RFC 3161 TIMESTAMP AUTHORITY**, **AT A PREDECLARED CADENCE, **WITH THE TOKEN PRESERVED AND ITS SIGNATURE AND CERTIFICATE CHAIN VALIDATED DURING VERIFICATION.** **THE MECHANISM IS OUTSTANDING** |
| **5** | **THE CODE/DATA IDENTITY IS NOT YET FULLY BOUND TO EXECUTION** | **🟡 **THE MECHANISM EXISTS (`verify_store(..., the_execution_identity=...)` COMPARING **THE TAG, **THE COMMIT, **THE PIN RECORD's DIGEST **AND** THE DATA AGGREGATE**, **REPORTING EACH AS **MATCH**, **MISMATCH** **OR** **MISSING**); **THE BINDING ITSELF IS OUTSTANDING** |
| **6** | **D8 IS SUBSTANTIALLY IMPLEMENTED BUT NOT APPROVED AS AN UNRESTRICTED INTEGRITY GUARANTEE** | **🟡 **THE ACCESS BOUNDARY IS NOW **EXPLICIT** — **THE READ GUARD COVERS `builtins.open`, `io.open` **AND** `os.open`, **AND **ITS DOCUMENTATION STATES **THAT IT DOES **NOT** COVER **NATIVE EXTENSIONS, **MEMORY-MAPPED ACCESS **OR** ANOTHER PROCESS.** **THE APPROVAL IS WITHHELD** |
| **7** | **THE REVIEW HANDOVER CONTAINS STALE IDENTITY INFORMATION** | **🟡 **CONFIRMED — **THE HANDOVER NAMES `603bb09…` WHERE **THE ANNOTATED TAG RESOLVES TO `e0f7306…`** — **AND **THE HANDOVER **IS PART OF **THE FROZEN R2 TARGET, **SO **THE CORRECTION BELONGS TO **THE NEXT PACKAGE's HANDOVER** |

---

## 3. Finding 1 and I9 — **IMPLEMENTED AND VERIFIED**

**THE REVIEWER's REQUIREMENT: "**A CLEAN CHECKOUT SHOULD PRODUCE **THE SAME
VERIFICATION RESULT** WITHOUT RELYING ON **THE ORIGINAL WORKING TREE.**"****

**THE MEASUREMENT BEFORE: **THE MAIN TREE PASSED; **A FRESH WORKTREE **FAILED WITH
**28 CHECKS**.****

**THE DEFECT HAD **THREE** INSTANCES, **AND **THE REVIEWER'S REVIEW FOUND **THE
FIRST** WHILE **THE FIX FOUND **THE OTHER TWO**** — **ALL THREE BEING **THE SAME
ROOT CAUSE: **A RAW WORKING-TREE DIGEST USED AS THE AUTHORITY.**

| # | The instance | The fix |
|---|---|---|
| **1** | **THE 24 BOUND INPUTS** — **THE RAW WORKING-TREE BYTES WERE COMPARED AGAINST **THE RAW DIGEST OF **THE TREE THE MANIFEST WAS BUILT IN** (27 failures) | **THE AUTHORITY IS NOW **THE GIT BLOB**, **AND **THE COMPARISON IS **THE NORMALISED FORM** OF BOTH SIDES: **THE MATERIALISED FILE's NORMALISED DIGEST AGAINST **THE BLOB's NORMALISED DIGEST** AT THE INPUTS COMMIT.** **THE RAW FORM REMAINS THE AUTHORITY ONLY FOR **A BOUND INPUT WITH NO BLOB FORM** — **A FILE WITH NO COMMITTED IDENTITY** |
| **2** | **THE SUCCESSOR PACKAGE's 38 INTERNAL BINDINGS** — **THE SAME RAW COMPARISON (12 failures) | **THE CHECK ACCEPTS **THE FORMS THAT REPRESENT **THE SAME CONTENT**: **THE MATERIALISED BYTES, **THE BLOB's BYTES **OR** THE BLOB's CHECKOUT BYTES** — **EXACTLY AS **THE EXTERNAL REPOSITORIES' CHECK **ALREADY DID.** **A FILE WHOSE CONTENT **HAS** CHANGED STILL FAILS IN EVERY FORM** |
| **3** | **THE TRACKED HISTORICAL INVENTORY's DIGEST** — **THE INVENTORY IS **A TEXT FILE**, **SO **THE SAME DEFECT HIT IT** | **THE INVENTORY IS COMPARED **IN THE NORMALISED FORM**, **AND **THE MANIFEST RECORDS BOTH FORMS** |

**AND THE HISTORICAL SCOPE IS NOW **A TRACKED, DIGEST-BOUND INVENTORY**: **THE 240
SiR-ICE ARTEFACTS **CANNOT** BE TRACKED — **`.gitignore` EXCLUDES `results/*`** —
**SO `inventories/sir_ice_historical_inventory.json` RECORDS EACH ARTEFACT's
RELATIVE PATH, RAW-BYTE DIGEST, BYTE COUNT, CELL, ARM **AND** WHETHER IT CARRIES
A BACKEND EXECUTION IDENTITY, **PLUS ONE AGGREGATE DIGEST.** **THE VERIFIER CHECKS
**THE INVENTORY's OWN INTEGRITY, **ITS COUNT, **ITS RECOMPUTED AGGREGATE **AND**
ITS RETROFITMENT BOUNDARY, **AND **WHEN THE ARTEFACTS ARE PRESENT **IT CHECKS
**THEIR OWN DIGESTS AGAINST IT** — **SO **THE MAIN TREE STILL VERIFIES **THE
ARTEFACTS THEMSELVES **AND** A CLEAN CHECKOUT VERIFIES **THE INVENTORY.**

**THE RESULT, MEASURED:**

| | The main tree | **A FRESH WORKTREE OF THE SAME COMMIT** |
|---|---|---|
| **The historical artefacts on disk** | 240 | **0** |
| **The verification result** | **PASS (exit 0)** | **PASS (exit 0)** |
| **The protocol digest** | `e4d79d40…` | **`e4d79d40…`** |
| **The bound inputs / bound files** | 24 / 48 | **24 / 48** |

**THE FAILURE COUNT WENT FROM **28** TO **0** — **AND THE R3 PACKAGE's PROTOCOL
DOCUMENT **IS UNCHANGED**, **SO **THE PROTOCOL DIGEST UNDER REVIEW IS **STILL
`e4d79d40…`.**

---

## 3a. D3 and D5 — **IMPLEMENTED, WITH **THE INDEPENDENT CHECKERS **THE REVIEW
## REQUIRED**

**THE REVIEW's SEQUENCE PUT THIS FIRST, **AND **THIS IS **THE FIRST INCREMENT
OF IT.**

| The artefact | What it is |
|---|---|
| `prototypes/sir_next1_independence.py` | **THE GENERATOR: **THE D3 MAPPING (A DETERMINISTIC, SEEDED ROTATION OVER **THE IDENTITY SET WITHIN EACH CUE BLOCK**, **REGENERATED PER SEED **AND** HELD FIXED ACROSS MATCHED CONDITIONS FOR THAT SEED) **AND** **THE D5 DERIVATION (A CUE-SPECIFIC MAGNITUDE WHOSE PROVENANCE EXCLUDES **THE OUTCOME LABELS) |
| `prototypes/sir_next1_independence_checks.py` | **THE INDEPENDENT CHECKER — **AND **IT **MUST NOT** IMPORT **THE GENERATOR** |
| `tests/test_sir_next1_independence.py` | **24 TESTS, **ALL PASSING** |

### The independence is **structural**, not a convention

**THE REVIEWER: "**THE TEST MUST INDEPENDENTLY RECONSTRUCT THE CONTINGENCY TABLE
FROM **THE ACTUAL TRIAL LOG, WITHOUT CALLING THE MAPPING GENERATOR.**"****

**SO **THE SEPARATION IS **A TEST**: `test_the_checker_does_not_import_the_generator`
**READS **THE CHECKER's SOURCE**, **PARSES **THE IMPORT AST**, **AND ASSERTS
**THE GENERATOR IS **NOT** NAMED** — **AND **THAT **THE MODULE DOES NOT HOLD **A
REFERENCE TO IT.**** **A CALL COUNT **COULD NOT SEE **A CALL THAT **IS
REACHABLE BUT UNTAKEN**, **AND **THE FAILURE MODE BEING GUARDED AGAINST **IS
**EXACTLY **THE ONE WHERE **THE CHECKER **COULD** CALL IT.**

### The three D3 checks, and the eight edge cases, all fail closed

**THE REALISED INDEPENDENCE** (the table built from the raw record, the balanced
values derived from **the record's own margins**), **THE REALISED-FILE-WITH-
GENERATED-MAPPING** (the generated mapping is passed in **as data** — the
comparison is a comparison, **not** a regeneration), **AND **THE RECORDS'
COMPLETENESS** (so a dropped or duplicated trial cannot shrink the table into
compliance). **E1**–**E8** all fail closed, and **each is injected by a test** —
**a checker that passes everything proves nothing.**

### D5: the four checks, and the "change the world" test

**RECONSTRUCT THE DRIVE FROM ITS RECORDED INPUTS; VERIFY THE INPUT PROVENANCE
EXCLUDES OUTCOME-CONDITIONED VALUES; COMPARE THE REALISED DRIVES ACROSS OUTCOME
CLASSES; AND PREVENT DISPATCH ON FAILURE.** **AND **THE REVIEWER's "**CHANGE THE
WORLD**" TEST IS IMPLEMENTED: **THE DERIVATION IS CALLED UNDER **A PERMUTED
LABEL STREAM **AND **THE TWO RESULTS MUST BE **BIT-IDENTICAL** — **SO IF **THE
DERIVATION LOOKED AT **THE LABEL AT ALL, **EVEN TO COMPARE TWO VALUES, **THE
PERMUTATION WOULD CHANGE **THE RESULT.**"

**AND **THE FIRST VERSION OF **THAT TEST **WAS **DEFEATED BY **A PALINDROMIC
OUTCOME STREAM** (`["sugar","bitter","sugar"]` **IS ITS OWN REVERSE**) — **THE
MUTANT TEST CAUGHT IT, **AND **THE TEST NOW COMPARES **EVERY** ELEMENT **AND
**ROTATES **THE STREAM **RATHER **THAN REVERSING IT.**

### The identity-set size: **`k = 5` — THE REVIEWER's RULING, NOW BOUND

**THE REVIEWER (2026-12-12, R2): "**MY RULING IS `k = 5`** […] `k=2` […] **SHOULD
BE EXCLUDED**: **A DESIGN THAT PREDICTABLY MAKES 14 OF 24 SEEDS UNEXECUTABLE IS
NOT ACCEPTABLE WHEN FEASIBLE ALTERNATIVES EXIST.**"****

**SO **THE IDENTITY SET IS **NOW FIVE LABELS** — `I0, I1, I2, I3, I4` — **AND **THE
MAPPING TO **THE ALS's OWN CUE FEATURE COLUMNS** IS **DECLARED** (`I0→0 … I4→4`),
**SO **FIVE OF **THE ALS's EIGHT `cue_feature_dim` COLUMNS **CARRY **THE VISIBLE
IDENTITY **AND** **THE RESERVED COLUMNS (THE SUBSTRATE's CHANNEL) ARE **UNTOUCHED
— **THE CHANNEL's COLUMN PLACEMENT IS **THE SAME IN **EVERY CONDITION.****

**THE LABELS ARE **DELIBERATELY **NOT** "A" AND "B"** — **THE TRUE CUE's LABELS.**
**A DISSOCIATION OVER **THE TRUE CUE's OWN VOCABULARY** WOULD BE **A DIFFERENT
(AND WEAKER) MANIPULATION** THAN **A DISSOCIATION OVER **A DISJOINT
VOCABULARY**, **AND **THE VISIBLE IDENTITY **IS **THE ALS's OWN VIEW OF **THE
STIMULUS.**

### 🔴 THE EFFECT OF `k = 5` **ON ANYTHING **OTHER THAN **THE IDENTITY SET's SIZE
### — **DOCUMENTED, **AS THE REVIEWER REQUIRED**

| | the effect |
|---|---|
| **The identity set's size** | **2 → 5** |
| **The ALS's cue columns used** | **2 → 5** **OF ITS 8** — **AND **THE RESERVED (CHANNEL) COLUMNS ARE **UNCHANGED** |
| **The substrate's cue population** | **UNCHANGED** — **THE DISSOCIATION IS **AN ALS-VISIBLE **INTERVENTION**, **NOT **A SUBSTRATE ONE** |
| **The task stream, exposure, drives, endpoints, unit count, split** | **UNCHANGED** |
| **The zero-deviation criterion** | **ATTAINABLE FOR **EVERY **SEED** — **AND **THAT IS **THE POINT** |
| **The ALS's own feature occupancy** | **THE ALS's INPUT VECTOR CARRIES **A ONE-HOT IN **FIVE** OF **ITS EIGHT CUE COLUMNS **RATHER **THAN **TWO** — **THE ALS's INPUT DIMENSION IS **UNCHANGED**, **BUT **ITS INPUT's **OCCUPANCY **PATTERN **IS **DIFFERENT **FROM **THE INTACT CONDITION** |
| **The floor condition (C1)** | **THE **C1 **DISSOCIATION FLOOR **USES **THE **SAME `k = 5` **AND **THE **SAME **PER-SEED MAPPING**, **SO IT **IS **A **MATCHED **COMPARISON** |

**THE LAST TWO ROWS **ARE **THE **EFFECTS, **AND **THEY **ARE **INHERENT TO **THE
MANIPULATION** RATHER **THAN **ARTEFACTS OF **THE IMPLEMENTATION: **A
DISSOCIATION **CANNOT **LEAVE **THE ALS's INPUT PATTERN **UNCHANGED, **OR **IT
WOULD NOT **BE **A DISSOCIATION.****

---

## 3b. The three review requirements, **and **how each is met

### 1. Checker independence — **beyond the AST test**

**THE REVIEWER: "**THE AST TEST IS USEFUL, BUT ABSENCE OF **THE GENERATOR's NAME
IN IMPORTS IS NOT, BY ITSELF, PROOF THAT **THE CHECKER CANNOT REACH IT. **THE
CHECKER SHOULD BE TESTED AGAINST INDIRECT ACCESS PATHS AS WELL, INCLUDING DYNAMIC
IMPORTS AND ALIASES.**"****

**SO **THE INDEPENDENCE IS NOW **PROVEN **AT RUNTIME, **BY **THE **DECISIVE
TEST: `test_the_checker_cannot_reach_the_generator_by_any_indirect_path` **RUNS
**THE CHECKER **IN **A SUBPROCESS **WHERE **THE GENERATOR MODULE IS
**UNIMPORTABLE** — **A META-PATH FINDER **RAISES `ImportError` **ON **IT** — **AND
**THE CHECKER **MUST **STILL **PASS.** **IF **IT **REACHED **THE GENERATOR **BY
**ANY **PATH, **THE SUBPROCESS **WOULD **FAIL.****

**AND **THE AST TEST **NOW **DISTINGUISHES **CODE **FROM **PROSE** — **AND **THE
DISTINCTION **WAS **FOUGHT **THE **HARD **WAY: **THE FIRST **TWO **VERSIONS
**FAILED **ON **THE CHECKER's OWN DOCSTRING, **WHICH **NAMES **THE GENERATOR **IN
ENGLISH **TO **STATE **THE RULE.**** **A **PROSE MENTION IS NOT **A CALL, **AND
**THE TEST **NOW **EXCLUDES **DOCSTRINGS **VIA **THE AST ITSELF **— **NOT **VIA
**A LINE FILTER** (WHICH **CANNOT **TELL **A DOCSTRING **FROM **CODE) **AND NOT
**VIA `ast.dump`** (WHICH **INCLUDES **DOCSTRINGS **AS **CONSTANTS**).****

**AND **THE **STRING CONSTANTS **ARE **CHECKED **TOO** — **BECAUSE **A STRING
NAMING **THE GENERATOR **IS **AN **EXECUTABLE **DYNAMIC IMPORT **WAITING **TO
**HAPPEN.**

### 2. The realised-table reconstruction is **self-contained**

**THE REVIEWER: "**MORE IMPORTANTLY, ITS REALISED-TABLE RECONSTRUCTION MUST REMAIN
SELF-CONTAINED AND OPERATE ONLY ON RAW TRIAL RECORDS AND DECLARED INPUTS.**"****

**SO `test_the_realised_table_reconstruction_is_self_contained` **BUILDS **A
RECORD **CARRYING **ONLY **THE RAW FIELDS** — **NO SCHEMA, **NO GENERATOR OUTPUT,
**NO PRE-SEEDED TABLE — **AND **THE RECONSTRUCTION **MUST **PRODUCE **THE TABLE
**FROM **THEM **ALONE.****

### 3. Mutant coverage — **each defect caught by **THE CHECKER ITSELF

**THE REVIEWER: "**E1–E8 AND **THE D5 MUTANTS SHOULD EACH DEMONSTRATE THAT **THE
RELEVANT DEFECT IS DETECTED **BY **THE CHECKER ITSELF. **A TEST THAT ONLY DETECTS
A DEFECT IN **THE GENERATOR IS NOT EVIDENCE THAT **THE INDEPENDENT CHECKER WOULD
REJECT **A BAD REALISED RECORD.**"****

**SO **EVERY MUTANT **IS **NOW **A **WRONG **REALISED RECORD**, **AND **THE
GENERATOR IS **NOT **INVOLVED **IN **ANY **OF **THEM** — **E1** (an indivisible
block, found **from **the record), **E2** (an identity that never appears), **E3**
(an identity in one cue only), **E4** (`k = 1`), **E5** (no recorded identity),
**E6** (an identity outside the set), **E7** (a trial-count mismatch), **E8** (the
realised mapping differing from the generated one), **AND **SIX **D5 MUTANTS.

**AND **THE D5 MUTANTS **EXPOSED **A REAL GAP, **WHICH **IS **NOW **CLOSED:**
**THE PROVENANCE CHECK **ORIGINALLY **REJECTED **ONLY **A **BLACKLIST **OF
OUTCOME-CONDITIONED KEY NAMES — **SO **A SOURCE **UNDER **AN **UNEXPECTED **NAME
(`the_sugar_specific_gain`) **SLIPPED **THROUGH.** **THE CHECK IS **NOW **A
**POSITIVE LIST**: **ONLY **THE DECLARED, OUTCOME-FREE SOURCE NAMES **MAY
**APPEAR, **AND **ANY **OTHER **NAME **IS **A VIOLATION.**** **THAT IS **THE
DIFFERENCE **BETWEEN **A BLACKLIST **AND **A VERIFIED PROVENANCE.**

### 4. D5 — the two findings, **CORRECTED

**THE REVIEWER (2026-12-12, R2): "**D5 — RETURN FOR REVISION.**"**

#### D5-1 — the generator manufactured its own provenance — **CORRECTED**

> "When `the_source_values` is omitted, the generator […] records the derived
> magnitude as the cue population amplitude […] and records that same magnitude
> as the outcome population amplitude. That creates a plausible-looking
> provenance record without requiring either value to have been captured from
> the harness's actual applied amplitudes. **That is not the provenance
> assurance I requested.**"

**THE FIX: **THE APPLIED AMPLITUDES **ARE **NOW **A **REQUIRED **KEYWORD-ONLY
ARGUMENT**, **AND **THE GENERATOR **RAISES **IF **THEY **ARE **NOT **SUPPLIED **OR
ARE **INCOMPLETE** — **AND **IT **NEVER **SUPPLIES **THEM **ITSELF.**** **THE
`setdefault` CALLS **THAT **WROTE **THE DERIVED MAGNITUDE **INTO **BOTH **SOURCE
FIELDS **ARE **GONE.**** **AND **THE GENERATOR **ALSO **REFUSES **A SOURCE **THAT
**CONTRADICTS **THE DRIVE**, **SO **A RECORD **CANNOT **CLAIM **A SOURCE **THAT
**DISAGREES **WITH **WHAT **IT **CLAIMS **TO **HAVE **APPLIED.**

**THE CONSEQUENCE **IS **THE POINT: **THE GENERATOR **CAN NO **LONGER **PRODUCE
**A **SELF-CONSISTENT **RECORD **WITHOUT **AN **OBSERVATION.** **AND **THE
MUTANTS **THAT **PROVE **IT **MUST **THEREFORE **BE **HAND-BUILT **RECORDS** —
**BECAUSE **A **FORGERY **THE **GENERATOR **REFUSES **TO **MAKE **IS **EXACTLY
**THE **FORGERY **THE **CHECKER **MUST **REJECT.**

#### D5-2 — the outcome amplitude was not mandatory — **CORRECTED**

> "The checker rejects a mismatching outcome amplitude when one is present. But
> it does not require that value to be present. Since the actual
> outcome-population amplitude is central to detecting the old proxy, **its
> absence must fail closed.**"

**THE FIX: **THE CHECKER **NOW **REQUIRES **BOTH **RAW APPLIED AMPLITUDES** — **AND
**ITS **ABSENCE **FAILS **CLOSED **WITH **A **MESSAGE **THAT **SAYS **WHY** —
**BECAUSE **THAT AMPLITUDE **IS **THE QUANTITY **WHICH **DETECTS **THE OLD
PROXY, **AND **AN **ABSENT **ONE **CANNOT **BE **TREATED **AS **ABSENT **RATHER
**THAN **AS **MISSING.**

#### The callable contract, and **one design consequence

**THE PERMUTATION TEST **CALLS **THE DERIVATION, **AND **THE DERIVATION **NOW
**REQUIRES **THE OBSERVED AMPLITUDES** — **SO **THE **CALLABLE **CONTRACT **CARRIES
**THEM: `(cue, magnitudes, outcome, source_values)`.**** **AND **THE **SAME
OBSERVATIONS **ARE **USED **FOR **BOTH **CALLS** — **BECAUSE **THE **PERMUTATION
**CHANGES **THE **LABEL **STREAM, **NOT **THE **PHYSICS **OF **THE **DRIVE.****
**WHEN **THE **CALLER **DOES **NOT **SUPPLY **THEM, **THEY **ARE **TAKEN **FROM
**THE **RECORDED **TRIALS** — **SO **THE **TEST **RUNS **ON **THE **ACTUAL
**EVIDENCE**, **NOT **ON **A **STUB.**

**AND **THE **MUTANT's **STUB **DERIVATION **HANDLES **THE **OBSERVED AMPLITUDES
**CORRECTLY**, **SO **THE **CHECK **CATCHES **EXACTLY **THE **LABEL **READING
**AND **NOT **AN **ARTEFACT **OF **THE **CALL **CONTRACT.**

### 5. The single pre-dispatch gate — **BUILT**

**THE REVIEWER: "**THE HARNESS MUST INVOKE ALL THREE CHECKS AS A SINGLE
PRE-DISPATCH GATE: 1. REALISED CONTINGENCY-TABLE BALANCE. 2. REALISED MAPPING
VERSUS GENERATED MAPPING. 3. ACQUISITION COMPLETENESS.**"****

**SO `prototypes/sir_next1_independence_gate.py` **IS **THAT GATE.**** **IT RUNS
**THE **THREE **D3 **CHECKS **AND **THE **D5 **CHECKS, **AND **IT **FAILS
**CLOSED: **IF **ANY **OF **THEM **FAILS, **THE GATE **RAISES **AND **THE UNIT **IS
**NOT **DISPATCHED.****

**AND **A GATE **THAT **CAN **BE **ENTERED **PART-WAY **IS **A GATE **THAT **CAN
**BE **FORGOTTEN **HALF-WAY** — **WHICH **IS **EXACTLY **THE **DEFECT **THE
**HISTORICAL **FAILURES **HAD** — **SO **THE GATE'S **REPORT **NAMES **WHICH
**GATES **RAN**, **AND **A GATE **INVOKED **WITH **NOTHING **TO **VERIFY **REFUSES
**THE **UNIT** RATHER **THAN **PASSING **Vacuously.**

### 6. D3's exact coverage — **CORRECTED **IN **THE **CHECK **AND **AT **THE
### ORCHESTRATION BOUNDARY

**THE REVIEWER: "**IT ITERATES OVER GENERATED MAPPING ENTRIES, BUT DOES NOT
INDEPENDENTLY REJECT EXTRA REALISED RECORDS OR AN INCOMPLETE GENERATED MAPPING.
[…] **THE INTEGRATION MUST ALSO ESTABLISH THAT **THE GENERATED MAPPING COVERS
EXACTLY **THE COMPLETE SET OF TRIAL INDICES.**"****

**THE FIX: **THE GENERATED MAPPING's KEY SET **MUST BE **THE REALISED RECORD's
**CONTIGUOUS **INDEX SET** — **NO **MISSING **TRIAL, **NO **EXTRA **TRIAL, **AND
**NO **GAP — **AND **THE **GATE **INHERITS **THE **ACQUISITION **COUNT **CHECK.**
**THE REVIEWER's ALTERNATIVE WAS "**CORRECTED **OR **ENFORCED **AT **THE
ORCHESTRATION BOUNDARY**" — **BOTH **HOLD.**

---

## 3d. 🔴 D5 — the outcome-magnitude proxy, **AND **WHAT THE PROTOTYPE **CANNOT
### ESTABLISH

**THE REVIEWER: "**THE IMPLEMENTATION MUST NOT TURN THAT DISCLOSURE INTO AN
ACCEPTED PROPERTY. **THE HARNESS CHANGE NEEDS TO REMOVE THE PROXY AND ESTABLISH
MAGNITUDE FROM OUTCOME-INDEPENDENT INPUTS. **THE INDEPENDENT CHECKER SHOULD THEN
VERIFY THE PROVENANCE FROM **THE ACTUAL RECORDED INPUTS — **NOT MERELY CONFIRM
THAT **THE DERIVATION FUNCTION BEHAVES AS SPECIFIED.**"****

**THE PROTOTYPE **NOW **RECORDS **THE HARNESS's **OWN RAW AMPLITUDES** — **THE
AMPLITUDE **IT **APPLIED TO **THE CUE POPULATION **AND** **THE AMPLITUDE **IT
APPLIED TO **THE OUTCOME POPULATION** — **AND **THE CHECKER **RE-DERIVES **THE
MAGNITUDE FROM **THEM** UNDER **A RULE **THE CHECKER **DECLARES **ITSELF.**** **SO
**A FUNCTION **THAT **BEHAVED **CORRECTLY **WHILE **RECORDING **A **FALSE
PROVENANCE **WOULD **BE **CAUGHT.**

**BUT — **AND **THIS **IS **THE HONEST STATEMENT** — **THE PROTOTYPE **CANNOT
**REMOVE **THE PROXY, **BECAUSE **THE PROXY **IS **IN **THE HARNESS's `_drive()`,
WHICH **SETS `1.0` FOR SUGAR **AND** `0.5` FOR BITTER.**** **AND **THE HARNESS IS
**A BOUND FILE **IN **THE SUCCESSOR PACKAGE, **SO **CHANGING **IT **IS **AN
IDENTITY CHANGE.**** **THE REVIEWER's INSTRUCTION IS EXACTLY RIGHT AND **IT **IS
FOLLOWED: **THE HARNESS STAYS UNWIRED **UNTIL **THE D5 MAGNITUDE SOURCE **IS
CORRECTED.** **D5 IS IMPLEMENTED AT PROTOTYPE LEVEL, NOT SATISFIED AT EXPERIMENT
LEVEL, **AND **THIS DOCUMENT **SAYS **SO.**

---

## 3c. 🔴 A MEASURED FINDING THAT **THE IDENTITY SET's SIZE (`k`) MUST BE SET BY
### THE OWNER AND THE REVIEWER — **AND IT **IS NOT **A DETAIL

**THE PROTOCOL's F5 CRITERION **CANNOT** BE SATISFIED FOR **A CUE BLOCK WHOSE
TRIAL COUNT IS NOT DIVISIBLE BY `k`.**** **AND **THE MEASUREMENT, ON **THE REAL
TASK STREAM** (`build_task`, 60 SEQUENCES × 15 EPISODES PER SEED, **THE STREAM
THE EXPERIMENT ACTUALLY USES**):

| `k` | the divisibility | the seeds that cannot satisfy the criterion |
|---|---|---|
| **2** | **EVERY CUE BLOCK's TRIAL COUNT MUST BE EVEN — **AND **A BLOCK IS `15 × n_SEQUENCES`, **SO `n_SEQUENCES` MUST BE EVEN** | **14 OF 24 SEEDS** (2, 4, 6, 7, 8, 9, 12, 15, 17, 18, 19, 21, 22, 23) |
| **3** | **EVERY CUE BLOCK's TRIAL COUNT IS `15 × n`, **AND **3 DIVIDES 15** | **NONE** |
| **5** | **EVERY CUE BLOCK's TRIAL COUNT IS `15 × n`, **AND **5 DIVIDES 15** | **NONE** |

**SO AT `k = 2` — **THE OBVIOUS CHOICE — **THE PREREGISTERED `identity_dissociation`
CONDITION **CANNOT RUN AT ALL** FOR **14 OF **THE 24 SEEDS**, **AND **THE 14
WOULD FAIL CLOSED AND BE QUARANTINED**, **WHICH WOULD GUT **THE CONDITION.**
**AT `k = 3` **OR** `k = 5` **THE CRITERION IS SATISFIED FOR **EVERY SEED** —
**AND **THE ALS's OWN `cue_feature_dim` IS **8**, **SO **BOTH FIT INSIDE **THE
ALS's OWN FEATURE SPACE.****

**THIS IS **A REPORTED MEASUREMENT, **NOT **AN ARGUMENT — **AND `k` IS **A
PARAMETER** OF **THE IMPLEMENTATION**, **NOT **A CONSTANT, **BECAUSE **THE
REVIEWER's D3 RULING SETTLED **HOW **THE MAPPING IS GENERATED AND HOW IT IS
CHECKED** — **IT DID NOT SETTLE **THE IDENTITY SET's SIZE, **AND **THE SIZE
DECIDES WHETHER **THE PREREGISTERED CONDITION CAN RUN AT ALL FOR MOST SEEDS.**
**IT IS **THE OWNER's AND **THE REVIEWER's DECISION, **AND **THE IMPLEMENTATION
REQUIRES NEITHER **OF **THEM TO BE GUESSED.**

### 7. The optional-gate bypass — **CORRECTED**

**THE REVIEWER (2026-12-13, R3): "**THE COMBINED GATE CAN OMIT REQUIRED CHECKS.**
**A CALLER CAN SUPPLY ONLY THE D3 INPUTS AND RECEIVE AN OVERALL PASS WITHOUT D5
RUNNING […] OR ONLY THE D5 INPUTS AND RECEIVE AN OVERALL PASS WITHOUT D3
RUNNING. […] THE D5 GATE RUNS THE PERMUTATION TEST ONLY IF THE DERIVATION
CALLABLE IS SUPPLIED.**"**

**THE GATE NOW ACCEPTS EXACTLY ONE MANDATORY EVIDENCE OBJECT** containing the D3
mapping, the D5 cue magnitudes, the derivation callable and the realised trial
records, together with the identity set and expected acquisition trial count.
**THE COMPLETE OBJECT IS VALIDATED BEFORE ANY CHECK RUNS.** Missing or null
required fields raise `PreDispatchGateError`; the combined gate then runs D3 and
D5 unconditionally, and the D5 permutation test always runs.

**MUTANTS OMIT EACH REQUIRED FIELD INDEPENDENTLY**, including the derivation
callable, and prove refusal. A non-callable derivation is also refused. The
retrieval helper now lists the gate module and describes the mandatory evidence
contract.

**FIFTY-THREE TESTS PASS.** The harness remains unwired and no unit is authorised.

### 8. The D5 permutation test's evidence binding — **CORRECTED**

**THE REVIEWER (2026-12-13, R3): "**THE D5 PERMUTATION TEST IS NOT BOUND TO THE
REALISED OUTCOME STREAM […] THE TEST CAN PASS BY TESTING THE DERIVATION AGAINST
THE SYNTHETIC TWO-LABEL SEQUENCE `["sugar", "bitter"]`, RATHER THAN THE ACTUAL
OUTCOME SEQUENCE USED BY THE ACQUISITION. […] IT COMPARES STREAMS USING `zip()`
AND DOES NOT INDEPENDENTLY REJECT UNEQUAL STREAM LENGTHS.**"**

**THE GATE NOW EXTRACTS THE ORDERED OUTCOME STREAM FROM THE REALISED TRIAL
RECORDS AT ITS BOUNDARY**, before any D5 check runs. Missing or blank outcomes
raise `PreDispatchGateError`. The checker independently re-extracts the same
stream and, if an explicit stream is supplied, requires it to match the realised
records exactly.

**THE PERMUTED STREAM MUST HAVE THE SAME LENGTH AND ELEMENTS AND MUST ACTUALLY
CHANGE THE ORDER.** Truncated permutations, changed elements and unchanged
permutations all raise `IndependenceCheckError`. The comparison is now
**index-based over the full validated length**, not `zip()`, so no position can
be silently skipped.

**NEW MUTANTS COVER:** missing outcomes, truncated permutations, unchanged
permutations, changed elements, synthetic explicit streams and gate-boundary
missing outcomes. A gate test also asserts that the permutation report's true
and permuted stream lengths are **60**, not the synthetic two.

**SIXTY TESTS PASS.** The harness remains unwired and no unit is authorised.

---

### 9. The D3/D5 harness integration — **WIRED (new review target)**

**THE REVIEWER (2026-12-13, R3 stream review): "You can now proceed to the
planned harness-integration work: replace the outcome-conditioned magnitude
proxy with the actual cue-specific applied amplitude, capture both applied
population amplitudes in the realised records, and wire the accepted D3/D5 gate
into the pre-dispatch path."**

**THE MAGNITUDE PROXY IS REMOVED FROM BOTH DRIVERS.** The outcome population
receives the CURRENT CUE's amplitude, never a sugar/bitter constant. The outcome
still selects the anatomical population; it no longer selects the magnitude.
Cue-specific amplitudes may be bound explicitly for a NEXT-1 unit.

**BOTH AMPLITUDES ARE READ BACK FROM THE EXACT DRIVE TENSOR** at the application
point, after every drive-policy branch, on the real and double paths. Each
realised acquisition trial records those readback values. The record builder
does not default or infer a missing amplitude: it fails.

**D3 WRITES ONLY THE ALS-VISIBLE IDENTITY.** The generated identity occupies the
ALS's own cue-feature column; the substrate's reserved channel column is
untouched, and the true substrate cue remains the task's cue.

**THE ACCEPTED COMBINED GATE IS IN THE PRE-DISPATCH PATH TWICE.** In the harness,
D3 is generated before the first acquisition dispatch and the gate runs after
realised P1 capture, before validation selection, the retention gap, cue-only
probes, interruption, P4 or any endpoint. In the runner, the gate runs after pin
verification and immediately before the dispatch callable; a missing evidence
object is a call error, an invalid one becomes `Next1RunnerError`, and neither
reaches dispatch. The frozen P1 stream cannot be extended by P4: evidence capture
ends when the evidence object is produced.

**THE ARTEFACT CARRIES THE GATE REPORT AND THE REALISED EVIDENCE**, with the
derivation callable replaced by its module path so the artefact stays serialisable.

**The new tests cover both drivers' amplitude readback, D3 feature placement,
realised-record provenance, a short realised record's refusal, and a full tiny
double-driver cell run whose gate passes before P2/P3/P4.** The runner tests
prove that dispatch cannot run without evidence and cannot run against a gate
refusal.

**No NEXT-1 unit is authorised and none has run. The successor package's
identity is not established and no grant exists.**

**THE PACKAGE BOUNDARY IS HANDLED EXPLICITLY.** The runner and its tests are
package-bound inputs. Moving them is the integration's intended boundary move,
so the old R2 scope check now fails **by design**; it has not been weakened.
`infrastructure/check_next1_harness_integration_state.py` proves instead that
the R2 tag and review branch are unchanged, the protocol digest is unchanged,
the package-bound movement is confined to the declared runner and runner-test
files plus the already-declared R3 verifier/builder changes, and no unit or
grant exists. The successor package must be rebuilt and independently reviewed
before execution.

---

### 10. The misaligned control and evidence binding — **CORRECTED**

**THE REVIEWER (2026-12-13, harness-integration review): "The misaligned-drive
control cannot pass the D5 gate […] Define how D5 evidence is represented for
the deliberately misaligned control […] The runner interface does not itself
establish that the evidence passed to the runner is the exact evidence produced
by the harness."**

**THE MISALIGNED CONTROL NOW HAS ITS OWN EVIDENCE SCHEMA, DERIVATION, CHECKER
AND GATE.** The real driver records all three actual amplitudes: the true cue
population at zero, the true outcome population at zero, and the misrouted
population at the cue's amplitude. `derive_misaligned_drive` refuses a record
that is missing any actual amplitude, that drives either true population away
from zero, that routes to the true outcome population, or whose misrouted
amplitude is not the declared cue magnitude.

**THE ORDINARY D5 ACCEPTANCE SET IS UNCHANGED.** The ordinary checker still
rejects the control record. The misaligned gate requires that refusal before it
runs the control's own provenance check and the full permutation test with the
control derivation. Removing the control marker returns the evidence to the
ordinary path, where it is refused. The correction also fixed a real defect the
new test exposed: the misaligned branch had left the true outcome population
driven; it is now explicitly zeroed.

**RUNNER EVIDENCE IS BOUND TO THE UNIT AND CAPTURE.** The harness binds each
evidence object to the canonical unit id, cell/seed/restart, configuration
digest, and a content digest over the realised records, mapping, identity set,
expected count, cue magnitudes, control arm and derivation rule. The runner
requires the binding, the matching unit id, the matching configuration digest,
and a recomputed content digest before it runs the gate. A missing binding,
another unit, another configuration, or post-capture tampering is refused before
dispatch.

**New tests cover the real-driver misaligned tensor and routing readback, the
ordinary checker's refusal, the explicit control gate, routing to the true
outcome population, and the runner's four binding refusals.** No unit is
authorised and none has run.

---

### 11. The acquisition-to-runner provenance handoff — **CORRECTED**

**THE REVIEWER (2026-12-13): "A digest is not an attestation of origin. It
detects subsequent modification only when the original digest is trusted […] An
independently constructed object can contain the same fields and valid-looking
records […] Its creator can calculate the same content digest."**

**THE RUNNER NO LONGER ACCEPTS A CALLER-SUPPLIED EVIDENCE MAPPING OR PATH.**
Before the gate, it creates a `Next1CaptureGateway` for the exact unit id and
configuration digest and binds exactly one `Next1TrustedAcquisitionSource` to
it. That source must be issued by the harness's **actual**
`Harness.next1_trusted_capture` code object, and the source must be an **exact**
`Harness` instance whose acquisition methods are the class implementation. A
subclass that overrides the acquisition path, an unrelated class that copies the
method's name, and an instance-level shadowing of the acquisition path are all
refused. The trusted completion path invokes the class implementation directly. A directly constructed source is refused
before the gateway is built. The `the_independence_evidence` argument must be a
capture-provider callable. The runner calls that callable with a
`Next1CaptureContext` that can request a capture but cannot attest arbitrary
content; the gateway attests only the value returned by the bound trusted
source.

**THE GATEWAY SIGNS AN ORIGIN HMAC** over the origin schema, unit id,
configuration digest, capture id and content digest. The secret is generated by
the runner, is never written into the evidence or artefact, and is never exposed
through the provider context. The runner verifies the origin HMAC, the unit id,
the configuration digest and the content digest before it runs the D3/D5 gate.

**A FORGED MAPPING WITH A VALID RECOMPUTED CONTENT DIGEST IS REFUSED at the
origin boundary. So is a provider result with the origin removed, post-capture
tampering, another unit, or another configuration.**

**THE HARNESS NOW SPLITS **THE CAPABILITY EXPLICITLY.**
`Harness.next1_independence_capture_spec(...)` returns the capture spec.
`Harness.next1_trusted_capture(...)` issues a `Next1TrustedAcquisitionSource`
through the harness's own trusted acquisition path; it is not a bare callable
and cannot be constructed directly into a trusted object.
`Harness.next1_independence_evidence_provider(...)` returns a provider that can
only request that exact spec and return the gateway's attested result. The
runner tests prove that a forged callable and a directly constructed forged
source are both refused, and that a provider which constructs valid-looking
evidence and explicitly asks the context to attest it is refused. The genuine
double-driver rehearsal passes end to end. That is not an executed NEXT-1 unit.

**No unit is authorised and none has run.**

---

## 4. The requirements, and what each needs next

| The requirement | The state | What it needs |
|---|---|---|
| **I1 — EXECUTION-PATH PIN WIRING** | **SUBSTANTIALLY IMPLEMENTED** | **INDEPENDENT EXECUTION VERIFICATION** |
| **I2 — LEDGER ANCHOR AT CREATION** | **IMPLEMENTED AT SOURCE LEVEL** | **THE EXTERNAL RFC 3161 ANCHOR** |
| **I3 — REMOVE HARD-CODED LIVE-PATH INJECTION** | **OUTSTANDING** | **THE IMPLEMENTATION** |
| **I4 — PROVE F1–F7 ON DOUBLES** | **OUTSTANDING** | **THE IMPLEMENTATION — **AND **THE REVIEWER'S "**NO REAL UNIT SHOULD BE USED TO ESTABLISH THESE PROOFS**" IS ACCEPTED** |
| **I5 — FIXED AUDIT ALLOCATION** | **SATISFIED** | **PRESERVE **THE 24-UNIT ALLOCATION**** |
| **I6 — PUBLISH THE PERMUTATION SEED** | **OUTSTANDING** | **⚠️ **THE OWNER (D4)**** |
| **I7 — FULL-LENGTH COMBINED-TREE E1 EQUIVALENCE** | **OUTSTANDING** | **THE IMPLEMENTATION AND **THE E1 PROOF** |
| **I8 — APPLY THE REGISTER ENTRY** | **OUTSTANDING** | **⚠️ **THE OWNER (D7)**** |
| **I9 — CHECKOUT-INDEPENDENT VERIFICATION** | **✅ **IMPLEMENTED AND VERIFIED** — **SEE §3** | **THE NEXT PACKAGE's REVIEW** |
| **DATA IDENTITY BINDING** | **THE MECHANISM EXISTS; **THE BINDING IS OUTSTANDING** | **THE TAG, **THE COMMIT, **THE PIN RECORD's DIGEST **AND** THE THREE-FILE AGGREGATE **INTO **THE EXECUTION IDENTITY** |
| **EXTERNAL LEDGER TRUST ANCHOR** | **OUTSTANDING** | **THE RFC 3161 MECHANISM — **AND **THE PROVISIONING OF **AN AUTHORITY IS **A DECISION THE OWNER MUST MAKE** |

---

## 5. What requires the owner, and what is blocked on it

| # | The item | Why it is the owner's |
|---|---|---|
| **O1** | **PUBLISH THE PERMUTATION SEED (D4)** | **THE SEED **MUST BE FIXED AND BOUND INTO **THE FINAL MANIFEST BEFORE EXECUTION**, **AND **A SEED PUBLISHED BY THE BUILDER **IS NOT **AN INDEPENDENT ONE** |
| **O2** | **APPLY THE PROGRAMME REGISTER ENTRY (D7)** | **IT IS **THE OWNER's REGISTER** |
| **O3** | **SELECT AND PROVISION **AN RFC 3161 TIMESTAMP AUTHORITY** | **IT IS **AN EXTERNAL SERVICE, **A COST, **AND **A TRUST DEPENDENCY** — **THE REVIEW'S Q-TS DECISION NAMES **THE MECHANISM, **AND **PROVISIONING IT IS NOT **THE BUILDER's CALL** |
| **O4** | **SELECT THE EXECUTION HOST AND STORAGE BOUNDARY** | **THE STORE IS **PREPARED **AT **A LOCAL PATH**, **AND **THE REVIEW CORRECTLY NOTES THAT **THE COLD-CHECKOUT EVIDENCE IS **MACHINE-LOCAL** UNTIL A HOST IS CHOSEN** |

---

## 6. What this response does **not** do

- **IT DOES **NOT** AMEND **THE R2 REVIEW TARGET**, **WHICH IS PRESERVED EXACTLY AS
  SUBMITTED** — **THE TAG `next1-prereg-submitted-r2` AND **THE BRANCH
  `review/next1-technical-review-r2` **ARE UNMOVED.**
- **IT DOES **NOT** CLAIM **THAT THE R3 PACKAGE IS READY FOR REVIEW** — **IT IS
  **AN INCREMENT, **AND **THE PROTOCOL, **THE IDENTITY, **THE LEDGER **AND** THE
  EXECUTION PATH **STILL CARRY **THE REVIEW's OUTSTANDING REQUIREMENTS.**
- **IT AUTHORIZES NOTHING. **ZERO UNITS HAVE BEEN RUN. **NO GRANT EXISTS.**
- **IT DOES **NOT** REOPEN **THE SiR-ICE EVIDENCE **OR **THE 336-UNIT DESIGN.**
