# SLIC S0 acceptance record

Date: 2026-11-24

## Owner decision

**S0 ACCEPTED — `slic-s0-v1`. No amendments requested.**

| item | accepted binding |
|---|---|
| specification | `docs/SLIC_S0_FORMAL_SEMANTICS.md` |
| specification commit | `9612986` |
| specification SHA-256 | `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364` |
| architecture direction | B-then-C: native symbolic baseline first, substrate participation second |
| initial scope | ProofWriter-supported fragment |
| FOLIO | Deferred to a separate semantics extension |
| R2 findings | Preserved unchanged |
| V6 findings | Preserved unchanged |
| SLIC implementation authorization | **NOT GRANTED** |

## Qualification preserved verbatim in substance

This is owner acceptance of the specification based on the supplied description, **not a
claim that the owner independently inspected the complete committed document**. Acceptance
is not an independent technical review verdict and does not eliminate the need for
implementation-time certificate verification, tests and review.

## Accepted semantic commitments

- Open-world semantics with explicit negation; absence of a proof is not falsity.
- True, False, Uncertain and local non-explosive Conflict remain distinct.
- Recursive rules use least-fixed-point semantics.
- Proof certificates are rank-ordered and independently verifiable.
- True and False require complement exclusion; Uncertain requires verified saturated closure.
- Resource exhaustion is an execution state, never Uncertain.
- Grounding, inference, certificate and independent-checking costs must be measured.
- Unsafe rules produce `malformed/unsafe_rule`.
- Conjunctive bodies have a canonical semantic identity independent of association and body
  order.

## Boundary for the next decision

S1 is the proposed implementation of the native symbolic proof kernel and independent
certificate checker against the accepted contract. It remains unimplemented and
**requires a separate explicit owner authorization** naming the S0 version and digest above.

This record itself grants no implementation, experiment, architecture modification, substrate
integration, benchmark rerun or external-prover use. The accepted S0 specification is not
edited by this record.
