"""
Phase 15: GPU-based cutter/workpiece contact force estimation

Real-time force estimation for SDF-based machining simulation:
- Gradient-based surface normal calculation
- Engagement percentage and contact area
- Empirical cutting force model
- Torque and power estimation
- Energy deposition fields for thermal simulation
- 3, 4, and 5-axis compatibility
"""

from .force_kernel import GPUEngagementForces
from .force_bridge import ForceEstimatorBridge, ToolpathForceAnalyzer

__all__ = ['GPUEngagementForces', 'ForceEstimatorBridge', 'ToolpathForceAnalyzer']
