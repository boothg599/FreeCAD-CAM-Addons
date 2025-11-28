"""
Simple continuous 5-axis generator prototype (A/C head).
Converts tool normals into A/C angles using kinematic model.
"""
import math
from MultiAxisPathModel import MultiAxisPathModel

def generate_5axis_ruled_surface(machine_cfg, surface_func, samples=200):
    model = MultiAxisPathModel(machine_cfg)
    for i in range(samples):
        u = i/float(samples-1)
        pos = surface_func(u)  # user-supplied function returning (x,y,z)
        # naive normal via finite difference (placeholder)
        eps = 1e-3
        p_next = surface_func(min(1.0,u+eps))
        normal = tuple((p_next[i]-pos[i]) for i in range(3))
        # normalize:
        nlen = max(1e-9, math.sqrt(sum(c*c for c in normal)))
        orient = tuple(c/nlen for c in normal)
        model.append_point(pos, orient, 400)
    return model
