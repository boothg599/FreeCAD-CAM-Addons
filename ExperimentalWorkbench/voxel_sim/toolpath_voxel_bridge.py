#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 12 – Bridge from Adaptive Toolpath Kernel to GPU voxel engine
"""

try:
    from .voxel_engine import VoxelStockGPU
except ImportError:
    from voxel_engine import VoxelStockGPU
import time


class ToolpathVoxelBridge:
    """
    Bridge between adaptive toolpath kernel and GPU voxel engine.
    
    Streams tool positions from toolpath to GPU simulator and
    provides real-time preview updates.
    """
    
    def __init__(self, shader_path=None, dim=(256, 256, 256), voxel_size=0.25):
        """
        Initialize toolpath-voxel bridge.
        
        Args:
            shader_path: Path to GLSL shader (optional)
            dim: Voxel grid dimensions
            voxel_size: Voxel size in mm
        """
        self.engine = VoxelStockGPU(dim=dim, voxel_size=voxel_size)
        self.preview = None
        
        # Try to initialize preview renderer
        if shader_path:
            try:
                try:
                    from .voxel_preview_renderer import VoxelPreviewRenderer
                except ImportError:
                    from voxel_preview_renderer import VoxelPreviewRenderer
                self.preview = VoxelPreviewRenderer(shader_path)
                print("✓ Preview renderer enabled")
            except Exception as e:
                print(f"⚠ Preview renderer disabled: {e}")
        
        self.frame_count = 0
        self.update_interval = 10  # Update preview every N frames
    
    def run_toolpath(self, tool_positions):
        """
        Execute toolpath on GPU voxel engine.
        
        Args:
            tool_positions: List of (x, y, z, radius) tuples
        """
        print(f"Running toolpath with {len(tool_positions)} positions...")
        
        start_time = time.time()
        
        for i, (x, y, z, r) in enumerate(tool_positions):
            # Apply tool step
            self.engine.tool_step(x, y, z, r)
            self.frame_count += 1
            
            # Update preview periodically
            if self.preview and (self.frame_count % self.update_interval == 0):
                vol = self.engine.download()
                self.preview.upload_volume(vol)
                self.preview.draw()
            
            # Progress reporting
            if (i + 1) % 100 == 0:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed
                print(f"  Progress: {i+1}/{len(tool_positions)} ({rate:.1f} steps/s)")
        
        elapsed = time.time() - start_time
        print(f"✓ Toolpath complete in {elapsed:.2f}s")
        
        # Final volume calculation
        volume = self.engine.get_volume()
        print(f"  Remaining volume: {volume:.2f} mm³")
        
        return {
            'elapsed_time': elapsed,
            'steps': len(tool_positions),
            'rate': len(tool_positions) / elapsed,
            'volume': volume
        }
    
    def run_from_kernel(self, adaptive_kernel):
        """
        Run toolpath from AdaptiveToolpathKernel.
        
        Args:
            adaptive_kernel: AdaptiveToolpathKernel instance
        """
        # Extract tool positions from passes
        tool_positions = []
        
        for pass_obj in adaptive_kernel.passes:
            if not pass_obj.collision_free:
                continue
            
            for point in pass_obj.points:
                x, y, z = point
                radius = adaptive_kernel.tool_radius
                tool_positions.append((x, y, z, radius))
        
        return self.run_toolpath(tool_positions)
