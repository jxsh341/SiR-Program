"""S4 facade: one object that wires kernel, checker, trust gate and bridge.

This is the only S4 module that knows about both the inference component and
the verifier. It imports them lazily so that importing the integration package
never pulls inference machinery into an unrelated consumer.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from .bridge import LogicalCoordinatorBridge
from .port import LogicalOutcome, LogicalProblem
from .promoter import TrustGate

S0_DIGEST = "9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364"


class SLICIntegration:
    """Coordinator-facing facade over the native kernel and its verifier."""

    def __init__(self, coordinator: Any, inference: Optional[Any] = None,
                 verifier: Optional[Any] = None, promoter: Optional[Any] = None,
                 kernel_version: str = "slic-s0-v1", s0_digest: str = S0_DIGEST,
                 verifier_limits: Optional[Mapping[str, Any]] = None):
        if inference is None:
            from .kernel import NativeProofKernel
            inference = NativeProofKernel()
        if verifier is None:
            from .checker import IndependentCertificateChecker
            verifier = IndependentCertificateChecker()
        if promoter is None:
            promoter = TrustGate()
        self.bridge = LogicalCoordinatorBridge(
            coordinator=coordinator, inference=inference, verifier=verifier,
            promoter=promoter, kernel_version=kernel_version, s0_digest=s0_digest,
            verifier_limits=verifier_limits)

    def reason_logical(self, problem: LogicalProblem) -> LogicalOutcome:
        return self.bridge.reason_logical(problem)

    @property
    def logical_state(self):
        return self.bridge.logical_state

    @property
    def journal(self):
        return self.bridge.journal
