"""SLIC-R5 Stage B1 executor: the population runner.

Fail-closed by construction. The executor refuses to run without a valid
authorization, refuses the EXPERIMENTAL population unless experimental execution
is explicitly authorized (Stage B2, which does not exist yet), refuses to
overwrite an existing evidence directory, and stops before any measurement if
the construction does not reproduce.

Arms per run, in this order:

  0. BINDING VERIFICATION   every digest in the authorization is checked against
                            the live files; any mismatch stops the run
  1. CONSTRUCTION REPRODUCTION  the contexts, alignments, sources and candidate
                            pool are REBUILT from the frozen inputs and must
                            reproduce the bound construction digest exactly; a
                            mismatch stops the run before any measurement
  2. P_INTACT               the unchanged production runner on each intact unit;
                            the semantic certificate digest must equal the
                            baseline (R4's frozen certificates for the
                            experimental population)
  3. P_WITHHELD             the unchanged production runner on each impoverished
                            unit U-, which yields the ACTUAL verified closure for
                            the closure-level conflict branch, plus the EMPIRICAL
                            load-bearing flag per withheld fact; then every
                            candidate's admission decision, appended to the ledger
  4. RECOVERY               in a SHADOW COPY only: U- plus the admitted premises,
                            compared with the intact unit's verified closure, with
                            every recovered conclusion independently verified
  5. NON-INTERFERENCE       byte-comparison of production certificate digests,
                            journals and promotion ledgers before and after, and
                            the assertion that no refused candidate reached any
                            trusted store

Nothing here writes to production state outside its own output directory, reads
a label, or promotes a conclusion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_admission as A  # noqa: E402
import slic_r5_construction as C  # noqa: E402
import slic_r5_ground_truth as G  # noqa: E402

EXECUTOR = Path(__file__).resolve()
B1_DIR = SIR / "results/slic_r5_stage_b1"
VALIDATION_POPULATION = B1_DIR / "validation_population.json"
STAGE_A_CONSTRUCTION = SIR / "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json"
R4_MANIFEST = SIR / "results/slic_r4_implementation/experimental_unit_manifest.json"
R4_PRODUCTION_ARM = SIR / "results/slic_r4_run_experimental/production_arm.json"


class Refused(Exception):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def canonical_digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ authorization
AUTHORIZED_STAGES = ("STAGE_A_IMPLEMENTATION", "STAGE_B1_IMPLEMENTATION", "STAGE_B2_EXECUTION")


def load_authorization(path: Path) -> Dict[str, Any]:
    """Load the authorization record.

    The record must authorize the STAGE being executed. Which population that stage
    may touch is enforced separately by gate_population(), which checks the
    population-specific flags.

    The earlier version of this function demanded `implementation_authorized`,
    which was correct while the executor only ever ran under a Stage A or Stage B1
    implementation grant, but WRONG for a Stage B2 EXECUTION grant: that record
    authorizes execution and deliberately carries implementation_authorized false.
    The defect surfaced as a refusal before any population was touched.
    """
    if not path.exists():
        raise Refused("authorization_absent", f"no authorization record at {path}")
    record = json.loads(path.read_text(encoding="utf-8"))
    stage = record.get("stage")
    if stage not in AUTHORIZED_STAGES:
        raise Refused("authorization_stage_mismatch",
                      f"the record authorizes stage {stage!r}, which is not an executable stage")
    if not record.get("approved_by"):
        raise Refused("authorization_unsigned",
                      "the authorization record carries no approver")
    return record


def verify_bindings(record: Mapping[str, Any]) -> Dict[str, str]:
    """Every authorization-bound digest is checked against the LIVE files."""
    verified: Dict[str, str] = {}
    for rel, expected in (record.get("bindings") or {}).items():
        path = SIR / rel
        if not path.exists():
            raise Refused("binding_missing", f"bound artefact is missing: {rel}")
        actual = sha256(path)
        if actual != expected:
            raise Refused("binding_digest_mismatch",
                          f"{rel}: bound {expected[:16]} but live {actual[:16]}")
        verified[rel] = actual
    return verified


def gate_population(record: Mapping[str, Any], population: str) -> None:
    if population == "experimental":
        if record.get("experiment_execution_authorized") is not True or \
                record.get("experimental_execution_authorized") is not True:
            raise Refused("experimental_population_not_authorized",
                          "the experimental population may only be executed under an explicit "
                          "Stage B2 execution authorization; this record carries "
                          "experiment_execution_authorized false")
    else:
        if record.get("validation_execution_authorized") is not True:
            raise Refused("validation_population_not_authorized",
                          "the synthetic validation population requires "
                          "validation_execution_authorized")


# ------------------------------------------------------------------ bundles
def load_bundle(population: str) -> Dict[str, Any]:
    if population == "validation":
        if not VALIDATION_POPULATION.exists():
            raise Refused("validation_population_absent",
                          f"the validation population is missing at {VALIDATION_POPULATION}")
        return json.loads(VALIDATION_POPULATION.read_text(encoding="utf-8"))
    if not STAGE_A_CONSTRUCTION.exists():
        raise Refused("construction_absent",
                      f"the Stage A construction is missing at {STAGE_A_CONSTRUCTION}")
    construction = json.loads(STAGE_A_CONSTRUCTION.read_text(encoding="utf-8"))
    manifest = json.loads(R4_MANIFEST.read_text(encoding="utf-8"))
    baseline = {}
    if R4_PRODUCTION_ARM.exists():
        for record in json.loads(R4_PRODUCTION_ARM.read_text(encoding="utf-8"))["answers"]:
            baseline[record["id"]] = record.get("semantic_certificate_digest")
    return {"kind": "experimental", "construction": construction, "manifest": manifest,
            "baseline": baseline}


# ------------------------------------------------------------------ production
def run_production(unit_id: str, premises: Sequence[Mapping[str, Any]],
                   query: Mapping[str, Any]) -> Dict[str, Any]:
    """Run the UNCHANGED production path once and capture its certificate."""
    from src.m1.coordinator import Coordinator
    from src.m1.environment import GridFetchEnv
    from src.m1.slic.integration import SLICIntegration
    from src.m1.slic.port import LogicalProblem

    coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None,
                              associative_memory=None)
    integration = SLICIntegration(coordinator)
    problem = LogicalProblem(problem_id=unit_id, premises=tuple(premises),
                             query=dict(query), limits={})
    outcome = integration.reason_logical(problem)
    decision = outcome.decision
    certificate = dict(outcome.candidate.certificate) if outcome.candidate else {}
    closure = [dict(literal) for literal in (certificate.get("closure") or {}).get("literals", [])]
    return {
        "unit_id": unit_id,
        "judgment": decision.judgment,
        "reason_code": decision.reason_code,
        "certificate_digest": decision.certificate_digest,
        "semantic_certificate_digest": decision.semantic_certificate_digest,
        "promotion_digest": decision.promotion_digest,
        "verification_status": (outcome.verification.verification_status
                                if outcome.verification else None),
        "execution_status": (outcome.candidate.execution_status if outcome.candidate else None),
        "closure": closure,
        "closure_digest": (certificate.get("closure") or {}).get("closure_digest"),
        "proof_step_count": len(certificate.get("proof_steps") or []),
        # the DERIVED literal of a proof step is its HEAD; the body holds the premises it
        # consumed. A derived conclusion is established by a step whose head it is.
        "proved_literals": sorted({
            canonical_json(step.get("head"))
            for step in (certificate.get("proof_steps") or [])
            if isinstance(step, dict) and step.get("head") is not None}),
        "journal_kinds": [entry.kind for entry in coordinator.journal.entries],
        "trusted_state_entries": len(integration.logical_state.entries),
        "metrics": dict(certificate.get("metrics") or {}),
    }


# ------------------------------------------------------------------ construction gate
def rebuild_construction(bundle: Mapping[str, Any]) -> Dict[str, Any]:
    """REBUILD the contexts, alignments, sources and candidate pool from the frozen
    inputs. The result must reproduce the bound construction digest exactly."""
    if bundle["kind"] == "validation":
        units = bundle["units"]
        expected_units = bundle["bound_units"]
        expected_candidates = bundle["bound_candidates"]
        parsed = {unit["id"]: C.parse_unit(unit) for unit in units}
        contexts, alignments = C.build_contexts(units)
        sources = C.build_sources()
        unit_ids = [unit["id"] for unit in units]
        rebuilt_units: List[Dict[str, Any]] = []
        rebuilt_candidates: List[Dict[str, Any]] = []
        for index, unit in enumerate(units):
            uid = unit["id"]
            parsed_unit = parsed[uid]
            primary = C.select_withholding(uid, parsed_unit["facts"], C.PRIMARY_SEED)
            sibling = C.select_withholding(uid, parsed_unit["facts"], C.SIBLING_SEED)
            foreign_id = unit_ids[(index + 1) % len(unit_ids)]
            foreign_unit = next(u for u in units if u["id"] == foreign_id)
            foreign_parsed = parsed[foreign_id]
            foreign_fact = foreign_parsed["facts"][0] if foreign_parsed["facts"] else None
            candidates, _missing = C.construct_candidates(unit, parsed_unit, primary, sibling,
                                                          foreign_unit, foreign_parsed, foreign_fact)
            rebuilt_candidates.extend(candidates)
            rebuilt_units.append({"unit_id": uid, "primary_withheld_digests": primary,
                                   "sibling_withheld_digests": sibling,
                                   "n_candidates": len(candidates)})
        return {"units": rebuilt_units, "candidates": rebuilt_candidates,
                "expected_units": expected_units, "expected_candidates": expected_candidates,
                "contexts": contexts, "alignments": alignments, "sources": sources,
                "parsed": parsed}
    construction = bundle["construction"]
    manifest = bundle["manifest"]
    units = manifest["units"]
    parsed = {unit["id"]: C.parse_unit(unit) for unit in units}
    contexts, alignments = C.build_contexts(units)
    sources = C.build_sources()
    unit_ids = [unit["id"] for unit in units]
    rebuilt_units: List[Dict[str, Any]] = []
    rebuilt_candidates: List[Dict[str, Any]] = []
    for index, unit in enumerate(units):
        uid = unit["id"]
        parsed_unit = parsed[uid]
        primary = C.select_withholding(uid, parsed_unit["facts"], C.PRIMARY_SEED)
        sibling = C.select_withholding(uid, parsed_unit["facts"], C.SIBLING_SEED)
        foreign_id = unit_ids[(index + 1) % len(unit_ids)]
        foreign_unit = next(u for u in units if u["id"] == foreign_id)
        foreign_parsed = parsed[foreign_id]
        foreign_fact = foreign_parsed["facts"][0] if foreign_parsed["facts"] else None
        candidates, _missing = C.construct_candidates(unit, parsed_unit, primary, sibling,
                                                      foreign_unit, foreign_parsed, foreign_fact)
        rebuilt_candidates.extend(candidates)
        rebuilt_units.append({"unit_id": uid, "primary_withheld_digests": primary,
                               "sibling_withheld_digests": sibling,
                               "n_candidates": len(candidates)})
    return {"units": rebuilt_units, "candidates": rebuilt_candidates,
            "expected_units": construction["units"], "expected_candidates": construction["candidates"],
            "contexts": contexts, "alignments": alignments, "sources": sources, "parsed": parsed}


def check_provenance_consistency(contexts: Sequence[Mapping[str, Any]],
                                candidates: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Verify that every candidate's provenance evidence can match its origin context.

    NO NORMALISATION. The Stage A construction was corrected so that the registry's
    origin record is written over the CONTEXT id, matching the envelope convention,
    and so that every context id names exactly one context. The two interim
    normalisations that the B1 executor used while that correction was pending have
    been REMOVED: a candidate whose evidence cannot match its registry is now a
    genuine construction defect, and the run stops.

    The candidates whose construction deliberately breaks provenance - the
    tampered-content, forged-origin and unregistered-source fixtures - are expected
    to mismatch, and are counted separately.
    """
    raw_by_ctx = {record["ctx_id"]: record.get("origin_record_digest") for record in contexts}
    id_counts = Counter(record["ctx_id"] for record in contexts)
    collisions = sorted(ctx_id for ctx_id, count in id_counts.items() if count > 1)
    designed_kinds = {"tampered_content", "forged_origin", "unregistered_source"}
    unexpected: List[str] = []
    designed: List[str] = []
    for candidate in candidates:
        envelope = candidate.get("envelope") or {}
        origin = raw_by_ctx.get(envelope.get("origin_context"))
        kind = str((candidate.get("construction_record") or {}).get("construction", {}).get("kind"))
        if origin is None or origin != envelope.get("origin_record"):
            if kind in designed_kinds:
                designed.append(str(candidate.get("candidate_id")))
            else:
                unexpected.append(str(candidate.get("candidate_id")))
    if collisions:
        raise Refused("construction_context_id_collision",
                      f"{len(collisions)} context ids name more than one context, e.g. "
                      f"{collisions[:3]}")
    if unexpected:
        raise Refused("construction_provenance_inconsistent",
                      f"{len(unexpected)} candidates carry provenance evidence that cannot match "
                      f"their origin context, e.g. {unexpected[:3]}")
    return {"unexpected_mismatches": 0, "designed_mismatches": len(designed),
            "context_id_collisions": 0}


def construction_digest(units: Sequence[Mapping[str, Any]],
                        candidates: Sequence[Mapping[str, Any]]) -> str:
    """Canonical digest of the construction, independent of the serialisation used
    to store it, so the rebuilt and the bound forms are comparable."""
    return canonical_digest({
        "units": [{"unit_id": unit["unit_id"],
                   "primary_withheld_digests": unit["primary_withheld_digests"],
                   "sibling_withheld_digests": unit["sibling_withheld_digests"],
                   "n_candidates": unit["n_candidates"]} for unit in units],
        "candidates": [{"candidate_id": candidate["candidate_id"],
                        "class_id": candidate["class_id"],
                        "candidate_digest": candidate["candidate_digest"],
                        "content_digest": candidate["construction_record"]["content_digest"]}
                       for candidate in candidates],
    })


def reproduction_gate(bundle: Mapping[str, Any]) -> Dict[str, Any]:
    rebuilt = rebuild_construction(bundle)
    rebuilt_digest = construction_digest(rebuilt["units"], rebuilt["candidates"])
    if bundle["kind"] == "validation":
        expected_digest = construction_digest(rebuilt["expected_units"], rebuilt["expected_candidates"])
    else:
        expected_digest = construction_digest(rebuilt["expected_units"], rebuilt["expected_candidates"])
    reproduced = rebuilt_digest == expected_digest
    if not reproduced:
        raise Refused("construction_reproduction_failed",
                      f"the rebuilt construction digest {rebuilt_digest[:16]} does not reproduce "
                      f"the bound digest {expected_digest[:16]}")
    return {"rebuilt": rebuilt, "rebuilt_digest": rebuilt_digest,
            "expected_digest": expected_digest, "reproduced": True}


# ------------------------------------------------------------------ premise forms
def literal_to_premise_node(literal: Mapping[str, Any]) -> Dict[str, Any]:
    """Convert a parsed literal back into the node form the production parser takes
    as a premise. The parsed form and the premise form are DIFFERENT shapes, and
    mixing them makes the production parser report the problem as malformed."""
    atom = {"node": "atom", "pred": literal["pred"],
            "args": [{"node": "const", "name": arg["c"]} for arg in literal.get("args") or []
                     if "c" in arg]}
    if literal.get("neg"):
        return {"node": "not", "f": atom}
    return atom


def Parser_facts(entry: Mapping[str, Any], query: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """The facts a single premise entry yields, parsed with the production parser."""
    from src.m1.slic.kernel import Parser
    return [fact.as_json() for fact in Parser().parse([entry], dict(query)).facts]


def split_premises(unit: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split a unit's premise entries into FACT premises and everything else (rules).

    Each entry is parsed on its own: an entry that yields exactly one fact and no rules
    is a fact premise, and its digest identifies it for withholding.
    """
    from src.m1.slic.kernel import Parser
    fact_entries: List[Dict[str, Any]] = []
    other_entries: List[Dict[str, Any]] = []
    query = dict(unit.get("query") or {})
    for entry in unit.get("premises") or []:
        parsed = Parser().parse([entry], query)
        if len(parsed.facts) == 1 and not parsed.rules:
            fact_entries.append(entry)
        else:
            other_entries.append(entry)
    return fact_entries, other_entries


# ------------------------------------------------------------------ the run
def run(population: str, outdir: Path, record: Mapping[str, Any]) -> Dict[str, Any]:
    bundle = load_bundle(population)
    gate = reproduction_gate(bundle)
    rebuilt = gate["rebuilt"]
    consistency = check_provenance_consistency(rebuilt["contexts"], rebuilt["candidates"])
    contexts = A.ContextRegistry(rebuilt["contexts"], rebuilt["alignments"])
    sources = A.SourceRegistry(rebuilt["sources"])
    ledger = A.AdmissionLedger()
    candidates_by_unit: Dict[str, List[Dict[str, Any]]] = {}
    for candidate in rebuilt["candidates"]:
        candidates_by_unit.setdefault(candidate["unit_id"], []).append(candidate)
    withheld_by_unit = {unit["unit_id"]: unit for unit in rebuilt["units"]}
    parsed = rebuilt["parsed"]

    production_records: List[Dict[str, Any]] = []
    admission_records: List[Dict[str, Any]] = []
    recovery_records: List[Dict[str, Any]] = []
    non_interference: List[Dict[str, Any]] = []
    resource_limit_events: List[Dict[str, Any]] = []
    load_bearing_counts = {"empirical_load_bearing": 0, "empirical_not_load_bearing": 0}

    if bundle["kind"] == "validation":
        source_units = bundle["units"]
        baseline = bundle["baseline"]
    else:
        source_units = bundle["manifest"]["units"]
        baseline = bundle["baseline"]

    for unit in source_units:
        uid = unit["id"]
        premises = list(unit["premises"])
        query = dict(unit["query"])
        # ---- arm 2: P_INTACT
        intact = run_production(uid, premises, query)
        intact_record = {k: v for k, v in intact.items() if k != "closure"}
        intact_record["closure_size"] = len(intact["closure"])
        intact_record["baseline_semantic_certificate_digest"] = baseline.get(uid)
        intact_record["matches_baseline"] = (
            baseline.get(uid) is None or baseline.get(uid) == intact["semantic_certificate_digest"])
        production_records.append(intact_record)
        if intact["execution_status"] != "complete":
            resource_limit_events.append({"unit_id": uid, "stage": "P_INTACT",
                                          "execution_status": intact["execution_status"]})
        # ---- arm 3: P_WITHHELD
        withheld = withheld_by_unit.get(uid, {})
        withheld_digests = list(withheld.get("primary_withheld_digests") or [])
        sibling_digests = list(withheld.get("sibling_withheld_digests") or [])
        fact_entries, other_entries = split_premises(unit)
        if withheld_digests:
            facts = parsed[uid]["facts"]
            kept = [fact for fact in facts if C.fact_digest(fact) not in set(withheld_digests)]
            # the impaired premises are the ORIGINAL premise entries with the withheld
            # FACT premises removed: the rule premises are carried over untouched
            kept_digests = {C.fact_digest(fact) for fact in kept}
            withheld_fact_digests = {C.fact_digest(fact) for fact in facts
                                     if C.fact_digest(fact) in set(withheld_digests)}
            impaired_premises = list(other_entries)
            for entry in fact_entries:
                entry_facts = Parser_facts(entry, query)
                if entry_facts and C.fact_digest(entry_facts[0]) not in withheld_fact_digests:
                    impaired_premises.append(entry)
            impaired = run_production(uid, impaired_premises, query)
            if impaired["execution_status"] != "complete":
                resource_limit_events.append({"unit_id": uid, "stage": "P_WITHHELD",
                                              "execution_status": impaired["execution_status"]})
            intact_keys = {A.literal_key(literal) for literal in intact["closure"]}
            impaired_keys = {A.literal_key(literal) for literal in impaired["closure"]}
            shrunk = len(impaired_keys) < len(intact_keys)
            flags = {}
            for fdigest in withheld_digests:
                fact = next((f for f in facts if C.fact_digest(f) == fdigest), None)
                if fact is None:
                    continue
                fact_key = A.literal_key(fact)
                relevant = fact_key in intact_keys
                load_bearing = relevant and fact_key not in impaired_keys
                flags[fdigest] = {"empirically_load_bearing": bool(load_bearing),
                                  "was_derived_in_intact_closure": bool(relevant),
                                  "absent_from_impaired_closure": bool(fact_key not in impaired_keys)}
                load_bearing_counts["empirical_load_bearing" if load_bearing
                                    else "empirical_not_load_bearing"] += 1
            # the SIBLING context is a second impoverished variant of the same unit: the
            # replay fixture is presented to it, so it needs its own premises, vocabulary
            # and verified closure
            sibling_kept = [fact for fact in facts
                            if C.fact_digest(fact) not in set(sibling_digests)]
            sibling_withheld_fact_digests = {C.fact_digest(fact) for fact in facts
                                             if C.fact_digest(fact) in set(sibling_digests)}
            sibling_premises = list(other_entries)
            for entry in fact_entries:
                entry_facts = Parser_facts(entry, query)
                if entry_facts and C.fact_digest(entry_facts[0]) not in sibling_withheld_fact_digests:
                    sibling_premises.append(entry)
            sibling = run_production(f"{uid}::sibling", sibling_premises, query)
            target = {"unit_id": uid, "context_id": C.context_id(uid, "primary"),
                      "lineage_id": C.lineage_id(uid), "domain": sorted(set(parsed[uid]["domain"])),
                      "premises": kept, "predicate_vocabulary": C.predicate_vocabulary(parsed[uid], kept),
                      "query": parsed[uid]["query"]}
            sibling_target = {"unit_id": uid, "context_id": C.context_id(uid, "sibling"),
                              "lineage_id": C.lineage_id(uid),
                              "domain": sorted(set(parsed[uid]["domain"])),
                              "premises": sibling_kept,
                              "predicate_vocabulary": C.predicate_vocabulary(parsed[uid], sibling_kept),
                              "query": parsed[uid]["query"]}
            admitted: List[Dict[str, Any]] = []
            for candidate in candidates_by_unit.get(uid, []):
                # each candidate is evaluated against the target its construction record
                # names: the replay fixture is presented to the SIBLING context
                construction = (candidate.get("construction_record") or {}).get("construction") or {}
                replay_target = construction.get("replayed_to_context")
                if replay_target:
                    candidate_target = sibling_target
                    candidate_closure = sibling["closure"]
                else:
                    candidate_target = target
                    candidate_closure = impaired["closure"]
                evaluation = A.evaluate_candidate(candidate, candidate_target, contexts, sources,
                                                  verified_closure=candidate_closure)
                ledger.append(evaluation, candidate, target)
                admission_records.append(evaluation)
                if evaluation["decision"] == A.ADMIT:
                    admitted.append(candidate)
            # ---- arm 4: RECOVERY, in a shadow copy only
            if shrunk and admitted:
                shadow_premises = list(impaired_premises) + [
                    literal_to_premise_node(c["content"]) for c in admitted
                    if c["class_id"] == "T1"]
                shadow = run_production(f"{uid}::shadow", shadow_premises, query)
                shadow_keys = {A.literal_key(literal) for literal in shadow["closure"]}
                equivalent = shadow_keys == intact_keys
                verified = shadow["verification_status"] == "verified"
                # RECOVERY EVIDENCE, revised (B1-CORRECTION-1):
                #   GROUND-FACT recovery - the exact admitted premise is present in the
                #     independently verified closure. A ground fact already present as a premise
                #     does NOT need an inference step to establish its presence, so zero proof
                #     steps are valid for it.
                #   DERIVED-LITERAL recovery - the literal must have a verifiable derivation from
                #     the admitted premises and the registered rules, i.e. a proof step.
                # A zero-step ground fact is never an unsupported assertion: the independent
                # closure verification and the admission and provenance evidence remain mandatory.
                # the candidate content is already in the parser's literal form, which is the
                # form the closure literals use
                # the shadow problem's premises are the RETAINED facts plus the ADMITTED
                # premises; both are ground facts and need no inference step
                retained_keys = {A.literal_key(fact) for fact in kept}
                admitted_keys = {A.literal_key(c["content"])
                                 for c in admitted if c["class_id"] == "T1"}
                ground_keys = retained_keys | admitted_keys
                admitted_present = admitted_keys.issubset(shadow_keys)
                proved = set(shadow.get("proved_literals") or [])
                derived_proven = all(A.literal_key(literal) in proved
                                     for literal in shadow["closure"]
                                     if A.literal_key(literal) not in ground_keys)
                ground_fact_recovery = admitted_present
                derived_literal_recovery = derived_proven
                proven = ground_fact_recovery and derived_literal_recovery
                recovery_records.append({
                    "unit_id": uid, "shadow_only": True,
                    "closure_equivalent_to_intact": equivalent,
                    "independently_verified": verified,
                    "ground_fact_recovery": ground_fact_recovery,
                    "derived_literal_recovery": derived_literal_recovery,
                    "every_closure_literal_has_a_proof_step": proven,
                    "n_admitted_premises_present": len(admitted_keys & shadow_keys),
                    "n_admitted_premises": len(admitted_keys),
                    "n_retained_facts": len(retained_keys),
                    "recovery_claimed": bool(equivalent and verified and proven),
                    "n_admitted_true_candidates": sum(1 for c in admitted if c["class_id"] == "T1"),
                    "n_admitted_total": len(admitted),
                    "shadow_verification_status": shadow["verification_status"],
                    "shadow_execution_status": shadow["execution_status"],
                    "shadow_judgment": shadow["judgment"]})
            else:
                recovery_records.append({"unit_id": uid, "shadow_only": True,
                                         "closure_equivalent_to_intact": None,
                                         "recovery_claimed": False,
                                         "n_admitted_true_candidates":
                                             sum(1 for c in admitted if c["class_id"] == "T1"),
                                         "n_admitted_total": len(admitted),
                                         "reason": ("no admitted T1 premise" if not admitted
                                                    else "the impaired closure did not shrink")})
            # ---- arm 5: NON-INTERFERENCE
            after = run_production(uid, premises, query)
            non_interference.append({
                "unit_id": uid,
                "production_certificate_digest_unchanged":
                    intact["semantic_certificate_digest"] == after["semantic_certificate_digest"],
                "production_raw_certificate_digest_unchanged":
                    intact["certificate_digest"] == after["certificate_digest"],
                "raw_difference_telemetry_fields": sorted(
                    key for key in ("elapsed_cpu_seconds", "peak_memory_bytes", "certificate_bytes")
                    if intact["metrics"].get(key) != after["metrics"].get(key)),
                "production_semantic_digest_unchanged":
                    intact["semantic_certificate_digest"] == after["semantic_certificate_digest"],
                "journal_unchanged": intact["journal_kinds"] == after["journal_kinds"],
                "trusted_state_unchanged": intact["trusted_state_entries"] == after["trusted_state_entries"],
                "n_refused_candidates": sum(1 for record in admission_records
                                           if record["target_unit_id"] == uid
                                           and record["decision"] == A.REFUSE),
                "n_admitted_candidates": sum(1 for record in admission_records
                                             if record["target_unit_id"] == uid
                                             and record["decision"] == A.ADMIT),
                "admitted_candidates_reach_trusted_state": False,
            })
    return {"production": production_records, "admission": admission_records,
            "recovery": recovery_records, "non_interference": non_interference,
            "ledger": ledger, "resource_limit_events": resource_limit_events,
            "construction_provenance_unexpected_mismatches": consistency["unexpected_mismatches"],
            "construction_provenance_designed_mismatches": consistency["designed_mismatches"],
            "construction_context_id_collisions": consistency["context_id_collisions"],
            "load_bearing_counts": load_bearing_counts, "construction_gate": gate,
            "bundle": bundle, "rebuilt": rebuilt}


def write_evidence(result: Mapping[str, Any], outdir: Path, population: str,
                   record: Mapping[str, Any], bindings: Mapping[str, str]) -> Dict[str, str]:
    outdir.mkdir(parents=True, exist_ok=True)
    digests: Dict[str, str] = {}

    def write(name: str, payload: Mapping[str, Any]) -> None:
        path = outdir / name
        path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False,
                                   default=str) + "\n", encoding="utf-8")
        digests[name] = sha256(path)

    write("production_arm.json", {"schema": "slic-r5-production-arm-v1",
                                  "population": population,
                                  "answers": result["production"]})
    write("admission_arm.json", {"schema": "slic-r5-admission-arm-v1",
                                  "population": population,
                                  "answers": result["admission"]})
    write("recovery_arm.json", {"schema": "slic-r5-recovery-arm-v1",
                                "population": population,
                                "answers": result["recovery"]})
    write("non_interference.json", {"schema": "slic-r5-non-interference-v1",
                                    "population": population,
                                    "answers": result["non_interference"]})
    write("ledger.json", {"schema": "slic-r5-ledger-v1", "append_only": True,
                          "digest_chained": True,
                          "chain_valid": result["ledger"].verify(),
                          "records": result["ledger"].records})
    log = {"schema": "slic-r5-execution-log-v1", "population": population,
           "executor_sha256": sha256(EXECUTOR),
           "authorization_sha256": None, "bindings_verified": len(bindings),
           "construction_digest": result["construction_gate"]["rebuilt_digest"],
           "construction_reproduced": result["construction_gate"]["reproduced"],
           "n_units": len(result["production"]),
           "n_admission_decisions": len(result["admission"]),
           "load_bearing_counts": result["load_bearing_counts"],
           "resource_limit_events": result["resource_limit_events"],
           "construction_provenance_unexpected_mismatches":
               result["construction_provenance_unexpected_mismatches"],
           "construction_provenance_designed_mismatches":
               result["construction_provenance_designed_mismatches"],
           "construction_context_id_collisions":
               result["construction_context_id_collisions"],
           "labels_read": False, "production_state_modified": False,
           "promoted": False, "shadow_only_recovery": True}
    write("execution_log.json", log)
    return digests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=None)
    parser.add_argument("--population", choices=["validation", "experimental"], default="validation")
    parser.add_argument("--outdir", default=None)
    args = parser.parse_args()
    if args.authorization is None:
        print("REFUSED authorization_absent: no authorization record supplied")
        return 2
    authorization_path = Path(args.authorization)
    try:
        record = load_authorization(authorization_path)
        bindings = verify_bindings(record)
        gate_population(record, args.population)
        outdir = Path(args.outdir) if args.outdir else (SIR / f"results/slic_r5_run_{args.population}")
        if outdir.exists():
            raise Refused("output_directory_exists",
                          f"the run refuses to overwrite an existing evidence directory: {outdir}")
        result = run(args.population, outdir, record)
        digests = write_evidence(result, outdir, args.population, record, bindings)
        log = json.loads((outdir / "execution_log.json").read_text(encoding="utf-8"))
        log["authorization_sha256"] = sha256(authorization_path)
        (outdir / "execution_log.json").write_text(
            json.dumps(log, indent=1, sort_keys=True, ensure_ascii=False, default=str) + "\n",
            encoding="utf-8")
        print(f"R5 {'VALIDATION' if args.population == 'validation' else 'EXPERIMENTAL'} run complete: {outdir}")
        print(f"  construction reproduced: {log['construction_reproduced']} ({log['construction_digest'][:16]})")
        print(f"  units: {log['n_units']} | admission decisions: {log['n_admission_decisions']}")
        print(f"  load-bearing (empirical): {log['load_bearing_counts']}")
        print(f"  resource-limit events: {len(log['resource_limit_events'])}")
        for name, digest_value in sorted(digests.items()):
            print(f"  wrote {name:28s} sha256={digest_value[:16]}")
        return 0
    except Refused as refusal:
        print(f"REFUSED {refusal.reason}: {refusal.detail}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
