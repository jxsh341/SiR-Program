# SLIC S0 — formal semantics and certificate contract

Version: `slic-s0-v1` · 2026-11-24

Status: **B-then-C design direction and four-valued baseline semantics approved by the owner;
this formal specification is complete for review. SLIC implementation is NOT authorized.**
This document changes no code, experiment or R2 artefact. It is the proposed normative
contract against which a later implementation must be authorized and reviewed.

The words MUST, MUST NOT, SHOULD and MAY are normative. "Reasoner" means the proposed
coordinator-owned native kernel. "Checker" means an independently implemented certificate
validator, not the reasoner reporting that it agrees with itself.

## 1. Scope and semantic boundary

SLIC-1 is a **finite, function-free, open-world, explicit-negation derivation system** for
the ProofWriter-oriented fragment below. Its judgments are proof-theoretic statements about
a finite rule program. They are NOT claims of full classical first-order validity, model
satisfiability, natural-language understanding or general reasoning.

The four values True, False, Uncertain and Conflict are judgment categories. This
specification does not adopt Belnap logic, negation-as-failure, closed-world assumption or
classical explosion. Contradictions remain local to the complementary literals they concern.

FOLIO constructs are outside SLIC-1. Existential quantification, disjunction,
biconditional, XOR, function symbols, equality with special semantics and compound queries
MUST NOT be approximated into this fragment. They require a separately versioned semantics.

## 2. Input language

### 2.1 Vocabulary

- Constants are R1 `const` terms. Variables are R1 `var` terms. There are no function terms.
- A predicate has a name and fixed arity. SLIC-1 accepts unary and binary predicates. A name
  used at two arities in one problem makes the program `malformed`.
- An atom is `P(t1, ..., tk)`, `k ∈ {1,2}`.
- A literal is an atom `A` or its explicit negation `¬A`. Negation MUST directly wrap an
  atom in SLIC-1. Double negation and negation of a compound formula are unsupported.
- The complement is defined by `comp(A) = ¬A` and `comp(¬A) = A`. Complementation is not a
  derivation rule and does not mean negation-as-failure.

The 360-sample ProofWriter inventory contains 593 negations, all directly over atoms, and
no predicate-arity inconsistencies. These measurements explain the supported fragment; they
do not permit silent acceptance of constructs outside it.

### 2.2 Facts

A fact is a ground literal supplied as a premise. Facts have derivation rank zero. Duplicate
facts have set semantics; all source positions remain in presentation provenance.

### 2.3 Rules

A rule has the prenex form

$$\forall x_1\ldots\forall x_k.\;(L_1 \land \cdots \land L_m \rightarrow H),$$

where `k ≥ 0`, `m ≥ 1`, every `Li` and `H` is a literal, and every variable in `H` occurs in
the body. `k = 0` covers ground implications. Left-nested R1 conjunctions are accepted as
the same logical conjunction; source structure remains available in provenance. For the
semantic rule identity and grounding digest, the body conjunction is flattened and its
literals sorted by canonical bytes. Conjunction association and body-literal order therefore
cannot change the semantic rule identity, although the original AST remains in provenance.

A rule is **safe** only when every head variable occurs in its body. An unsafe rule is
`malformed`, with reason code `unsafe_rule`. All 2,062 universally quantified ProofWriter
rules satisfy this condition. The reasoner MUST still check safety; corpus measurements are
not a substitute for input validation.

Variables are scoped to one rule. The same source name in two rules denotes independent
variables. No variable may remain free in a fact, rule or query. Every prenex binder must
occur in that rule's body or head; a vacuous binder is `malformed`. Existential binders,
quantifiers inside bodies or heads, and non-prenex rules are unsupported.

### 2.4 Query and program

A query is one ground literal. A program contains the query and a finite set of facts and
rules. The original input order is preserved in presentation provenance but has no semantic
effect: premises and rules are sets for derivation and canonical semantic hashing.

Malformed or unsupported input produces `execution_status = malformed` or `unsupported`,
with a reason-coded inventory. It does not produce True, False, Uncertain or Conflict.

## 3. Domain, grounding and finite Herbrand base

The domain `Δ` is the sorted set of every distinct constant occurring in the premises OR the
query. Constants from the query are included even when absent from every premise, although
no such case occurs in the measured 360-sample corpus. No constant may be invented. An
empty `Δ` is unsupported rather than silently populated with a sentinel.

For a rule `R`, let `vars(R)` be the distinct variables occurring in its body or head. A
ground instance is obtained by a total substitution

$$\sigma : vars(R) \rightarrow \Delta,$$

applied simultaneously to body and head. Different variables may map to the same constant;
injectivity is not assumed. Because every binder occurs and vacuous binders are rejected,
each substitution determines a distinct ground instance. Every rule therefore has exactly
`|Δ|^|vars(R)|` ground instances.

For each predicate `P/k`, the positive Herbrand base contains `|Δ|^k` ground atoms. Thus

$$|HB_+| = \sum_{P/k} |\Delta|^k, \qquad |HB_\pm| = 2|HB_+|,$$

where `HB±` includes both polarities. For rules `R1, ..., Rn`, total ground-program size is

$$G = \sum_{i=1}^{n} |\Delta|^{|vars(R_i)|}.$$

Grounding is finite, but it can be exponential in variable count and predicate arity.
Safety establishes finite grounding, not computational cheapness. An implementation MUST
report the measurements in §6 and MUST NOT claim scalability from the safety inventory.

## 4. Derivation semantics

Let `F0` be the set of input facts. For a monotone sequence of literal sets `Fi`, a ground
rule instance with body `B` and head `H` fires when `B ⊆ Fi`; its head is added:

$$F_{i+1} = F_i \cup \{H \mid B \subseteq F_i\}.$$

The logical closure `F*` is the least fixed point of this operator. Positive and negative
literals are both ordinary members of the set. Explicit negation in a body is satisfied only
when that negative literal is present, never when its positive complement is absent.

Each derived literal has a least derivation rank:

- an input fact has rank 0;
- a derivation from body literals has rank `1 + max(rank(body literals))`;
- if several derivations exist, the literal's least rank is used.

Certificate links MUST reference lower-rank evidence. Rank therefore provides an acyclic
proof order even when the rule system is recursive. Optimized semi-naive or indexed
implementations MAY be used only if they produce exactly the same least fixed point and
record their algorithm version.

No rule performs contraposition, resolution, negation-as-failure, default reasoning or ex
falso quodlibet. The only inference operation is application of explicitly supplied rules
under a grounding substitution.

## 5. Judgments and execution states

For a ground query literal `q`, evaluate membership of `q` and `comp(q)` in `F*`:

| membership in the completed least fixed point | judgment |
|---|---|
| `q ∈ F*`, `comp(q) ∉ F*` | **True** |
| `comp(q) ∈ F*`, `q ∉ F*` | **False** |
| `q ∉ F*`, `comp(q) ∉ F*` | **Uncertain** |
| `q ∈ F*`, `comp(q) ∈ F*` | **Conflict** |

A proof of `q` alone is not a completed True judgment, because the complement might also be
derivable. True and False therefore require BOTH a decision proof and independently
verifiable exclusion of the other side. Conflict requires valid proofs of both sides and no
saturation certificate. Uncertain requires a verified saturated closure excluding both.

Conflict is local and non-explosive. A conflict over `p` does not by itself change the
judgment for an unrelated query `q`. Future benchmark scoring of Conflict must be
preregistered; it MUST NOT be coerced to Uncertain, False, True or an invalid output after
seeing results.

The following are execution states, not logical judgments:

- `unsupported`: a construct is outside this version's contract;
- `malformed`: scope, arity or input structure is invalid;
- `resource_limit`: a declared work, memory or time budget stopped completion;
- `execution_failure`: the implementation failed before completing a certified result.

A resource-limit or failed saturation check MUST NOT yield Uncertain. A final result also
carries `verification_status = verified | rejected | unverified`; only a verified result is a
certified SLIC judgment.

## 6. Termination, work limits and mandatory cost telemetry

Because `Δ`, predicates, arities and rules are finite and no new constants are introduced,
`F*` is finite and monotone. At most `|HB±| - |F0|` new literals can be added, followed by
one terminal no-change pass. Recursive rules therefore cannot justify nontermination. A
stopped loop without a fixed point is an implementation failure or resource-limit result,
never Uncertain.

Every problem MUST record, before any benchmark score is read:

| measurement | meaning |
|---|---|
| `domain_size` | `|Δ|`, including query-only constants |
| `predicate_arities` | predicate inventory and Herbrand-base sizes |
| `variables_per_rule` | distribution used to compute grounding size |
| `ground_rule_instances` | exact `G`, plus counts rejected as malformed/unsafe |
| `body_binding_candidates` | candidate substitutions or join rows examined |
| `body_matches` | successful body bindings that produced a head |
| `derived_literals` | distinct facts added, separated from duplicate derivations |
| `closure_iterations` | passes to the no-change fixed point |
| `closure_size` | final number of positive plus negative literals |
| `proof_steps` and `certificate_bytes` | evidence size, separated by judgment type |
| `checker_ground_rules_examined` | independent saturation-check work |
| `elapsed_cpu_seconds` and `peak_memory_bytes` | environment-dependent cost, when measurable |

Logical work counters are the reproducible cost measurements; wall time is secondary
environment evidence. Grounding size, inference cost and checking cost MUST be reported
separately. Aggregate totals MUST NOT hide a worst-case problem; the maximum and the problem
identity carrying it are required.

`max_ground_instances`, `max_body_binding_candidates`, `max_derivations`,
`max_closure_iterations`, `max_certificate_bytes`, memory and CPU limits are versioned run
parameters. Their values must be fixed before the corresponding experiment. Exceeding any
one produces `resource_limit` with the counter and limit recorded. Limits must not be
increased after seeing an inconvenient outcome without a new protocol version.

## 7. Certificate contract

Certificates are canonical JSON with UTF-8 encoding, sorted object keys, no floating-point
values required for semantic validity, and SHA-256 digests. The minimum semantic content is:

```
schema: slic-certificate-v1
reasoner_version, algorithm_version
problem: canonical facts, rules and query, with problem_digest
domain: sorted constants and domain_digest
judgment: True | False | Uncertain | Conflict
execution_status, verification_status
facts: content-addressed input-fact records
rules: content-addressed rules and complete grounding digest
proof_steps: ordered derivation records
closure: sorted literal set and closure_digest, when required
saturation: complete-grounding and closure digests, when required
metrics: all counters required by §6
```

A rule identity is the digest of its canonical SLIC rule form, including the flattened,
sorted body specified in §2.3. A premise identity is the digest of its canonical literal.
Source positions and duplicates are retained in a separate presentation-provenance map and
do not alter semantic identity. Bound-variable names are preserved in v1: alpha-equivalent
rules may have different identities, but this presentational difference must not change the
closure or judgment.

Each proof step contains:

- `step_id`, the digest of the complete step content;
- `rule_id` and the complete grounding substitution, sorted by variable name;
- every substituted body literal and its referenced `step_id` or input-fact identity;
- the substituted head literal, its rank and digest;
- all body ranks, allowing the checker to recompute `1 + max(body ranks)`.

True and False carry a decision proof plus the closure/saturation evidence excluding the
complement. Uncertain carries closure/saturation evidence excluding both. Conflict carries
two decision proofs, one for each side. Closure literals are sorted by canonical literal
bytes; proof steps are sorted by `(rank, step_id)`. If several proofs exist, the canonical
choice is the lexicographically smallest `(rank, rule_id, substitution bytes, evidence IDs)`.

Labels, benchmark proof depths, desired answers and label frequencies are forbidden
certificate inputs. Their presence in the semantic problem payload makes the certificate
invalid; presentation provenance must keep them in a separate evaluation object.

## 8. Independent certificate verification

The checker MUST recompute the following from the original semantic input rather than
trusting reasoner-supplied summaries:

1. **Schema and vocabulary.** Validate the supported fragment, arity consistency, scope,
   rule safety, ground query, domain and all canonical digests. Recompute `Δ`, the Herbrand
   base and every ground rule instance.
2. **Proof validity.** Check that every input fact belongs to the premises and every step
   is an exact rule instance. Re-apply the substitution independently, verify every body
   reference and rank, and confirm the head. Reject unknown evidence, forward or cyclic
   references, wrong ranks and extra underived closure entries.
3. **Saturation, when required.** Let `C` be the claimed closure. Check `F0 ⊆ C`; check
   that every member of `C` has a valid input or proof justification; and for EVERY ground
   rule instance, check that body membership in `C` implies head membership in `C`.
   Together these establish that `C` is exactly the least fixed point, not merely a
   plausible subset.
4. **Judgment.** Independently test query/complement membership. True and False fail if the
   other side is present; Uncertain fails if either side is present or saturation is not
   established; Conflict fails unless both decision proofs are valid.
5. **Resource accounting.** Recompute the logical work counters that can be derived from
   the certificate and compare them with the reported values. A failed or incomplete
   saturation check yields `unverified` or `resource_limit`, never a certified judgment.

For True, False and Uncertain, an independent implementation MAY recompute the entire
closure instead of checking a supplied saturation certificate, but it MUST use a separate
verification path. It MUST NOT call the reasoner's proof search and then describe the
matching answer as independent verification. Sharing the R1 data representation is
acceptable; sharing the inference engine is not.

A checker rejection makes the result `rejected` with a reason code. There is no option to
accept an unverified answer because it appears plausible or matches a dataset label.

## 9. Normative hand-derived examples

These examples define expected semantics for future tests. They are specification examples,
not tests that have been implemented or executed.

| case | premises and query | required outcome |
|---|---|---|
| Direct rule | `round(c)`; `∀x. round(x) → big(x)`; query `big(c)` | True, one-step proof, `¬big(c)` excluded by saturation |
| Negative body literal | `¬red(c)`; `∀x. ¬red(x) → pale(x)`; query `pale(c)` | True; `red(c)` is NOT required to be absent as a substitute proof |
| Complement derivation | `¬big(c)`; query `big(c)` | False, with proof of `¬big(c)` and exclusion of `big(c)` |
| Open-world absence | `round(c)` and no relevant rules; query `big(c)` | Uncertain after a verified fixed point; NOT False |
| Explicit conflict | `big(c)` and `¬big(c)`; query `big(c)` | Conflict from two rank-zero facts; no coercion to Uncertain |
| Local conflict | The previous conflict plus `round(c)`; query `round(d)` where `d` is in `Δ` | Uncertain, not Conflict or True by explosion |
| Recursion with a cycle | `edge(a,b)`, `edge(b,c)`, `edge(c,a)`; `edge(x,y)→path(x,y)`; `path(x,y) ∧ edge(y,z)→path(x,z)`; query `path(a,c)` | True with an acyclic rank-ordered proof and a terminating closure |
| Independent variable scopes | `∀x. red(x)→big(x)` and `∀x. green(x)→round(x)` | Substitutions in one rule cannot leak into the other |
| Incomplete budget | Any nonempty rule set with `max_ground_instances = 0` | `resource_limit`, never Uncertain |
| Unsupported existential | `∃x. red(x)` as a premise | `unsupported`, with no Skolem constant invented |

## 10. S0 completion conditions and implementation boundary

The formal contract now specifies the supported language, complement and open-world
semantics, explicit Conflict, finite grounding, recursive fixed-point termination,
execution-state separation, cost measurements, canonical certificates and independent
verification. It addresses the owner's added requirement that grounding size and inference
cost be measured rather than inferred from rule safety.

Before implementation, the owner should accept or amend this document as the S0 baseline.
Implementation then requires a separate authorization naming this document's version and
digest. The first implementation work package should be limited to the native kernel and
independent checker on normative and generative tests; coordinator integration, substrate
participation and any R3 benchmark remain later gates.

No numeric production resource limits are selected in S0. They must be justified from
measurements and frozen before the corresponding experiment. No benchmark accuracy threshold
is selected here either.

R2 remains NOT DEMONSTRATED and unchanged. FOLIO remains deferred. SLIC remains proposed,
not an implemented or experimentally demonstrated capability.

