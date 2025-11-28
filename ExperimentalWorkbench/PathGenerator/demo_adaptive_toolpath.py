#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Demo script for adaptive toolpath generation.
"""

import sys
import os

from AdaptiveToolpathKernel import AdaptiveToolpathKernel, PassStrategy

# Simple collision engine stub for demo
class SimpleCollisionEngine:
    def __init__(self, machine_config):
        self.machine_config = machine_config
        self.limits = machine_config.get('limits', {})
    
    def set_stock_bounds(self, bounds):
        self.stock_bounds = bounds
    
    def check_point_collision(self, point, tool_radius):
        x, y, z = point
        # Check machine limits
        if 'X' in self.limits:
            x_limits = self.limits['X']
            if x < x_limits.get('min', -1000) or x > x_limits.get('max', 1000):
                return True
        return False


def main():
    print("="*70)
    print("ADAPTIVE TOOLPATH GENERATION DEMO")
    print("="*70)
    
    # Machine configuration
    machine_config = {
        'name': 'Langmuir_MR1',
        'axes': ['X', 'Y', 'Z'],
        'limits': {
            'X': {'min': -200, 'max': 200},
            'Y': {'min': -150, 'max': 150},
            'Z': {'min': -100, 'max': 100}
        }
    }
    
    # Create kernel
    print("\n1. Creating adaptive toolpath kernel...")
    kernel = AdaptiveToolpathKernel(machine_config, tool_diameter=6.0)
    
    # Set parameters
    kernel.set_parameters(
        step_over=4.0,
        step_down=3.0,
        scallop_height=0.01
    )
    
    # Create collision engine
    print("\n2. Setting up collision detection...")
    collision_engine = SimpleCollisionEngine(machine_config)
    collision_engine.set_stock_bounds((-50, 50, -50, 50, 0, 30))
    kernel.set_collision_engine(collision_engine)
    
    # Generate toolpath
    print("\n3. Generating toolpath passes...")
    bounds = (-50, 50, -50, 50, 5, 25)
    passes = kernel.generate_constant_z_passes(bounds, PassStrategy.ZIGZAG)
    
    # Optimize scallop height
    print("\n4. Optimizing scallop height...")
    kernel.optimize_scallop_height()
    
    # Filter collisions
    print("\n5. Filtering collision passes...")
    collision_passes = kernel.filter_collision_passes(remove=False)
    
    # Get statistics
    print("\n6. Statistics:")
    stats = kernel.get_statistics()
    print(f"   Total passes: {stats['total_passes']}")
    print(f"   Collision-free: {stats['collision_free_passes']}")
    print(f"   Collisions: {stats['collision_passes']}")
    print(f"   Total length: {stats['total_length']:.2f} mm")
    print(f"   Tool diameter: {stats['tool_diameter']} mm")
    print(f"   Step over: {stats['step_over']:.2f} mm")
    print(f"   Step down: {stats['step_down']:.2f} mm")
    
    # Export OBJ
    print("\n7. Exporting toolpath...")
    output_file = "adaptive_toolpath_preview.obj"
    kernel.export_obj(output_file, include_collisions=False)
    print(f"   Output: {output_file}")
    
    # Generate spiral pass
    print("\n8. Generating spiral pass...")
    spiral_pass = kernel.generate_spiral_pass(
        center=(0, 0),
        radius=40,
        z_start=25,
        z_end=5,
        num_turns=5
    )
    print(f"   Spiral pass length: {spiral_pass.get_length():.2f} mm")
    
    # Export with spiral
    output_file_spiral = "adaptive_toolpath_with_spiral.obj"
    kernel.export_obj(output_file_spiral, include_collisions=False)
    print(f"   Output: {output_file_spiral}")
    
    print("\n" + "="*70)
    print("DEMO COMPLETE")
    print("="*70)
    print(f"\nGenerated files:")
    print(f"  - {output_file}")
    print(f"  - {output_file_spiral}")


if __name__ == '__main__':
    main()
