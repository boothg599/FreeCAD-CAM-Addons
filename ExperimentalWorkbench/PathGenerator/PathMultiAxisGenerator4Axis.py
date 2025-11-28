"""
Simple continuous 4-axis path generator prototype.
Generates helix / cylinder-following continuous toolvectors and fills MultiAxisPathModel.
"""
import math
from MultiAxisPathModel import MultiAxisPathModel

def generate_4axis_helix(machine_cfg, radius=10, turns=3, points=360):
    model = MultiAxisPathModel(machine_cfg)
    for i in range(points*turns):
        theta = 2*math.pi*(i/float(points))
        x = radius*math.cos(theta)
        y = radius*math.sin(theta)
        z = (i/float(points))/turns * 30.0
        # orientation: tool points to center (simple normal)
        orient = (-math.cos(theta), -math.sin(theta), 0.0)
        feed = 500
        model.append_point((x,y,z), orient, feed)
    return model
