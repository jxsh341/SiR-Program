"""S4 TrustGate: the only component allowed to promote a candidate into state.

Fail-closed by construction. Every requirement is checked explicitly; any
failure produces a refusal whose `judgment` is None. A refusal is never
Uncertain, never False, and never a silent downgrade.
"""
from __future__ import annotations

from typing import Optional

from .port import (JUDGMENTS, KernelCandidate, LogicalProblem, PromotionDecision,
                   VerificationReport, certificate_digest, digest)


class TrustGate:
    """Promotion policy: verified certificates only, never anything else."""

    def __init__(self, allowed_judgments=JUDGMENTS, expected_certificate_schema: str = "slic-certificate-v1"):
        self.allowed_judgments = tuple(allowed_judgments)
        self.expected_certificate_schema = expected_certificate_schema

    def promote(self, candidate: KernelCandidate, report: Optional[VerificationReport],
                problem: LogicalProblem) -> PromotionDecision:
        submitted = problem.submitted_digest()

        def refuse(code: str, detail: str) -> PromotionDecision:
            return PromotionDecision(
                promoted=False, reason_code=code, judgment=None, problem_id=problem.problem_id,
                submitted_problem_digest=submitted,
                semantic_problem_digest=candidate.semantic_problem_digest,
                certificate_digest=candidate.certificate_digest,
                verification_digest=report.verification_digest() if report is not None else None,
                promotion_digest=None, candidate_judgment=candidate.judgment, detail=detail,
                semantic_certificate_digest=candidate.semantic_certificate_digest)

        if candidate is None:
            return refuse("missing_candidate", "no kernel candidate was produced")
        if report is None:
            return refuse("missing_verification_report", "no independent verification report exists")

        # 1. The kernel must have completed and must NOT have self-certified.
        if candidate.execution_status != "complete":
            return refuse("kernel_incomplete",
                          f"kernel execution_status={candidate.execution_status!r}")
        if candidate.verification_status != "unverified":
            return refuse("candidate_not_unverified",
                          f"candidate verification_status={candidate.verification_status!r}; "
                          "a kernel must never present a self-certified result")

        # 2. The certificate must be the expected schema and internally complete.
        certificate = candidate.certificate
        if not isinstance(certificate, dict):
            return refuse("certificate_not_a_mapping", type(certificate).__name__)
        if certificate.get("schema") != self.expected_certificate_schema:
            return refuse("certificate_schema_mismatch", str(certificate.get("schema")))
        if certificate.get("execution_status") != "complete":
            return refuse("certificate_incomplete", str(certificate.get("execution_status")))

        # 3. The independent verification must have PASSED.
        if report.verification_status != "verified":
            return refuse("verification_not_verified",
                          f"verification_status={report.verification_status!r}: {report.reason}")

        # 4. The report must be about THIS exact certificate.
        actual_certificate_digest = certificate_digest(certificate)
        if report.certificate_digest != actual_certificate_digest:
            return refuse("certificate_digest_mismatch",
                          f"report={report.certificate_digest} actual={actual_certificate_digest}")

        # 4b. The report must be about this certificate's SEMANTIC content.
        semantic_certificate = candidate.semantic_certificate_digest
        if report.semantic_certificate_digest is not None and \
                report.semantic_certificate_digest != semantic_certificate:
            return refuse("semantic_certificate_digest_mismatch",
                          f"report={report.semantic_certificate_digest} "
                          f"actual={semantic_certificate}")

        # 5. The report must be about THIS exact semantic problem.
        semantic = candidate.semantic_problem_digest
        if semantic is None:
            return refuse("certificate_problem_digest_missing",
                          "certificate carries no problem digest")
        if report.problem_digest != semantic:
            return refuse("problem_digest_mismatch",
                          f"report={report.problem_digest} certificate={semantic}")

        # 6. The judgment must be in the fixed enum, in BOTH records, and equal.
        if candidate.judgment not in self.allowed_judgments:
            return refuse("judgment_not_in_enum", repr(candidate.judgment))
        if certificate.get("judgment") != candidate.judgment:
            return refuse("certificate_judgment_mismatch",
                          f"certificate={certificate.get('judgment')!r} candidate={candidate.judgment!r}")
        if not report.checker_version:
            return refuse("checker_version_missing", "verification report names no checker version")

        verification_digest = report.verification_digest()
        promotion = digest({"problem_id": problem.problem_id, "submitted_problem_digest": submitted,
                            "semantic_problem_digest": semantic,
                            "judgment": candidate.judgment,
                            "semantic_certificate_digest": semantic_certificate,
                            "verification_digest": verification_digest})
        return PromotionDecision(
            promoted=True, reason_code="verified_and_promoted", judgment=candidate.judgment,
            problem_id=problem.problem_id, submitted_problem_digest=submitted,
            semantic_problem_digest=semantic, certificate_digest=actual_certificate_digest,
            verification_digest=verification_digest, promotion_digest=promotion,
            candidate_judgment=candidate.judgment, detail="independent verification passed",
            semantic_certificate_digest=semantic_certificate)
