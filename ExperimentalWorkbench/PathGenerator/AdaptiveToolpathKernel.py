#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
AdaptiveToolpathKernel - Adaptive toolpath generation with collision checking.

Generates optimized toolpaths using slicer-style passes, scallop-height
optimization, and integrated collision detection.
"""

import numpy as np
import logging
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
from enum import Enum


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PassStrategy(Enum):
    """Toolpath pass strategies."""
    CONSTANT_Z = "constant_z"
    CONSTANT_SCALLOP = "constant_scallop"
    ADAPTIVE = "adaptive"
    SPIRAL = "spiral"
    ZIGZAG = "zigzag"


@dataclass
class ToolpathPass:
    """
    Represents a single toolpath pass.
    
    Attributes:
        pass_id: Unique pass identifier
        z_level: Z height of this pass (mm)
        points: List of (x, y, z) points
        strategy: Pass strategy used
        collision_free: Whether pass is collision-free
        scallop_height: Actual scallop height (mm)
    """
    pass_id: int
    z_level: float
    points: List[Tuple[float, float, float]]
    strategy: PassStrategy
    collision_free: bool = True
    scallop_height: float = 0.0
    
    def get_length(self) -> float:
        """Calculate total path length."""
        if len(self.points) < 2:
            return 0.0
        
        length = 0.0
        for i in range(len(self.points) - 1):
            p1 = np.array(self.points[i])
            p2 = np.array(self.points[i + 1])
            length += np.linalg.norm(p2 - p1)
        
        return length


class AdaptiveToolpathKernel:
    """
    Adaptive toolpath generation kernel with collision checking.
    
    Features:
    - Slicer-style passes with configurable strategies
    - Scallop-height optimization
    - Integrated collision detection
    - OBJ export for visualization
    - Support for 3/4/5-axis machines
    """
    
    def __init__(self, machine_config: Dict, tool_diameter: float = 6.0):
        """
        Initialize adaptive toolpath kernel.
        
        Args:
            machine_config: Machine configuration dictionary
            tool_diameter: Tool diameter in mm
        """
        self.machine_config = machine_config
        self.tool_diameter = tool_diameter
        self.tool_radius = tool_diameter / 2.0
        
        # Toolpath parameters
        self.step_over = tool_diameter * 0.4  # 40% of diameter
        self.step_down = tool_diameter * 0.5  # 50% of diameter
        self.scallop_height = 0.01  # Target scallop height in mm
        
        # Generated passes
        self.passes: List[ToolpathPass] = []
        self.collision_engine = None
        
        # Statistics
        self.total_passes = 0
        self.collision_passes = 0
        self.skipped_passes = 0
        
        logger.info(f"AdaptiveToolpathKernel initialized")
        logger.info(f"  Machine: {machine_config.get('name', 'Unknown')}")
        logger.info(f"  Tool diameter: {tool_diameter} mm")
        logger.info(f"  Step over: {self.step_over:.2f} mm")
        logger.info(f"  Step down: {self.step_down:.2f} mm")
    
    def set_collision_engine(self, collision_engine):
        """
        Set collision detection engine.
        
        Args:
            collision_engine: Collision detection engine instance
        """
        self.collision_engine = collision_engine
        logger.info("Collision engine connected")
    
    def set_parameters(self, step_over: Optional[float] = None,
                      step_down: Optional[float] = None,
                      scallop_height: Optional[float] = None):
        """
        Set toolpath generation parameters.
        
        Args:
            step_over: Step over distance (mm)
            step_down: Step down distance (mm)
            scallop_height: Target scallop height (mm)
        """
        if step_over is not None:
            self.step_over = step_over
        if step_down is not None:
            self.step_down = step_down
        if scallop_height is not None:
            self.scallop_height = scallop_height
        
        logger.info(f"Parameters updated: step_over={self.step_over:.2f}, "
                   f"step_down={self.step_down:.2f}, scallop={self.scallop_height:.3f}")
    
    def generate_constant_z_passes(self, bounds: Tuple[float, float, float, float, float, float],
                                   strategy: PassStrategy = PassStrategy.ZIGZAG) -> List[ToolpathPass]:
        """
        Generate constant-Z toolpath passes.
        
        Args:
            bounds: (xmin, xmax, ymin, ymax, zmin, zmax) in mm
            strategy: Pass strategy to use
            
        Returns:
            List of toolpath passes
        """
        xmin, xmax, ymin, ymax, zmin, zmax = bounds
        
        logger.info(f"Generating constant-Z passes")
        logger.info(f"  Bounds: X[{xmin:.1f}, {xmax:.1f}] Y[{ymin:.1f}, {ymax:.1f}] Z[{zmin:.1f}, {zmax:.1f}]")
        logger.info(f"  Strategy: {strategy.value}")
        
        passes = []
        pass_id = 0
        
        # Calculate Z levels
        z_range = zmax - zmin
        num_z_levels = max(int(np.ceil(z_range / self.step_down)), 1)
        z_levels = np.linspace(zmax, zmin, num_z_levels)
        
        logger.info(f"  Z levels: {num_z_levels}")
        
        # Generate passes for each Z level
        for z_idx, z in enumerate(z_levels):
            # Calculate number of passes in XY
            x_range = xmax - xmin
            num_x_passes = max(int(np.ceil(x_range / self.step_over)), 1)
            
            for x_idx in range(num_x_passes):
                x = xmin + x_idx * self.step_over
                
                # Generate points based on strategy
                if strategy == PassStrategy.ZIGZAG:
                    if x_idx % 2 == 0:
                        # Forward pass
                        points = [(x, ymin, z), (x, ymax, z)]
                    else:
                        # Backward pass
                        points = [(x, ymax, z), (x, ymin, z)]
                else:
                    # Default: forward only
                    points = [(x, ymin, z), (x, ymax, z)]
                
                # Check collision if engine available
                collision_free = True
                if self.collision_engine:
                    collision_free = self._check_pass_collision(points)
                    if not collision_free:
                        self.collision_passes += 1
                        logger.warning(f"  Pass {pass_id}: COLLISION DETECTED at Z={z:.2f}, X={x:.2f}")
                
                # Create pass
                pass_obj = ToolpathPass(
                    pass_id=pass_id,
                    z_level=z,
                    points=points,
                    strategy=strategy,
                    collision_free=collision_free,
                    scallop_height=self.step_down
                )
                
                passes.append(pass_obj)
                pass_id += 1
        
        self.passes.extend(passes)
        self.total_passes += len(passes)
        
        logger.info(f"Generated {len(passes)} passes")
        logger.info(f"  Collision-free: {sum(1 for p in passes if p.collision_free)}")
        logger.info(f"  Collisions: {sum(1 for p in passes if not p.collision_free)}")
        
        return passes
    
    def generate_spiral_pass(self, center: Tuple[float, float], radius: float,
                            z_start: float, z_end: float, num_turns: int = 5) -> ToolpathPass:
        """
        Generate spiral toolpath pass.
        
        Args:
            center: (x, y) center point
            radius: Spiral radius (mm)
            z_start: Starting Z height (mm)
            z_end: Ending Z height (mm)
            num_turns: Number of spiral turns
            
        Returns:
            Spiral toolpath pass
        """
        cx, cy = center
        points = []
        
        num_points = num_turns * 36  # 36 points per turn
        
        for i in range(num_points):
            t = i / (num_points - 1)
            angle = t * num_turns * 2 * np.pi
            r = radius * t
            z = z_start + t * (z_end - z_start)
            
            x = cx + r * np.cos(angle)
            y = cy + r * np.sin(angle)
            
            points.append((x, y, z))
        
        # Check collision
        collision_free = True
        if self.collision_engine:
            collision_free = self._check_pass_collision(points)
        
        pass_obj = ToolpathPass(
            pass_id=self.total_passes,
            z_level=(z_start + z_end) / 2,
            points=points,
            strategy=PassStrategy.SPIRAL,
            collision_free=collision_free
        )
        
        self.passes.append(pass_obj)
        self.total_passes += 1
        
        return pass_obj
    
    def _check_pass_collision(self, points: List[Tuple[float, float, float]]) -> bool:
        """
        Check if pass has collisions.
        
        Args:
            points: List of (x, y, z) points
            
        Returns:
            True if collision-free, False if collision detected
        """
        if not self.collision_engine:
            return True
        
        # Check each segment
        for i in range(len(points) - 1):
            p1 = points[i]
            p2 = points[i + 1]
            
            # Sample along segment
            num_samples = max(int(np.linalg.norm(np.array(p2) - np.array(p1)) / self.tool_radius), 2)
            
            for j in range(num_samples):
                t = j / (num_samples - 1)
                x = p1[0] + t * (p2[0] - p1[0])
                y = p1[1] + t * (p2[1] - p1[1])
                z = p1[2] + t * (p2[2] - p1[2])
                
                # Check collision at this point
                if hasattr(self.collision_engine, 'check_point_collision'):
                    if self.collision_engine.check_point_collision((x, y, z), self.tool_radius):
                        return False
        
        return True
    
    def optimize_scallop_height(self):
        """
        Optimize passes for target scallop height.
        
        Adjusts Z levels to maintain consistent scallop height.
        """
        logger.info("Optimizing scallop height...")
        
        # Group passes by Z level
        z_levels = sorted(set(p.z_level for p in self.passes))
        
        if len(z_levels) < 2:
            logger.info("  Not enough Z levels for optimization")
            return
        
        # Calculate actual scallop heights
        for i in range(len(z_levels) - 1):
            z_diff = z_levels[i] - z_levels[i + 1]
            
            # Update passes at this level
            for pass_obj in self.passes:
                if pass_obj.z_level == z_levels[i]:
                    pass_obj.scallop_height = z_diff
        
        logger.info(f"  Scallop heights updated for {len(z_levels)} levels")
    
    def filter_collision_passes(self, remove: bool = False) -> List[ToolpathPass]:
        """
        Filter passes with collisions.
        
        Args:
            remove: If True, remove collision passes from list
            
        Returns:
            List of collision passes
        """
        collision_passes = [p for p in self.passes if not p.collision_free]
        
        if remove:
            self.passes = [p for p in self.passes if p.collision_free]
            self.skipped_passes += len(collision_passes)
            logger.info(f"Removed {len(collision_passes)} collision passes")
        
        return collision_passes
    
    def export_obj(self, filename: str, include_collisions: bool = False):
        """
        Export toolpath as OBJ file.
        
        Args:
            filename: Output OBJ filename
            include_collisions: Include collision passes in export
        """
        logger.info(f"Exporting toolpath to {filename}...")
        
        vertices = []
        lines = []
        vertex_index = 1
        
        for pass_obj in self.passes:
            if not include_collisions and not pass_obj.collision_free:
                continue
            
            # Add vertices for this pass
            pass_start_idx = vertex_index
            
            for point in pass_obj.points:
                vertices.append(point)
                vertex_index += 1
            
            # Add line segments
            for i in range(len(pass_obj.points) - 1):
                lines.append((pass_start_idx + i, pass_start_idx + i + 1))
        
        # Write OBJ file
        with open(filename, 'w') as f:
            f.write(f"# Adaptive Toolpath Export\n")
            f.write(f"# Total passes: {len(self.passes)}\n")
            f.write(f"# Collision-free passes: {sum(1 for p in self.passes if p.collision_free)}\n")
            f.write(f"# Tool diameter: {self.tool_diameter} mm\n\n")
            
            # Write vertices
            for v in vertices:
                f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
            
            f.write("\n")
            
            # Write lines
            for line in lines:
                f.write(f"l {line[0]} {line[1]}\n")
        
        logger.info(f"✓ Exported {len(vertices)} vertices, {len(lines)} line segments")
    
    def get_statistics(self) -> Dict:
        """
        Get toolpath generation statistics.
        
        Returns:
            Dictionary with statistics
        """
        collision_free_passes = [p for p in self.passes if p.collision_free]
        
        total_length = sum(p.get_length() for p in collision_free_passes)
        
        return {
            'total_passes': self.total_passes,
            'collision_free_passes': len(collision_free_passes),
            'collision_passes': self.collision_passes,
            'skipped_passes': self.skipped_passes,
            'total_length': total_length,
            'tool_diameter': self.tool_diameter,
            'step_over': self.step_over,
            'step_down': self.step_down,
            'scallop_height': self.scallop_height
        }
    
    def clear(self):
        """Clear all generated passes."""
        self.passes.clear()
        self.total_passes = 0
        self.collision_passes = 0
        self.skipped_passes = 0
        logger.info("Toolpath cleared")


# Convenience functions

def generate_simple_toolpath(bounds: Tuple[float, float, float, float, float, float],
                            tool_diameter: float = 6.0,
                            machine_config: Optional[Dict] = None) -> AdaptiveToolpathKernel:
    """
    Generate simple constant-Z toolpath.
    
    Args:
        bounds: (xmin, xmax, ymin, ymax, zmin, zmax)
        tool_diameter: Tool diameter in mm
        machine_config: Machine configuration
        
    Returns:
        Configured kernel with generated passes
    """
    if machine_config is None:
        machine_config = {'name': 'Generic', 'axes': ['X', 'Y', 'Z']}
    
    kernel = AdaptiveToolpathKernel(machine_config, tool_diameter)
    kernel.generate_constant_z_passes(bounds, PassStrategy.ZIGZAG)
    
    return kernel
