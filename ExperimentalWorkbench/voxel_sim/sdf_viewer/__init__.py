"""
Phase 14: GPU Ray-Marched SDF Visualization Shader

Real-time SDF renderer with:
- Ray-marched volume rendering
- SSAO (screen-space ambient occlusion)
- Edge highlighting via normal gradients
- Dynamic camera controls (orbit, pan, zoom)
- Live streaming from Phase 13 GPU engine
"""

from .sdf_viewer_widget import SDFViewer
from .sdf_runtime_bridge import SDFLiveRunner, SDFSnapshotRecorder

__all__ = ['SDFViewer', 'SDFLiveRunner', 'SDFSnapshotRecorder']
