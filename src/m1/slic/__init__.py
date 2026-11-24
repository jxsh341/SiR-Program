"""SLIC S1: native symbolic inference and independent certificate verification.

The kernel performs inference. The checker is a separate post-hoc component and
MUST NOT be called by the kernel to choose an answer.
"""
from .kernel import NativeProofKernel
from .checker import IndependentCertificateChecker

__all__ = ["NativeProofKernel", "IndependentCertificateChecker"]
