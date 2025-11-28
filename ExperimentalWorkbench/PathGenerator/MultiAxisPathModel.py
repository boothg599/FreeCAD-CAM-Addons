"""
MultiAxisPathModel
Unified data model for multi-axis toolpaths.
Provides continuous parameter t -> tool_position, tool_orientation, machine_state
"""
import math, collections
ToolState = collections.namedtuple("ToolState", ["pos","orient","feed"])

class MultiAxisPathModel:
    def __init__(self, machine_cfg):
        self.machine = machine_cfg
        self.points = []  # list of ToolState
        self.sampling = 10  # samples per segment
        self._tool_table = None  # Hook for tool calibration metadata

    def append_point(self, pos, orient, feed):
        self.points.append(ToolState(pos, orient, feed))

    def interpolate(self):
        """Return a sampled sequence of machine/tool states for simulation and kinematics"""
        sampled = []
        if not self.points:
            return sampled
        for i in range(len(self.points)-1):
            p0 = self.points[i]; p1 = self.points[i+1]
            for s in range(self.sampling):
                t = s / float(self.sampling)
                pos = tuple(p0.pos[j]*(1-t) + p1.pos[j]*t for j in range(3))
                orient = tuple(p0.orient[j]*(1-t) + p1.orient[j]*t for j in range(3))
                feed = p0.feed*(1-t) + p1.feed*t
                sampled.append(ToolState(pos, orient, feed))
        sampled.append(self.points[-1])
        return sampled

# Hook: write tool calibration into model metadata
def write_tool_table_metadata(model, tool_table_path="tool_table.json"):
    try:
        model._tool_table = tool_table_path
        return True
    except Exception as e:
        return False
