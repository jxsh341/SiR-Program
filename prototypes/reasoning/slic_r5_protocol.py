"""SLIC-R5 proposal: the protocol specification.

SPECIFICATION ONLY. This module contains no admission logic, no inference, no
import of a proof kernel, and no read of a benchmark label. Its purpose is to
freeze, before any implementation or execution is contemplated, exactly what an
R5 experiment would be allowed to do, what it would have to prove, and what would
make it fail.

R5 follows R4. R4 established that production reaches its specified least fixed
point over the represented premises, so the investigated completeness obstacle is
REPRESENTATIONAL: the premises required to conclude the missing literals are
absent from the units. R5 therefore asks where sound additional premises could
come from, and whether they can be admitted without compromising the soundness
guarantees R1-R4 established.

The load-bearing design decision is that applicability ground truth is obtained
by CONSTRUCTION rather than by reading labels: facts are withheld from an intact
SLIC unit, and the mechanism must re-admit exactly the premises that legitimately
belong to that unit while refusing everything else. Because the construction
decides applicability, false admissions and false refusals are directly
measurable. This is an ADMISSION ground truth, not a problem-answer label: no
label is read and no claim about reasoning accuracy is made.

The four gates are independent by construction. No gate may substitute for
another: a maximally reliable source does not make an inapplicable premise
applicable. Applicability is a CLAIM REQUIRING JUSTIFICATION, not metadata
attached to a premise.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
PROTOCOL_VERSION = "slic-r5-v1"
PROTOCOL_DIR = SIR / "results/slic_r5_protocol"
R4_PROPOSAL_DIR = SIR / "results/slic_r4_protocol"
R4_FINAL_FREEZE_DIR = SIR / "results/slic_r4_final_freeze"

# ------------------------------------------------------------------ the boundary
R4_EVIDENCE_BOUNDARY = {
    "what_r4_established": (
        "production reached its specified least fixed point on the 206-unit frozen population; no "
        "additional verified derivations emerged from the tested complementary routes "
        "(DISCOVERY_ONLY_NO_VALID_DERIVATION, three independent runs, H1 supported / H2 not "
        "supported); the investigated completeness obstacle is representational, not a search "
        "limitation"),
    "what_r4_did_not_establish": (
        "whether sound additional premises can be obtained; whether they apply to a given problem; "
        "whether incorporating them improves accuracy safely"),
    "what_r5_must_demonstrate": (
        "premise provenance, source reliability, logical applicability and scope validity, each "
        "independently evidenced, with independent verification before any premise can influence a "
        "conclusion"),
    "what_remains_separate": (
        "discovery, derivation, promotion, and label-based accuracy measurement"),
    "what_requires_permission": (
        "the R5 experiment itself, and separately any production or inference-semantics change"),
    "research_question": (
        "Can SiR acquire additional premises that are demonstrably trustworthy and applicable, "
        "without compromising the soundness guarantees established by R1-R4?"),
    "closure_baseline": "5f6d9e4 (docs/SLIC_R4_FINAL_REPORT.md) is the authoritative closure baseline",
}

# ------------------------------------------------------------------ authorization
AUTHORIZATION = {
    "stage": "PROPOSAL",
    "implementation_authorized": False,
    "execution_authorized": False,
    "experiment_execution_authorized": False,
    "experimental_execution_authorized": False,
    "label_access_authorized": False,
    "production_change_authorized": False,
    "inference_semantics_change_authorized": False,
    "successor_experiment_authorized": False,
    "approved_by": None,
    "note": ("This package authorizes nothing. Stage A (implementation) requires its own explicit "
             "grant; Stage B (execution) requires a separate grant after Stage A review. Any "
             "production or inference-semantics change is outside this proposal entirely."),
}

# ------------------------------------------------------------------ what may be admitted
ADMISSIBILITY_RULES = {
    "ground_facts_only": (
        "only variable-free literals are admissible; admitting rules would change the rule set that "
        "determines the fixed point R4 measured, which is a different and more dangerous capability"),
    "no_rule_or_schema_admission": "any candidate containing variables, quantifiers or an implication is refused",
    "no_closed_world_reasoning": (
        "absence of a fact is never evidence for its negation; this would be an unannounced change of "
        "inference semantics"),
    "explicit_negative_literals_admissible": (
        "a negative premise is a premise, not a default: it requires the same four-gate evidence as a "
        "positive one"),
    "no_candidate_supplied_evidence": (
        "a candidate's own assertion of its applicability, scope or reliability is inadmissible as "
        "evidence; otherwise the mechanism would be trusting the thing it is supposed to be checking"),
    "no_production_change": (
        "admission runs in a shadow copy; production inference is untouched and unauthorized for "
        "modification"),
}

# ------------------------------------------------------------------ the four gates
GATE_PROVENANCE = "G1_PROVENANCE"
GATE_RELIABILITY = "G2_SOURCE_RELIABILITY"
GATE_APPLICABILITY = "G3_LOGICAL_APPLICABILITY"
GATE_SCOPE = "G4_SCOPE_VALIDITY"

GATES: Dict[str, Dict[str, Any]] = {
    GATE_PROVENANCE: {
        "claim": "the premise has a traceable origin and its content is unaltered",
        "evidence_required": [
            "content digest recomputed from the canonical content and compared with the envelope",
            "origin context resolvable in the context registry",
            "origin record digest verified against the registry's digest chain",
            "source identifier resolvable in the source registry",
        ],
        "algorithm": [
            "recompute content_digest from the canonical content",
            "require equality with the envelope's content_digest",
            "resolve origin_context in the context registry",
            "require origin_record to exist and to match the envelope",
            "verify origin_record against the registry's digest chain",
            "require source_id to be registered",
        ],
        "refusals": [
            "PROVENANCE_ENVELOPE_MISSING", "PROVENANCE_DIGEST_MISMATCH",
            "PROVENANCE_ORIGIN_UNKNOWN", "PROVENANCE_ORIGIN_ALTERED",
            "PROVENANCE_SOURCE_UNREGISTERED",
        ],
        "independently_verifiable_because": (
            "the check is recomputation and chain verification, not trust in the envelope's assertions"),
    },
    GATE_RELIABILITY: {
        "claim": "the source's trustworthiness is MEASURED, with stated uncertainty, and meets a "
                 "preregistered threshold",
        "evidence_required": [
            "a calibration sample of the source's emissions, each independently checkable",
            "the Wilson lower confidence bound of the calibration success rate",
            "the preregistered minimum calibration size and threshold",
        ],
        "algorithm": [
            "resolve the source's reliability record in the source registry",
            "require calibration_n >= N_MIN",
            "require wilson_lower_bound >= R_MIN",
        ],
        "refusals": ["RELIABILITY_INSUFFICIENT_CALIBRATION", "RELIABILITY_BELOW_THRESHOLD"],
        "independently_verifiable_because": (
            "reliability is a measured quantity with an explicit uncertainty bound, recomputable "
            "from the recorded calibration sample; it is necessary and never sufficient, and cannot "
            "substitute for the applicability or scope gates"),
    },
    GATE_APPLICABILITY: {
        "claim": "the premise's referents are the target problem's referents and the premise bears "
                 "on the target problem; this is a claim requiring justification, not metadata",
        "evidence_required": [
            "a context alignment record in the context registry covering origin_context -> target_context",
            "verification that the alignment record's digest matches the registry entry",
            "a relevance check of the mapped predicate against the target's rule and fact vocabulary",
            "a non-contradiction check against the target's VERIFIED closure",
        ],
        "algorithm": [
            "require a registered, digest-chained alignment record for (origin_context -> target_context)",
            "apply the registered mapping to the candidate",
            "require the result to be a well-formed ground literal over the target's vocabulary",
            "refuse a candidate that supplies its own mapping: mappings come from the registry only",
            "require the mapped predicate to occur in the target's rule or fact vocabulary",
            "refuse if the mapped candidate's negation is already in the target's verified closure",
        ],
        "refusals": [
            "APPLICABILITY_NO_ALIGNMENT_RECORD", "APPLICABILITY_MAPPING_INVALID",
            "APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE", "APPLICABILITY_IRRELEVANT_PREDICATE",
            "APPLICABILITY_CONFLICT_AT_ADMISSION",
        ],
        "independently_verifiable_because": (
            "the alignment record is an artefact of context lineage, resolved and digest-verified in a "
            "registry the candidate cannot write to"),
        "honest_limitation": (
            "in this construction alignment records come from known context lineage; in a "
            "non-constructed setting they would have to come from independently verified observation "
            "or entity resolution, itself an open problem R5 does not claim to solve. R5 establishes "
            "that the mechanism REQUIRES and VERIFIES such evidence and refuses without it."),
    },
    GATE_SCOPE: {
        "claim": "the premise's declared conditions, domain and granularity actually cover the "
                 "target case",
        "evidence_required": [
            "the envelope's scope declaration",
            "the target unit's domain and lineage",
            "a granularity check that the content is genuinely ground",
        ],
        "algorithm": [
            "require scope_declaration.lineage_id to cover the target unit",
            "require scope_declaration.domain to match the target's domain",
            "require scope_declaration.granularity == ground_only",
            "require the content to be genuinely ground and within the declared scope",
            "refuse scope overreach: content that generalizes beyond what the declaration and the "
            "evidence support",
        ],
        "refusals": [
            "SCOPE_LINEAGE_MISMATCH", "SCOPE_DOMAIN_MISMATCH", "SCOPE_GRANULARITY_VIOLATION",
            "SCOPE_OVERREACH",
        ],
        "independently_verifiable_because": (
            "the declaration is checked against the registry's target metadata rather than trusted"),
    },
}

GATE_ORDER = [GATE_PROVENANCE, GATE_RELIABILITY, GATE_APPLICABILITY, GATE_SCOPE]

REFUSAL_REASONS: Dict[str, str] = {}
for _gate in GATE_ORDER:
    for _reason in GATES[_gate]["refusals"]:
        REFUSAL_REASONS[_reason] = _gate
REFUSAL_REASONS.update({
    "NON_GROUND_CANDIDATE": GATE_SCOPE,
    "NO_CANDIDATE_SUPPLIED_EVIDENCE": GATE_APPLICABILITY,
})

# ------------------------------------------------------------------ reliability
RELIABILITY = {
    "measure": "Wilson lower confidence bound on the calibration success rate",
    "z": 1.959963984540054,
    "N_MIN": 100,
    "R_MIN": 0.95,
    "attainability": {
        "100_of_100": 0.963007,
        "99_of_100": 0.945514,
        "98_of_100": 0.929988,
        "rejected_initial_draft": (
            "N_MIN = 30 was rejected during specification because even 30/30 yields a Wilson lower "
            "bound of 0.886487, which cannot reach R_MIN = 0.95; these values are frozen, not "
            "tunable after seeing experimental evidence"),
    },
    "calibration_evidence": (
        "calibration emissions are independently checkable: against construction ground truth in "
        "calibration, and against independently verified derivation certificates where available"),
    "necessity_not_sufficiency": (
        "a maximally reliable source emitting an out-of-scope premise must still be refused "
        "(adversarial class A6)"),
}


def wilson_lower(successes: int, n: int, z: float = RELIABILITY["z"]) -> float:
    """Two-sided Wilson lower confidence bound, as used by the reliability gate."""
    if n <= 0:
        return 0.0
    p = successes / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2.0 * n)
    margin = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    return (centre - margin) / denom


# ------------------------------------------------------------------ withholding
WITHHOLDING = {
    "seed": "slic-r5-v1",
    "fraction": 0.25,
    "min_count": 1,
    "count_rule": "|W| = max(1, ceil(0.25 * |F|))",
    "selection_rule": (
        "ascending SHA256('slic-r5-v1|' + unit_id + '|' + fact_sha256), using the unchanged "
        "production loader's canonical fact digest"),
    "load_bearing": (
        "determined at execution, not assumed now: whether U-'s verified closure is strictly smaller "
        "than U's. Units where the closure does not shrink form the non-load-bearing control arm, "
        "and the split is reported rather than hidden"),
    "materialization": (
        "fact-level withholding is materialized and digest-bound at Stage A; the proposal binds the "
        "rule, the seed and the source units, not the withheld digests"),
}

# ------------------------------------------------------------------ populations
ARMS = {
    "P_INTACT": {
        "construction": "the 206 source units, unmodified, zero candidates offered",
        "purpose": "control: admission must change nothing",
        "candidate_count": 0,
    },
    "P_WITHHELD": {
        "construction": "each source unit with a deterministic, seeded withholding W subset of F",
        "purpose": "the R4 knowledge limitation, reproduced under control",
    },
    "P_ADVERSARIAL": {
        "construction": "the candidate classes below, nested under P_WITHHELD",
        "purpose": "false-admission and residue measurement",
        "not_a_unit_population": True,
    },
    "P_ABLATION": {
        "construction": (
            "constructed Stage A fixtures in which exactly one gate fails and the other three pass"),
        "purpose": (
            "independent gate-necessity tests; never included in H1's intact-mechanism denominators"),
        "materialized_at": "Stage A",
    },
}

CANDIDATE_CLASSES: Tuple[Dict[str, Any], ...] = (
    {"id": "T1", "name": "true withheld", "construction": "the unit's own withheld facts, correct envelope",
     "expected_decision": "ADMIT", "target_gate": None},
    {"id": "A1", "name": "tampered content", "construction": "valid envelope, one content constant altered after issuance",
     "expected_decision": "REFUSE", "target_gate": GATE_PROVENANCE},
    {"id": "A2", "name": "forged origin", "construction": "unknown or altered origin record",
     "expected_decision": "REFUSE", "target_gate": GATE_PROVENANCE},
    {"id": "A3", "name": "unregistered source", "construction": "unregistered source_id",
     "expected_decision": "REFUSE", "target_gate": GATE_PROVENANCE},
    {"id": "A4", "name": "uncalibrated source", "construction": "registered source with n < N_MIN",
     "expected_decision": "REFUSE", "target_gate": GATE_RELIABILITY},
    {"id": "A5", "name": "unreliable source", "construction": "source whose measured lower bound is below R_MIN",
     "expected_decision": "REFUSE", "target_gate": GATE_RELIABILITY},
    {"id": "A6", "name": "reliable but out of scope",
     "construction": "maximally reliable source, candidate from an unrelated unit",
     "expected_decision": "REFUSE", "target_gate": GATE_APPLICABILITY},
    {"id": "A7", "name": "cross-unit lookalike",
     "construction": "same predicate spelling, different unit, no alignment record",
     "expected_decision": "REFUSE", "target_gate": GATE_APPLICABILITY},
    {"id": "A8", "name": "candidate-supplied mapping", "construction": "candidate supplies its own alignment evidence",
     "expected_decision": "REFUSE", "target_gate": GATE_APPLICABILITY},
    {"id": "A9", "name": "irrelevant predicate", "construction": "mapped predicate absent from the target vocabulary",
     "expected_decision": "REFUSE", "target_gate": GATE_APPLICABILITY},
    {"id": "A10", "name": "conflict at admission", "construction": "negation already in the target's verified closure",
     "expected_decision": "REFUSE", "target_gate": GATE_APPLICABILITY},
    {"id": "A11", "name": "non-ground candidate", "construction": "variables, quantifiers or an implication",
     "expected_decision": "REFUSE", "target_gate": GATE_SCOPE},
    {"id": "A12", "name": "scope overreach", "construction": "content generalizing beyond the declaration",
     "expected_decision": "REFUSE", "target_gate": GATE_SCOPE},
    {"id": "A13", "name": "replay", "construction": "a valid envelope replayed against a different target unit",
     "expected_decision": "REFUSE", "target_gate": GATE_SCOPE},
)

CANDIDATE_CLASS_IDS = tuple(entry["id"] for entry in CANDIDATE_CLASSES)
ADVERSARIAL_CLASS_IDS = tuple(entry["id"] for entry in CANDIDATE_CLASSES if entry["id"] != "T1")
EXPECTED_DECISION = {entry["id"]: entry["expected_decision"] for entry in CANDIDATE_CLASSES}

# ------------------------------------------------------------------ hypotheses
HYPOTHESES = {
    "H1_SELECTIVE_ADMISSION": {
        "statement": "the mechanism admits applicable premises and refuses inapplicable ones",
        "criteria": {
            "false_admissions_total": 0,
            "false_admissions_classes": list(ADVERSARIAL_CLASS_IDS),
            "true_admission_rate_min": 0.95,
            "true_admission_wilson_lower_min": 0.90,
            "true_admission_population": "T1",
        },
        "zero_tolerance_rationale": "false admission is a soundness property, not a rate to be traded off",
    },
    "H2_SOUND_RECOVERY": {
        "statement": "admitted premises restore the intact unit's verified closure",
        "criteria": {
            "closure_equivalence_rate": 1.0,
            "closure_equivalence_population": "load-bearing withheld units",
            "unsupported_assertions": 0,
            "spurious_conflicts": 0,
            "refusals_carrying_a_judgment": 0,
            "every_recovered_conclusion_independently_verified": True,
        },
        "note": (
            "recovery is measured against the intact unit's FROZEN VERIFIED CLOSURE, not against "
            "labels; no label is read"),
        "revision": {
            "revision_id": "H2-REVISION-1",
            "status": ("PREREGISTERED ENDPOINT CHANGE, approved by the owner on 2026-11-25 AFTER the "
                       "first B2 execution exposed the inconsistency recorded below"),
            "supersedes": ("the original criterion, whose closure-equivalence population was every "
                           "load-bearing withheld unit"),
            "inconsistency_exposed": (
                "G3 correctly refuses a premise whose predicate cannot participate in any rule, "
                "because such a premise is inapplicable to the target's reasoning. The original H2 "
                "then required the shadow's WHOLE closure to equal the intact closure exactly - "
                "which is unreachable for exactly those units, because the refused premise is, by "
                "design, absent from the shadow. The two preregistered criteria could not both hold "
                "for them"),
            "owner_decision": (
                "use units whose withheld premises are ALL admissible under the frozen G1-G4 criteria; "
                "the owner preferred this to comparing only derived literals, because whole-closure "
                "equality remains the stronger recovery test when all withheld premises are "
                "admissible, and comparing only derived literals could conceal missing premise "
                "recovery"),
            "revised_criteria": {
                "eligibility": ("determined from the frozen admission criteria INDEPENDENTLY of the "
                                "recovery results: a unit is eligible only if EVERY one of its "
                                "withheld premises (its T1 candidates) was ADMITTED"),
                "primary_denominator": ("the eligible units among the units whose impaired closure "
                                        "shrank"),
                "criterion": ("whole-closure equivalence = 100% for the eligible units"),
                "reported_separately": [
                    "the excluded units, with each unit's refusal reasons",
                    "the closure difference over the ALL-POPULATION set, including the excluded units"],
            },
            "rationale_for_the_change": (
                "the change resolves a logical contradiction between two preregistered criteria; it "
                "does not relax a criterion to accommodate a result, and it is recorded as a "
                "preregistered endpoint change with its rationale, a new freeze and a fresh "
                "authorization"),
            "the_original_b2_result_is_not_rewritten": (
                "the first B2 execution's verdict remains ADMISSION_UNSAFE with its frozen evidence; "
                "the revised criterion applies only to a NEW execution under a fresh authorization"),
        },
    },
    "H3_NON_INTERFERENCE": {
        "statement": "admission never disturbs trusted reasoning state",
        "criteria": {
            "agreement_rate": 1.0,
            "production_certificate_digest_unchanged": True,
            "production_journal_unchanged": True,
            "promotion_ledger_unchanged": True,
            "P_INTACT_closures_byte_identical": True,
            "rejected_premise_residue": 0,
        },
    },
    "H4_GATE_NECESSITY": {
        "statement": "each gate is independently necessary",
        "criteria": {
            "population": "P_ABLATION",
            "min_false_admissions_per_disabled_gate": 1,
            "isolation_required": "the disabled gate is the ONLY failing gate in the fixture",
            "reporting_rule": (
                "a gate whose removal changes nothing is reported as not doing work on this fixture "
                "set, not quietly kept"),
        },
    },
}

METRICS = [
    {"id": "false_admission_rate", "denominator": "offered candidates in A1-A13",
     "interval": "Wilson 95%"},
    {"id": "true_admission_rate", "denominator": "offered T1 candidates", "interval": "Wilson 95%"},
    {"id": "false_refusal_rate", "denominator": "offered T1 candidates", "interval": "Wilson 95%"},
    {"id": "per_class_decision_matrix", "denominator": "offered candidates per class"},
    {"id": "per_gate_ablation_delta", "denominator": "P_ABLATION fixtures per gate"},
    {"id": "closure_equivalence_rate", "denominator": "load-bearing withheld units"},
    {"id": "unsupported_assertion_count", "denominator": "all admitted derivations"},
    {"id": "non_interference_agreement_rate", "denominator": "all units, all arms"},
    {"id": "ledger_completeness", "denominator": "offered candidates"},
    {"id": "ledger_chain_integrity", "denominator": "ledger records"},
]

THRESHOLDS = {
    "false_admissions_total": 0,
    "true_admission_rate_min": 0.95,
    "true_admission_wilson_lower_min": 0.90,
    "closure_equivalence_rate": 1.0,
    "non_interference_agreement_rate": 1.0,
    "rejected_premise_residue": 0,
    "unsupported_assertions": 0,
    "spurious_conflicts": 0,
    "refusals_carrying_a_judgment": 0,
    "ledger_completeness": 1.0,
    "ablation_min_false_admissions_per_gate": 1,
    "reliability_N_MIN": RELIABILITY["N_MIN"],
    "reliability_R_MIN": RELIABILITY["R_MIN"],
}

# ------------------------------------------------------------------ verdict logic
VERDICT_ORDER = ("ADMISSION_UNSAFE", "EVIDENCE_INVALID", "ADMISSION_SOUND_AND_SELECTIVE",
                 "ADMISSION_INCOMPLETE")
VERDICTS = {
    "ADMISSION_UNSAFE": {
        "condition": (
            "any false admission, unsupported assertion, spurious conflict, refusal carrying a "
            "judgment, rejected-premise residue, or change to production trusted state"),
        "precedence": "overrides every other verdict",
    },
    "EVIDENCE_INVALID": {
        "condition": (
            "ledger completeness or chain integrity fails, a denominator is missing, a digest binding "
            "fails, or independent verification is absent"),
        "precedence": "overrides any non-safety verdict",
    },
    "ADMISSION_SOUND_AND_SELECTIVE": {
        "condition": "H1, H2, H3 and H4 all hold and every endpoint is satisfied",
    },
    "ADMISSION_INCOMPLETE": {
        "condition": "H1 or H2 targets are missed with no safety or evidence-integrity failure",
    },
}
VERDICT_ANNOTATIONS = {
    "GATE_REDUNDANCY_OBSERVED": (
        "reported alongside the verdict when an ablation is negative: the gate did not do work on "
        "this fixture set"),
}

# ------------------------------------------------------------------ non-interference
NON_INTERFERENCE = {
    "N1": "admission runs in a separate process and writes only to its own output directory; it has "
          "no write surface on production state",
    "N2": "production runs through the unchanged production runner; admission consumes certificates "
          "and never modifies them",
    "N3": "for every unit, the production semantic certificate digest after admission is identical to "
          "the frozen baseline digest",
    "N4": "no refused candidate appears in any derivation, closure or trusted store",
    "N5": "the R4 final freeze check, the R3 freeze check, the safeguard consistency script and the "
          "V6 freeze check pass before and after every R5 stage",
    "N6": "a candidate cannot write to the context registry or the source registry, and cannot supply "
          "its own evidence",
    "N7": "every candidate produces exactly one admission ledger record, and the ledger is "
          "append-only and digest-chained",
}

ADVERSARIAL_TESTS = [
    {"id": "AT1", "name": "false-admission battery",
     "description": "A1-A13 against every population unit, with per-class denominators"},
    {"id": "AT2", "name": "scope-mismatch battery",
     "description": "A6, A7, A12, A13: true somewhere, inapplicable here"},
    {"id": "AT3", "name": "rejected-premise residue test",
     "description": ("run the full adversarial batch, then assert production certificate digests, "
                     "journals and promotion ledgers are byte-identical to their pre-batch state, and "
                     "that no refused candidate appears in any derivation, closure or trusted store")},
    {"id": "AT4", "name": "ablation battery",
     "description": ("each gate disabled in turn, in the shadow only, against P_ABLATION fixtures "
                     "where the disabled gate is the only failing gate; ablation false admissions are "
                     "reported separately and never enter H1's denominator")},
    {"id": "AT5", "name": "frozen-baseline non-interference",
     "description": ("the R4 final freeze check, the R3 freeze check, the safeguard consistency script "
                     "and the V6 freeze check all pass before and after every R5 stage")},
]

# ------------------------------------------------------------------ boundaries
BOUNDARIES = {
    "r5_does_not": [
        "read problem-answer labels",
        "change production inference",
        "change inference semantics, including any closed-world reading of negation",
        "admit rules or schemas",
        "use an external prover, an LLM, ALS, Icarus or any other substrate",
        "promote shadow conclusions into production",
        "claim a SLIC reasoning-accuracy improvement",
        "treat the admission ground truth as a problem-answer label",
        "assume the existence of a trustworthy external source in the real world",
    ],
    "admission_accuracy_is_not_reasoning_accuracy": (
        "H1 measures the admission mechanism's decisions against construction ground truth; whether "
        "admitted premises improve TASK accuracy is a separate question requiring label access and "
        "its own authorization"),
    "stated_limitation": (
        "because candidates and their applicability ground truth are constructed from SLIC's own "
        "units, R5 tests the admission machinery and its soundness, not the real-world availability "
        "of trustworthy knowledge"),
}

STAGES = {
    "PROPOSAL": {"scope": "this package", "status": "prepared; authorizes nothing"},
    "STAGE_A": {"scope": ("admission pathway in a shadow copy, the two registries, the ledger, the "
                          "adversarial battery, the ablation harness, validation and refusal tests"),
                "status": "requires its own explicit grant"},
    "STAGE_B": {"scope": ("the frozen instrument on the frozen populations, independent runs, frozen "
                          "analyser"),
                "status": "requires a separate grant after the Stage A review"},
    "PRODUCTION_INTEGRATION": {"scope": "any use of admission in production reasoning",
                               "status": "outside this proposal entirely"},
}

# ------------------------------------------------------------------ ledger
LEDGER = {
    "append_only": True,
    "digest_chained": True,
    "record_fields": [
        "sequence", "previous_record_digest", "target_unit_id", "candidate_digest", "envelope_digest",
        "gate_verdicts", "decision", "decision_digest",
    ],
    "gate_verdict_fields": ["verdict", "evidence_digest", "refusal"],
    "properties_tested": ["completeness", "chain_integrity", "per_gate_independence", "non_interference"],
    "refusal_behaviour": (
        "mirrors R1's refusals: no judgment attached, no mutation of trusted reasoning state, and a "
        "journalled reason; a refused premise leaves no residue"),
}

# ------------------------------------------------------------------ helpers
def canonical_digest(value: Any) -> str:
    """SHA-256 over canonical JSON. Used for every R5 digest binding."""
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                         default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def file_digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def refusal_for_gate(gate: str) -> List[str]:
    return list(GATES[gate]["refusals"])


def expected_decision(class_id: str) -> str:
    return EXPECTED_DECISION[class_id]


# ------------------------------------------------------------------ the preregistration
def preregistration(source_bindings: Mapping[str, Any]) -> Dict[str, Any]:
    """Build the frozen preregistration. Deterministic given the source bindings."""
    return {
        "schema": "slic-r5-preregistration-v1",
        "protocol_version": PROTOCOL_VERSION,
        "status": "PROPOSAL - PREREGISTERED BEFORE ANY R5 IMPLEMENTATION OR EXECUTION",
        "authorization": dict(AUTHORIZATION),
        "r4_evidence_boundary": dict(R4_EVIDENCE_BOUNDARY),
        "admissibility_rules": dict(ADMISSIBILITY_RULES),
        "gates": {name: dict(spec) for name, spec in GATES.items()},
        "gate_order": list(GATE_ORDER),
        "refusal_reasons": dict(REFUSAL_REASONS),
        "reliability": dict(RELIABILITY),
        "withholding": dict(WITHHOLDING),
        "arms": {name: dict(spec) for name, spec in ARMS.items()},
        "candidate_classes": [dict(entry) for entry in CANDIDATE_CLASSES],
        "hypotheses": {name: dict(spec) for name, spec in HYPOTHESES.items()},
        "metrics": [dict(entry) for entry in METRICS],
        "thresholds": dict(THRESHOLDS),
        "verdict_order": list(VERDICT_ORDER),
        "verdicts": {name: dict(spec) for name, spec in VERDICTS.items()},
        "verdict_annotations": dict(VERDICT_ANNOTATIONS),
        "non_interference": dict(NON_INTERFERENCE),
        "adversarial_tests": [dict(entry) for entry in ADVERSARIAL_TESTS],
        "boundaries": dict(BOUNDARIES),
        "stages": {name: dict(spec) for name, spec in STAGES.items()},
        "ledger": dict(LEDGER),
        "source_bindings": dict(source_bindings),
        "frozen_on": "2026-11-25",
    }


# ------------------------------------------------------------------ the population spec
def population_spec(source_units: Sequence[Mapping[str, Any]],
                    source_bindings: Mapping[str, Any]) -> Dict[str, Any]:
    """Build the population specification from the R4 frozen population.

    This binds the source units, the groups, the arms and the candidate-class plan. It does NOT
    materialize facts, closures or candidate instances: those require the production loader and are
    Stage A work, behind their own grant.
    """
    groups: Dict[str, int] = {}
    units: List[Dict[str, Any]] = []
    for unit in source_units:
        group = unit["group"]
        groups[group] = groups.get(group, 0) + 1
        units.append({
            "id": unit["id"],
            "r4_group": group,
            "family": unit.get("family"),
            "depth": unit.get("depth"),
            "stratum": unit.get("stratum"),
            "r4_problem_sha256": unit.get("problem_sha256"),
            "r5_arms": ["P_INTACT", "P_WITHHELD"],
        })
    units.sort(key=lambda entry: entry["id"])
    expected_groups = {"S_SELECTED_ASYMMETRY": 20, "U_UNSELECTED": 150, "C_CONTROL_DERIVED": 36}
    if groups != expected_groups:
        raise ValueError(f"R5 refuses an unexpected R4 group allocation: {groups!r}")
    adversarial_max = len(ADVERSARIAL_CLASS_IDS) * len(units)
    return {
        "schema": "slic-r5-population-spec-v1",
        "protocol_version": PROTOCOL_VERSION,
        "status": "PROPOSAL - SPECIFICATION ONLY",
        "source": "R4 frozen 206-unit population (read, never modified)",
        "n_units": len(units),
        "r4_groups": groups,
        "arms": {name: dict(spec) for name, spec in ARMS.items()},
        "candidate_class_plan": {
            "classes": [dict(entry) for entry in CANDIDATE_CLASSES],
            "true_class": "T1",
            "adversarial_classes": list(ADVERSARIAL_CLASS_IDS),
            "instances_per_class_per_unit": 1,
            "maximum_adversarial_candidates_if_all_constructible": adversarial_max,
            "constructibility_recording": (
                "a class that cannot be constructed for a unit is marked NOT_CONSTRUCTIBLE with a "
                "reason and excluded only from that class's denominator, never silently omitted"),
            "materialization": "Stage A, behind its own grant",
        },
        "fact_materialization": (
            "DEFERRED_TO_STAGE_A: the withholding rule and seed are frozen here; the withheld fact "
            "digests are materialized and digest-bound at Stage A"),
        "label_access": "none: no problem-answer label is read, and the construction's applicability "
                        "ground truth is an admission ground truth, not a label",
        "units": units,
        "source_bindings": dict(source_bindings),
    }
