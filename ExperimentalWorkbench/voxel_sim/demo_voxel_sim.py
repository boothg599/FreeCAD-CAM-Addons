#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Demo script for GPU voxel stock simulation.
"""

import sys
import os

# Add parent directories to path
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'PathGenerator'))

from voxel_engine import VoxelStockGPU
from toolpath_voxel_bridge import ToolpathVoxelBridge


def demo_basic_voxel():
    """Demo basic voxel engine functionality."""
    print("="*70)
    print("DEMO 1: Basic Voxel Engine")
    print("="*70)
    
    # Create voxel engine
    print("\n1. Creating voxel engine...")
    gpu = VoxelStockGPU(dim=(128, 128, 128), voxel_size=0.5)
    
    # Apply tool steps
    print("\n2. Applying tool steps...")
    positions = [
        (32, 32, 32, 5),
        (40, 32, 32, 5),
        (48, 32, 32, 5),
        (56, 32, 32, 5),
        (64, 32, 32, 5),
    ]
    
    for x, y, z, r in positions:
        gpu.tool_step(x, y, z, r)
        print(f"   Tool at ({x}, {y}, {z}) radius {r}")
    
    # Get statistics
    print("\n3. Statistics:")
    volume = gpu.get_volume()
    data = gpu.download()
    
    total_voxels = data.size
    material_voxels = (data > 0).sum()
    removed_voxels = (data == 0).sum()
    
    print(f"   Total voxels: {total_voxels:,}")
    print(f"   Material voxels: {material_voxels:,}")
    print(f"   Removed voxels: {removed_voxels:,}")
    print(f"   Remaining volume: {volume:.2f} mm³")
    print(f"   Removal percentage: {removed_voxels/total_voxels*100:.2f}%")


def demo_toolpath_bridge():
    """Demo toolpath-voxel bridge."""
    print("\n" + "="*70)
    print("DEMO 2: Toolpath-Voxel Bridge")
    print("="*70)
    
    # Create bridge
    print("\n1. Creating toolpath-voxel bridge...")
    bridge = ToolpathVoxelBridge(dim=(128, 128, 128), voxel_size=0.5)
    
    # Generate simple toolpath
    print("\n2. Generating toolpath...")
    tool_positions = []
    
    # Linear pass
    for x in range(20, 100, 5):
        tool_positions.append((x, 64, 64, 3))
    
    # Zigzag passes
    for y in range(50, 80, 5):
        if (y // 5) % 2 == 0:
            for x in range(20, 100, 5):
                tool_positions.append((x, y, 64, 3))
        else:
            for x in range(100, 20, -5):
                tool_positions.append((x, y, 64, 3))
    
    print(f"   Generated {len(tool_positions)} tool positions")
    
    # Run toolpath
    print("\n3. Running toolpath on GPU...")
    stats = bridge.run_toolpath(tool_positions)
    
    print(f"\n4. Results:")
    print(f"   Elapsed time: {stats['elapsed_time']:.3f}s")
    print(f"   Steps: {stats['steps']}")
    print(f"   Rate: {stats['rate']:.1f} steps/s")
    print(f"   Remaining volume: {stats['volume']:.2f} mm³")


def demo_adaptive_integration():
    """Demo integration with adaptive toolpath kernel."""
    print("\n" + "="*70)
    print("DEMO 3: Adaptive Toolpath Integration")
    print("="*70)
    
    try:
        from AdaptiveToolpathKernel import AdaptiveToolpathKernel, PassStrategy
        
        # Create adaptive kernel
        print("\n1. Creating adaptive toolpath kernel...")
        machine_config = {
            'name': 'Generic',
            'axes': ['X', 'Y', 'Z'],
            'limits': {
                'X': {'min': -100, 'max': 100},
                'Y': {'min': -100, 'max': 100},
                'Z': {'min': -50, 'max': 50}
            }
        }
        
        kernel = AdaptiveToolpathKernel(machine_config, tool_diameter=6.0)
        kernel.set_parameters(step_over=8.0, step_down=5.0)
        
        # Generate toolpath
        print("\n2. Generating adaptive toolpath...")
        bounds = (20, 80, 20, 80, 30, 50)
        passes = kernel.generate_constant_z_passes(bounds, PassStrategy.ZIGZAG)
        
        stats = kernel.get_statistics()
        print(f"   Generated {stats['total_passes']} passes")
        print(f"   Total length: {stats['total_length']:.2f} mm")
        
        # Create bridge and run
        print("\n3. Running on GPU voxel engine...")
        bridge = ToolpathVoxelBridge(dim=(128, 128, 128), voxel_size=0.5)
        result = bridge.run_from_kernel(kernel)
        
        print(f"\n4. Results:")
        print(f"   Elapsed time: {result['elapsed_time']:.3f}s")
        print(f"   Steps: {result['steps']}")
        print(f"   Rate: {result['rate']:.1f} steps/s")
        print(f"   Remaining volume: {result['volume']:.2f} mm³")
        
    except ImportError as e:
        print(f"\n⚠ Adaptive kernel not available: {e}")
        print("   Run from PathGenerator directory for full integration")


def main():
    """Run all demos."""
    print("\n" + "="*70)
    print("GPU VOXEL STOCK SIMULATION - DEMO SUITE")
    print("="*70)
    
    demo_basic_voxel()
    demo_toolpath_bridge()
    demo_adaptive_integration()
    
    print("\n" + "="*70)
    print("ALL DEMOS COMPLETE")
    print("="*70)


if __name__ == '__main__':
    main()
