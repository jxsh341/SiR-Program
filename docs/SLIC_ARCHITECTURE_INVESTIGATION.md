# SiR Logical Inference Capability (SLIC) — architectural investigation

Status: **investigation complete; recommendation only. No SLIC implementation, architecture
change, training run or benchmark rerun has been authorized or performed.** Written
2026-11-24 in response to R2 and the owner's direction to investigate before committing to
an implementation.

Evidence basis: R2's frozen result, R1's representation, the current M1 coordinator and
ports, V6's bounded read-back result, and a read-only construct inventory of the encoded
corpora. R2's negative result is preserved in `docs/R2_SCIENTIFIC_INTERPRETATION.md`.

## 1. The architectural question

SLIC must give SiR a native way to represent facts and relationships, maintain variables
and bindings, combine premises over multiple steps, return True / False / Uncertain, and
expose the evidence and intermediate states behind each judgment.

The fork is not "symbolic versus neural" as an ideology. It is an attribution question:

- Should logical inference be expected to **emerge from the existing ALS/Icarus substrate**?
- Should SiR gain a **new native reasoning mechanism**, participating in the same cognitive
  loop, with substrate involvement measured separately?

A mechanism is "native" when it is owned, versioned and invoked inside SiR's architecture,
with its state and contribution visible to the coordinator. Native does not mean neural. A
coordinator-owned symbolic proof kernel can be native; a wrapper that forwards the problem
to Prover9 or an LLM and returns its answer cannot be credited as SiR-only inference.

## 2. Measured problem scope — do not design for an undefined "full FOL" target

Read-only inventories are preserved at:

- `C:/Users/user/recon/slic_architecture/logical_fragment_inventory.json`, sha256
  `0f91bd65988490e574e7e2f9658279d38e798b6db24ba798922f7121183ce731`;
- `C:/Users/user/recon/slic_architecture/rule_safety_inventory.json`, sha256
  `bfb3b372046be4ece44f012e918e9bc18c689105aad3ce02852cf145ade12de4`.

### ProofWriter

Across all 360 encoded ProofWriter samples there are 2,062 universally quantified rules.
Their antecedents contain one atom in 1,169 rules and two atoms in 893. All 2,062 are safe
for finite grounding: every head variable also occurs in the body. There are 407 additional
ground implications, 130 universal rules with a negative head, and 91 rules with negation
in the body. Directly recursive rules occur 205 times, so a naive recursive evaluator could
loop; cycle-safe fixed-point computation is a requirement, not an optimisation.

The corpus uses unary and binary predicates, constants and one source variable name. It has
no existential, disjunction, biconditional or XOR samples. That is a corpus measurement, not
a licence for SLIC to hard-code one variable or one- and two-argument predicates forever.
Those limits must be explicit input-contract checks, with unsupported forms rejected rather
than dropped.

All 120 R2 samples are OWA families (`RelNoneg-OWA`, `RelNeg-OWA`, `AttNoneg-OWA`,
`AttNeg-OWA`). Negation-as-failure is therefore not a valid route to False or Uncertain.

### FOLIO

The 182-sample FOLIO set is materially broader: 74 samples contain existential quantifiers,
90 contain disjunction, biconditional or XOR, 338 distinct predicate symbols occur, and
queries include compound and quantified formulas as well as atoms. FOLIO must not be used as
a silent extension of a ProofWriter-oriented kernel. It needs a separately specified
semantics and coverage gate after the initial mechanism is sound on the smaller fragment.

## 3. Semantic contract proposed for the first SLIC fragment

The first fragment should be **function-free, finite-domain, open-world, explicit-negation
reasoning** over R1 formulas:

- ground positive and negative facts;
- unary and binary atoms over constants and variables;
- conjunction and implication;
- universally quantified safe rules, including positive or negative body literals and heads;
- ground implications;
- recursive rule sets evaluated to a finite fixed point;
- atomic or explicitly negated atomic queries.

For a query `q`, with `¬q` denoting its explicit complement:

| derivation state | required judgment |
|---|---|
| `q` derivable, `¬q` not derivable | **True** |
| `¬q` derivable, `q` not derivable | **False** |
| neither derivable after the declared fixed point / search bound | **Uncertain** |
| both derivable | **Conflict**, recorded explicitly and never collapsed into Uncertain |

False means derivation of the complement, not absence of a proof. Uncertain means neither
the query nor its complement is established under the open-world semantics. A resource-limit
stop is **execution-incomplete**, not Uncertain; conflating those would manufacture an
answer from an unfinished computation.

Every judgment needs a certificate. True and False carry a proof or refutation certificate:
ordered rule instances, substitutions, input-premise identities and dependency links.
Uncertain carries an exhaustion certificate: the canonical input and closure/search-state
hashes, the termination argument and both absent query forms. Conflict carries both
certificates and enters `CognitiveState.conflicts`, consistent with the existing no
last-writer-wins rule.

## 4. Options considered

| option | what it would establish | principal risk | assessment |
|---|---|---|---|
| **A. Existing-substrate emergence only** | Whether ALS/Icarus can acquire inference without a new symbolic mechanism | No demonstrated variable binding, rule application or multi-step deduction; V6 covers bounded read-back only. Training would require a new representation and curriculum, so this is not a capability the current architecture already has | **Not recommended as the first route. Retain as a later research hypothesis** |
| **B. New native symbolic proof kernel** | Sound, inspectable logical inference inside SiR with exact judgments and certificates | Could become benchmark instrumentation or an external prover wrapper; success would not show neural reasoning | **Recommended baseline** |
| **C. Hybrid native kernel + substrate participation** | Whether substrate state or proposals contribute to inference over a trustworthy logical base | The kernel may do all the work, making "hybrid reasoning" a relabelling; storage is not inference | **Recommended only after B, with causal ablations** |
| **D. External prover behind the adapter** | Benchmark answers supplied by an external reasoning engine | Destroys SiR-only attribution and repeats the exact boundary R2 was designed to protect | **Rejected for SiR inference. External baseline/oracle only** |

Option A cannot be ruled out by R2: R2 tested the existing loop, not every possible future
training regime. It is simply unsupported as the immediate engineering path. V6's 14-cell
content-sensitive read-back does not demonstrate the discrete identities, arbitrary symbol
sets, scoped variables or inspectable multi-step state this problem requires.

Option B is the shortest route to a testable native capability and gives later substrate
experiments a trustworthy semantics. Its claim must remain narrow: an implemented formal
reasoning mechanism owned by the coordinator, not emergent neural reasoning and not general
intelligence.

Option C is scientifically the most interesting successor, but only if the substrate is
assigned a measurable role. If a symbolic closure engine derives everything before the
substrate is consulted, the substrate contributes nothing. If the substrate only stores a
proof trace, that is memory participation, not inference participation.

## 5. Recommended architecture

Adopt **B then C**, subject to a separate owner implementation decision:

1. Build a small coordinator-owned native proof kernel and an independent certificate
   checker for the fragment in §3.
2. Add a versioned `LogicalReasoningPort` to the coordinator. Keep it separate from the
   grid-specific `Planner`; path planning over GridFetch is not logical entailment.
3. Record premises, rule instances, bindings, derived facts, judgments and certificates in
   the existing append-only hash-chained `ExecutionJournal`.
4. Expose intermediate obligations and candidate rule applications through a port so a
   later ALS/Icarus controller can participate without changing logical semantics.
5. Only then test substrate storage, retrieval or proposal mechanisms against the native
   symbolic controller under matched tasks and budgets.

The adapter remains a translator. It may pass R1 formulas to the coordinator and render the
coordinator's judgment. It may not unify, apply a rule, evaluate truth, select a promising
proof branch or fill in a missing conclusion. Adding a real native reasoning port after
SLIC exists is new architecture; it does not retroactively alter R2 or make its adapter
failures into reasoning failures.

## 6. Proposed native interface and state ownership

This is an interface specification for review, not code:

```
LogicalReasoningPort
    reset(problem_id, premises_digest)
    assert_formula(formula, provenance) -> premise_id
    query(formula) -> Judgment
    inspect_state() -> canonical logical-state summary
    export_certificates() -> ordered proof / exhaustion / conflict records

Judgment
    value: True | False | Uncertain | Conflict
    execution_status: complete | unsupported | resource_limit | malformed
    certificates: list[Certificate]
    premises_digest, logical_state_digest, reasoner_version
```

The coordinator owns problem identity, invocation and the authoritative journal. The proof
kernel owns substitutions, derived facts and proof obligations. ALS and Icarus state stays
opaque and separately referenced; neither may silently overwrite a logical fact or proof
status. The existing `WorkingMemoryPort` and `AssociativeMemoryPort` remain unchanged at
this stage.

A certificate must include the rule's stable identity, the complete variable substitution,
all consumed premise/derivation identities, the produced literal, and a canonical digest.
An independent checker must be able to reject a certificate without rerunning the prover.
Canonical rule/fact ordering and deterministic tie-breaking are required so identical inputs
produce byte-identical judgments and traces across processes.

The kernel must reject malformed formulas, unbound variables, unsafe rules, unsupported
quantifiers/connectives and non-finite domains explicitly. It must not silently simplify
them into the supported fragment. Recursion must be handled by a visited-state or fixed-point
rule, with a canonical termination record. No input label, proof depth, desired answer or
label-frequency feature may enter the reasoner.

## 7. Qualification gates before any benchmark is considered

| gate | required evidence | failure that it prevents |
|---|---|---|
| **S0 — specification sign-off** | Fragment, OWA/complement semantics, Conflict behaviour, interface, certificate schema and attribution rules are owner-approved | Ambiguous semantics become hidden implementation choices |
| **S1 — native logical correctness** | Hand-derived goldens for conjunction, explicit negation, variable capture, recursion, conflicting premises and Uncertain; independent certificate verification; no unsound certificate accepted | A plausible True/False output without valid inference |
| **S2 — robustness and determinism** | Byte-identical cross-process results; arbitrary fresh constants/predicates; cycle termination; resource-limit distinct from Uncertain; unsupported constructs rejected | Memorised benchmark symbols, recursive hangs and false exhaustion |
| **S3 — guard liveness** | Mutation tests remove unification, complement handling, substitution propagation, cycle detection and label blindness, and each makes a specified check FAIL | A green suite whose checks cannot fire |
| **S4 — coordinator integration** | Real port calls and journal records; thin-adapter audit; no labels before judgments freeze; end-to-end synthetic tasks not drawn from ProofWriter/FOLIO | The adapter or evaluator secretly performs reasoning |
| **S5 — substrate-participation experiments** | Separate storage, read-back, consumer-use and causal-necessity evidence under matched conditions | Calling a memory trace or correlational probe "substrate reasoning" |
| **S6 — new benchmark preregistration** | New population, arms, baselines, attribution, thresholds, authorization and result directory | Retrofitting R2 or tuning to the benchmark |

S1 is a soundness gate, so hand-derived certificate acceptance must be exact; a high average
is not enough. Generative tests must include fresh symbol names and rule order permutations.
A second implementation or external prover may be used as a **test oracle**, reported
separately, but is not required and never enters the SiR inference path.

No ProofWriter or FOLIO evaluation should occur before S4. R2 is not rerun. A later R3 must
be preregistered only after the mechanism exists and its unsupported-construction inventory
is measured again. FOLIO remains behind a separate semantics/coverage extension.

## 8. How substrate participation could be tested honestly

The native kernel creates a baseline against which substrate contributions can be measured;
it does not prove that a substrate is needed. Three different claims need different arms:

1. **Storage/read-back.** A logical state installed in ALS is returned with its identity and
   content intact. This extends V6's bounded result to logical representations; it is not
   yet inference.
2. **Consumer use.** A derived rule application changes when the installed logical state is
   shuffled or blanked, while the native controller and input problem are held fixed. This
   tests whether the consumer actually reads the state.
3. **Inference contribution.** The substrate proposes a rule instance, substitution or next
   proof obligation, and the independent checker verifies it. Compare against random and
   exhaustive native proposal under matched candidate and compute budgets.

For (3), proof verification does not supply the candidate. If the native kernel can enumerate
and solve everything before the substrate acts, the experiment measures enumeration, not a
substrate contribution. Report proposal quality, invalid-candidate rate, steps to a valid
certificate, and any accuracy difference separately. A native symbolic arm remains the
incumbent working baseline; comparing only against R2's absent interface would be a strawman.

Any neural controller claim requires fresh symbols, held-out rule structures and depths,
frozen preprocessing, per-seed results and adequately powered paired comparisons. A single
lucky seed or best-epoch score is not an architectural conclusion.

## 9. Decisions required before implementation

These are owner decisions, not choices this document silently makes:

1. **Fragment and semantics:** approve §3, including explicit Conflict and open-world
   Uncertain, or name a different logical semantics before code exists.
2. **Architecture:** approve B-then-C, choose substrate-emergence as a separate research
   route, or reject SLIC. The investigation recommends B-then-C.
3. **Ownership:** confirm that the coordinator owns the native kernel and proof journal, and
   that no ALS/Icarus reasoning claim is made without its own evidence.
4. **External tools:** decide whether any independent oracle is permitted for validation.
   None is required for the native inference path.
5. **Acceptance and scale:** approve S0–S4 before implementation, and defer benchmark
   thresholds to a later preregistration rather than selecting them now.
6. **Scope boundary:** approve the ProofWriter fragment first; do not imply FOLIO support
   from a kernel that lacks existential, disjunctive and compound-query semantics.

## 10. Investigation conclusion

The most defensible route is a **new native, inspectable symbolic reasoning mechanism inside
SiR**, followed by controlled investigation of whether the existing substrates can store,
use or propose logical structure. Expecting the present ALS/Icarus substrate to emerge into
multi-step deduction is an open research hypothesis, not an implementation plan.

This recommendation preserves what V6 established and what R2 refuted. It does not claim
that adding a symbolic kernel would make SiR generally intelligent, or that a substrate
participates merely because a proof trace passes through it. It gives the programme a way to
build the missing capability without hiding its owner or sacrificing attribution.

**Current SLIC maturity: class 4 — proposed. Nothing in this document is an implemented or
experimentally demonstrated logical-inference capability.**

