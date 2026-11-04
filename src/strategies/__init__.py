"""
Integration strategies for the SIR hybrid architecture.

Each strategy implements `IntegrationStrategy` from `src.core` and exposes a
common interface so that specialised architectures (Icarus-style spiking
substrates, ALS-style GNN/SSM models) can be composed without changes
upstream.
"""

from .silif_integration import SiLIFNeuron, SiLIFIntegration, GNNLayer

__all__ = ['SiLIFNeuron', 'SiLIFIntegration', 'GNNLayer']
