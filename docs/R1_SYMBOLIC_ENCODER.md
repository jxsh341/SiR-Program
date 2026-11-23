# R1 — the deterministic symbolic encoder: specification and validation

Status: **complete** (2026-11-23). R1 is implementation and validation only. **No benchmark
was executed, no SiR inference was run, and no capability is claimed from these results.**
R2 will measure the existing SiR loop on depth 0–1 with this encoder's coverage and
limitations reported alongside.

Attribution boundary, unchanged: the encoder **translates benchmark syntax and does not
solve benchmark questions**. No language model, no Prover9 or other theorem prover in the
inference path, no external component supplying reasoning, and no access to answers or proof
depths during encoding. Prover9 is not installed in this environment and was not used
anywhere in R1; **no independent theorem-prover validation is claimed.**

## 1. Where things live

| item | location |
|---|---|
| representation + NLTK rendering | `prototypes/reasoning/representation.py` |
| FOLIO Unicode-FOL parser | `prototypes/reasoning/fol_parser.py` |
| ProofWriter controlled-English parser | `prototypes/reasoning/pw_parser.py` |
| encoder driver and coverage records | `prototypes/reasoning/encoder.py` |
| validation suite (stdlib only) | `prototypes/reasoning/validate_r1.py` |
| encoded artefacts | `C:/Users/user/recon/encoded/proofwriter_encoded.jsonl`, `folio_encoded.jsonl` |
| validation reports | `C:/Users/user/recon/data/r1_validation_report.json`, `r1_folio_validation.json`, `r1_proofwriter_coverage.json` |
| FOLIO structural comparison against LINC | `C:/Users/user/recon/r1_validate_folio.py` (needs the recon venv, for NLTK) |

The encoded artefacts and benchmark data stay **outside** the SiR repository; the code and
this document are inside it. No SiR architecture, frozen package or existing evidence was
modified.

## 2. Formal representation, in one page

A small explicit first-order term language, versioned (`SPEC_VERSION = 1.0.0`):

```
formula ::= atom | not formula | formula and formula | formula or formula
          | formula implies formula | formula iff formula | formula xor formula
          | forall VAR . formula | exists VAR . formula
atom    ::= PREDICATE '(' term (',' term)* ')'        -- arity >= 1
term    ::= CONSTANT | VARIABLE
```

- Canonical serialisation is JSON with a `node` tag, `json.dumps(sort_keys=True,
  separators=(",", ":"))`, so identical inputs give **byte-identical** artefacts.
- Conjunctions and disjunctions nest **left, in source order**; nothing is flattened,
  sorted or reordered, because order is part of fidelity.
- Variables keep their **source names**, and every quantifier carries its own binder;
  nothing is alpha-renamed. A free-variable analysis is provided for validation.
- `xor` is a **first-class node**, never silently rewritten. For the NLTK comparison only,
  it is rendered by its definition `(A & -B) | (-A & B)`; the stored artefact keeps `xor`.
- Precedence, loosest to tightest: `iff < implies < xor < or < and < not`. A quantifier's
  body is parsed at the loosest level, and compound bodies are parenthesised on rendering,
  because NLTK would otherwise read `all x.P -> Q` with the arrow outside the quantifier —
  a different formula, not a different spelling.

Every encoded sentence carries its source text, canonical form, sha256, predicate/arity
list and free-variable list, so a reviewer can inspect exactly what R2 will consume.

## 3. Validation results

### 3.1 FOLIO — structural fidelity against LINC's own converter

Every premise and conclusion of the **182** evaluation samples was parsed and compared with
LINC's deterministic `convert_to_nltk_rep` (imported from the cloned repository, sha256
`21b6fec715e7d0679e0aad83c75eb50ad223cf27220440911072314492a48441`). Comparison is
**structural**, using NLTK's expression parser as the normaliser, so parentheses and
whitespace cannot decide it.

**Result: 1142 / 1142 expressions parse, and 1142 / 1142 are structurally identical to the
reference.** Zero parse failures, zero mismatches, zero NLTK-side failures.

Getting there found three real gaps, each fixed and re-verified: Unicode identifiers
(`LostToIgaŚwiątek`), constants with internal periods (`y42.3billion`), and LINC's rendering
conventions (digits spelled out inside predicate names, `Top10` → `TopOneZero`; capitalisation
of mixed-case constants, `fifa22` → `FifaTwoTwo`).

### 3.2 ProofWriter — coverage over the full 360-sample corpus

**Result: 360 / 360 samples fully encoded, at every depth 0–5.** Every premise and every
conclusion is encoded; the unsupported-construction inventory for this corpus is **empty**.

Coverage was built up by measurement, not assertion: 3.9% → 37.8% → 89.4% → 100%, with each
failure class fixed in the grammar and re-measured. The last class, plural negation
(`they do not eat`), was caught **not** by the coverage number — coverage was already 100% —
but by the invariant suite, which found it producing a bogus constant and dropping the
negation. That is the difference between parsing and encoding correctly, and it is why the
invariants exist.

### 3.3 Golden cases, invariants, determinism and blindness

`prototypes/reasoning/validate_r1.py`, run with the project interpreter: **36/36 checks
pass**, and identically on a second process.

| group | checks | result |
|---|---|---|
| hand-derived golden formulas (21 ProofWriter + 4 FOLIO) | exact structural equality | all pass |
| corpus completeness | 360/360 ProofWriter, 182/182 FOLIO | pass |
| no free variables anywhere | every encoded sentence | pass |
| no constant swallowed a conjunction, verb, pronoun or auxiliary | every constant | pass |
| every negated sentence encodes a `not` node | every sentence | pass |
| every universal rule is quantified at the root | every rule | pass |
| predicate arities (adjectives 1, verbs 2) | every atom | pass |
| re-encoding is byte-identical | both suites | pass |
| output identical with labels and depths **absent** | ProofWriter | pass |
| output identical with labels and depths **permuted** | ProofWriter | pass |
| digests identical across two separate processes | both suites | pass |

Label blindness is structural as well as tested: `encoder.py` reads only `id`, `premises`,
`conclusion` (ProofWriter) or `premises-FOL`, `conclusion-FOL` (FOLIO). Depth-resolved
coverage is joined **after** encoding, never used by it.

## 4. Unsupported-construction inventory

**For these two evaluation corpora: none.** Every sentence in the 360 ProofWriter samples
and every FOL expression in the 182 FOLIO samples is encoded.

The encoder's limits are nevertheless explicit, because a narrow encoder that hides its
limits would make a later low score unreadable. These constructions raise a reason-coded
error and are **never silently dropped or approximated**:

| unsupported construction | reason code |
|---|---|
| compound objects (`eats the dog and the rabbit`) | `unsupported_clause` / `no_finite_verb` |
| existential or other quantifiers (`there`, `some`, `every`, `no`, `most`) | `unsupported_quantifier` |
| verbs outside the six measured stems (eat, see, chase, need, like, visit) | `unknown_verb` |
| adjectives outside the fourteen measured ones | `unsupported_predicate` |
| pronoun with no rule variable and no single earlier ground subject | `unresolved_pronoun` |
| FOL quantified variables other than single lowercase letters | `unsupported quantified variable` |
| bare identifiers where an atom is required (0-arity predicates) | `FOLParseError` |
| empty sentences, clauses, subjects, objects or predicates | `empty_*` |

Also absent by design: function symbols inside terms, equality and arithmetic. They do not
occur in the 182 FOLIO evaluation samples, so nothing was approximated to achieve the 1142/1142
result; if they appear in a later corpus they will fail loudly.

## 5. Separating encoding failure from SiR reasoning failure

Every encoded record carries `status` (`complete` / `incomplete`), the per-sentence `ok`
flag, and an `unsupported` list with roles, sources and reason codes. R2 must therefore
report, side by side and never merged:

1. **Coverage** — how many samples were fully encoded, overall and per depth;
2. **SiR's result over the encoded samples only**, with its interval and the chance and
   majority baselines computed on those same samples;
3. **Encoding exclusions**, listed with their reason codes, and explicitly **not** counted
   as SiR errors.

A low score with high coverage points at SiR; a low score with low coverage points at the
encoder. If a corpus change ever produces exclusions, R2's report must say which of the two
it is measuring. That was the owner's caution, and it is now a structural property of the
artefacts rather than a promise.

## 6. Hashes

Implementation (sha256, first 24 hex):

```
c1267a154219a44270769a8a  prototypes/reasoning/__init__.py
58e97d46673115ffbfa5e285  prototypes/reasoning/encoder.py
b71835fb646f9cd5b317da43  prototypes/reasoning/fol_parser.py
44a70cce0c55f47c842ee6f8  prototypes/reasoning/pw_parser.py
e4e52707d63762dd95379b87  prototypes/reasoning/representation.py
80ff4042d9300a8462b75479  prototypes/reasoning/validate_r1.py
```

Datasets and artefacts:

```
a1a43e17742ebeb2b3f3bd17f4b51f21cc1dcd57649e99449da95b75e307a30e  recon/data/proofwriter_eval_360.jsonl
444d6305acfb74ba280fb7adfc0ed95dd0d0fbc158dca2694845024b553501d1  recon/data/folio_eval_182.jsonl
734ab2cef6272a23b88db7c0b713d812eaf838acd9de6d9ef98aa63b080e63b7  recon/encoded/proofwriter_encoded.jsonl
ce8d01affeea34d890eb67e07a2abfe44e43d09cc9007c5192cc6c7d783d2e92  recon/encoded/folio_encoded.jsonl
21b6fec715e7d0679e0aad83c75eb50ad223cf27220440911072314492a48441  LINC eval/tasks/utils.py (reference converter)
```

## 7. What R1 does not establish

It does not establish that SiR can reason over these encodings, that the encodings are
semantically correct in every case (they are validated against LINC's converter, hand-derived
goldens and structural invariants, not against a proof engine), or any benchmark score. R2
must make its own measurement, with this document's coverage and limits attached.
