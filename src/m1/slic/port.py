"""S4 integration ports and records (slic-s4-contract-v1).

These types define the boundary between the coordinator-owned integration layer
and the SLIC kernel/checker. Nothing here imports the kernel or the checker, so
the integration stays decoupled from inference internals.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

JUDGMENTS: Tuple[str, ...] = ("True", "False", "Uncertain", "Conflict")
EXECUTION_STATES: Tuple[str, ...] = ("complete", "unsupported", "malformed",
                                     "resource_limit", "execution_failure")
FORBIDDEN_PROBLEM_KEYS: Tuple[str, ...] = ("label", "labels", "answer", "QDep", "depth")


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def certificate_digest(certificate: Mapping[str, Any]) -> str:
    return digest(certificate)


def semantic_certificate_view(certificate: Mapping[str, Any]) -> Dict[str, Any]:
    """Telemetry-normalized view of a certificate.

    Two fields are environment-dependent: CPU time and peak memory. They are
    replaced by None and the self-referential byte count is recomputed, so the
    remaining bytes are identical across runs of the same logical problem. The
    S1 kernel exposes the same normalization; a cross-check test asserts the
    two agree so this copy cannot drift silently.
    """
    view = json.loads(canonical(certificate))
    metrics = view.get("metrics", {})
    metrics["elapsed_cpu_seconds"] = None
    metrics["peak_memory_bytes"] = None
    size = 0
    for _ in range(8):
        metrics["certificate_bytes"] = size
        actual = len(canonical(view).encode("utf-8"))
        if actual == size:
            break
        size = actual
    metrics["certificate_bytes"] = size
    return view


def semantic_certificate_digest(certificate: Mapping[str, Any]) -> str:
    return digest(semantic_certificate_view(certificate))


def scan_forbidden(value: Any, path: str = "problem") -> List[str]:
    """Every forbidden label-bearing key anywhere in a problem payload."""
    found: List[str] = []
    if isinstance(value, Mapping):
        for key, child in value.items():
            if key in FORBIDDEN_PROBLEM_KEYS:
                found.append(f"{path}.{key}")
            found.extend(scan_forbidden(child, f"{path}.{key}"))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            found.extend(scan_forbidden(child, f"{path}[{index}]"))
    return found


@dataclass(frozen=True)
class LogicalProblem:
    """A label-free logical problem submitted by the coordinator."""
    problem_id: str
    premises: Tuple[Mapping[str, Any], ...]
    query: Mapping[str, Any]
    limits: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def submitted_digest(self) -> str:
        """Digest of the RAW submitted problem (premises + query + limits)."""
        return digest({"premises": list(self.premises), "query": dict(self.query),
                       "limits": dict(self.limits)})

    def forbidden_fields(self) -> List[str]:
        return scan_forbidden({"premises": list(self.premises), "query": dict(self.query),
                               "metadata": dict(self.metadata)})


@dataclass(frozen=True)
class KernelCandidate:
    """What the kernel produced. NEVER a trusted result on its own."""
    judgment: Optional[str]
    execution_status: str
    verification_status: str
    certificate: Mapping[str, Any]
    metrics: Mapping[str, Any] = field(default_factory=dict)

    @property
    def certificate_digest(self) -> str:
        return certificate_digest(self.certificate)

    @property
    def semantic_certificate_digest(self) -> str:
        """Telemetry-independent digest: identical across repeated runs."""
        return semantic_certificate_digest(self.certificate)

    @property
    def semantic_problem_digest(self) -> Optional[str]:
        problem = self.certificate.get("problem") if isinstance(self.certificate, Mapping) else None
        if isinstance(problem, Mapping):
            value = problem.get("problem_digest")
            return value if isinstance(value, str) else None
        return None


@dataclass(frozen=True)
class VerificationReport:
    """The independent checker's verdict on one exact certificate."""
    verification_status: str
    reason: str
    certificate_digest: str
    problem_digest: Optional[str]
    checker_version: str
    counters: Mapping[str, Any] = field(default_factory=dict)
    semantic_certificate_digest: Optional[str] = None

    def verification_digest(self) -> str:
        """Digest of the SEMANTIC verification content.

        The raw certificate digest varies with CPU/memory telemetry, so it is
        not part of this digest; the semantic certificate digest is. The raw
        digest is still checked separately, binding the report to the exact
        bytes the checker examined.
        """
        return digest({"verification_status": self.verification_status, "reason": self.reason,
                       "semantic_certificate_digest": self.semantic_certificate_digest,
                       "problem_digest": self.problem_digest,
                       "checker_version": self.checker_version,
                       "counters": dict(self.counters)})


@dataclass(frozen=True)
class PromotionDecision:
    """The TrustGate's verdict. `promoted=False` NEVER carries a judgment."""
    promoted: bool
    reason_code: str
    judgment: Optional[str]
    problem_id: str
    submitted_problem_digest: str
    semantic_problem_digest: Optional[str]
    certificate_digest: Optional[str]
    verification_digest: Optional[str]
    promotion_digest: Optional[str]
    candidate_judgment: Optional[str] = None
    semantic_certificate_digest: Optional[str] = None
    detail: str = ""


@dataclass(frozen=True)
class LogicalOutcome:
    """What the coordinator receives after one logical submission."""
    problem_id: str
    decision: PromotionDecision
    candidate: Optional[KernelCandidate]
    verification: Optional[VerificationReport]

    @property
    def promoted(self) -> bool:
        return self.decision.promoted

    @property
    def judgment(self) -> Optional[str]:
        return self.decision.judgment

    def as_dict(self) -> Dict[str, Any]:
        return {"problem_id": self.problem_id, "promoted": self.promoted,
                "judgment": self.judgment, "reason_code": self.decision.reason_code,
                "submitted_problem_digest": self.decision.submitted_problem_digest,
                "semantic_problem_digest": self.decision.semantic_problem_digest,
                "certificate_digest": self.decision.certificate_digest,
                "verification_digest": self.decision.verification_digest,
                "promotion_digest": self.decision.promotion_digest,
                "candidate_judgment": self.decision.candidate_judgment,
                "detail": self.decision.detail}


class LogicalInferencePort:
    """Structural contract for an inference component (the S1 kernel satisfies it)."""
    def evaluate(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any],
                 limits: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
        raise NotImplementedError


class LogicalVerifierPort:
    """Structural contract for an independent certificate verifier."""
    def verify(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any],
               certificate: Mapping[str, Any],
               limits: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
        raise NotImplementedError


class LogicalPromoterPort:
    """Structural contract for the trust gate."""
    def promote(self, candidate: KernelCandidate, report: Optional[VerificationReport],
                problem: LogicalProblem) -> PromotionDecision:
        raise NotImplementedError
