"""S4 coordinator bridge: submit a logical problem, verify, promote, journal.

The bridge composes an existing coordinator. It READS the coordinator's journal
and state through their public APIs and APPENDS new journal kinds; it never
edits the pinned coordinator, state, journal, ports, environment, planner or
experiment modules.

The kernel proposes. The independent checker verifies. Only the TrustGate
promotes. A refused verification is journalled and creates no trusted result.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Mapping, Optional, Sequence

from .logical_state import LogicalCognitiveState
from .port import (KernelCandidate, LogicalInferencePort, LogicalProblem,
                   LogicalPromoterPort, LogicalVerifierPort, LogicalOutcome,
                   VerificationReport, certificate_digest, digest)

JOURNAL_SUBMITTED = "logical_problem_submitted"
JOURNAL_CANDIDATE = "logical_candidate_produced"
JOURNAL_VERIFICATION = "logical_verification_recorded"
JOURNAL_PROMOTED = "logical_result_promoted"
JOURNAL_REFUSED = "logical_promotion_refused"


class LogicalCoordinatorBridge:
    """Coordinator-owned orchestration of one logical submission."""

    def __init__(self, coordinator: Any, inference: LogicalInferencePort,
                 verifier: LogicalVerifierPort, promoter: LogicalPromoterPort,
                 kernel_version: str = "slic-s0-v1", s0_digest: str = "",
                 verifier_limits: Optional[Mapping[str, Any]] = None):
        self.coordinator = coordinator
        self.inference = inference
        self.verifier = verifier
        self.promoter = promoter
        self.kernel_version = kernel_version
        self.s0_digest = s0_digest
        self.verifier_limits = dict(verifier_limits or {})
        self._state_version = 0

    # ------------------------------------------------------------------ state
    @property
    def journal(self) -> Any:
        return self.coordinator.journal

    @property
    def logical_state(self) -> LogicalCognitiveState:
        """Trusted logical state, always rebuilt from the authoritative journal."""
        return LogicalCognitiveState.from_journal(self.journal)

    # ------------------------------------------------------------- lifecycle
    def reason_logical(self, problem: LogicalProblem) -> LogicalOutcome:
        started = time.process_time()
        submitted_digest = problem.submitted_digest()

        forbidden = problem.forbidden_fields()
        if forbidden:
            self._journal(JOURNAL_REFUSED, problem_id=problem.problem_id,
                          reason_code="forbidden_problem_field", judgment=None,
                          submitted_problem_digest=submitted_digest,
                          forbidden_fields=forbidden,
                          candidate_judgment=None)
            return LogicalOutcome(
                problem.problem_id,
                self._refusal_decision(problem, submitted_digest, "forbidden_problem_field",
                                       f"forbidden fields: {forbidden}"), None, None)

        self._journal(JOURNAL_SUBMITTED, problem_id=problem.problem_id,
                      submitted_problem_digest=submitted_digest,
                      kernel_version=self.kernel_version, s0_digest=self.s0_digest,
                      limits_digest=digest(dict(problem.limits)),
                      n_premises=len(problem.premises))

        raw = self.inference.evaluate(list(problem.premises), dict(problem.query),
                                      dict(problem.limits) or None)
        certificate = raw.get("certificate") if isinstance(raw, Mapping) else None
        if not isinstance(certificate, Mapping):
            certificate = raw if isinstance(raw, Mapping) else {}
        candidate = KernelCandidate(
            judgment=certificate.get("judgment"),
            execution_status=str(certificate.get("execution_status", "execution_failure")),
            verification_status=str(certificate.get("verification_status", "unverified")),
            certificate=dict(certificate),
            metrics=dict(certificate.get("metrics", {}) if isinstance(certificate, Mapping) else {}))

        self._journal(JOURNAL_CANDIDATE, problem_id=problem.problem_id,
                      judgment=candidate.judgment,
                      certificate_digest=candidate.certificate_digest,
                      execution_status=candidate.execution_status,
                      verification_status=candidate.verification_status,
                      metrics=certificate.get("metrics", {}) if isinstance(certificate, Mapping) else {})

        report: Optional[VerificationReport] = None
        verifier_error = ""
        try:
            raw_report = self.verifier.verify(list(problem.premises), dict(problem.query),
                                               dict(candidate.certificate),
                                               dict(self.verifier_limits) or None)
            report = self._adapt_report(raw_report, candidate)
        except Exception as exc:  # a failing verifier must never promote
            verifier_error = f"{type(exc).__name__}: {exc}"
            report = VerificationReport(verification_status="rejected",
                                        reason=f"verifier_error:{verifier_error}",
                                        certificate_digest=candidate.certificate_digest,
                                        problem_digest=candidate.semantic_problem_digest,
                                        checker_version=type(self.verifier).__name__,
                                        counters={},
                                        semantic_certificate_digest=candidate.semantic_certificate_digest)

        self._journal(JOURNAL_VERIFICATION, problem_id=problem.problem_id,
                      certificate_digest=report.certificate_digest,
                      verification_status=report.verification_status,
                      verification_digest=report.verification_digest(),
                      checker_version=report.checker_version, reason=report.reason,
                      counters=dict(report.counters))

        decision = self.promoter.promote(candidate, report, problem)

        if decision.promoted:
            self._state_version += 1
            self._journal(JOURNAL_PROMOTED, problem_id=problem.problem_id,
                          judgment=decision.judgment,
                          submitted_problem_digest=decision.submitted_problem_digest,
                          semantic_problem_digest=decision.semantic_problem_digest,
                          certificate_digest=decision.certificate_digest,
                          semantic_certificate_digest=decision.semantic_certificate_digest,
                          verification_digest=decision.verification_digest,
                          promotion_digest=decision.promotion_digest,
                          state_version=self._state_version,
                          elapsed_cpu_seconds=time.process_time() - started)
        else:
            self._journal(JOURNAL_REFUSED, problem_id=problem.problem_id,
                          reason_code=decision.reason_code, judgment=None,
                          submitted_problem_digest=decision.submitted_problem_digest,
                          semantic_problem_digest=decision.semantic_problem_digest,
                          certificate_digest=decision.certificate_digest,
                          verification_digest=decision.verification_digest,
                          candidate_judgment=decision.candidate_judgment,
                          detail=decision.detail,
                          elapsed_cpu_seconds=time.process_time() - started)
        return LogicalOutcome(problem.problem_id, decision, candidate, report)

    # --------------------------------------------------------------- helpers
    def _adapt_report(self, raw: Any, candidate: KernelCandidate) -> VerificationReport:
        """Normalize a verifier report and bind it to this exact certificate."""
        if not isinstance(raw, Mapping):
            return VerificationReport(verification_status="rejected",
                                      reason="verification_report_not_a_mapping",
                                      certificate_digest=candidate.certificate_digest,
                                      problem_digest=None, checker_version="unknown", counters={})
        status = str(raw.get("verification_status", "rejected"))
        reason = str(raw.get("reason", ""))
        counters = {k: v for k, v in raw.items()
                    if k.startswith("checker_") or k in {"checker_ground_rules_examined",
                                                          "checker_closure_iterations"}}
        report_certificate_digest = str(raw.get("certificate_digest", ""))
        problem_digest = raw.get("problem_digest")
        if not isinstance(problem_digest, str) or not problem_digest:
            # The independent checker binds the certificate to the problem by
            # RECOMPUTING the semantic problem from the submitted premises. The
            # recomputed digest is the certificate's own problem digest.
            problem_digest = candidate.semantic_problem_digest if status == "verified" else None
        checker_version = str(raw.get("checker_version") or type(self.verifier).__name__)
        return VerificationReport(verification_status=status, reason=reason,
                                  certificate_digest=report_certificate_digest,
                                  problem_digest=problem_digest,
                                  checker_version=checker_version,
                                  counters=counters,
                                  semantic_certificate_digest=candidate.semantic_certificate_digest)

    def _refusal_decision(self, problem: LogicalProblem, submitted_digest: str,
                           code: str, detail: str):
        from .port import PromotionDecision
        return PromotionDecision(promoted=False, reason_code=code, judgment=None,
                                 problem_id=problem.problem_id,
                                 submitted_problem_digest=submitted_digest,
                                 semantic_problem_digest=None, certificate_digest=None,
                                 verification_digest=None, promotion_digest=None,
                                 candidate_judgment=None, detail=detail)

    def _journal(self, kind: str, **payload: Any) -> None:
        # ExecutionJournal.append(actor, kind, **payload): the actor is the
        # first positional argument and must NOT also appear in the payload.
        self.journal.append("coordinator", kind, **payload)
