#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 13 – Toolpath to SDF GPU Bridge

Streams toolpath data to SDF GPU engine for real-time cutting simulation.
"""

try:
    from .sdf_gpu_engine import SDFEngineGPU
    from .sdf_tool_models import *
except ImportError:
    from sdf_gpu_engine import SDFEngineGPU
    from sdf_tool_models import *

import time
import numpy as np


class ToolpathSDFBridge:
    """
    Bridge between toolpath and SDF GPU engine.
    
    Streams tool positions and orientations to GPU for
    real-time SDF-based cutting simulation.
    """
    
    def __init__(self, dim=(256, 256, 256), voxel_size=0.25):
        """
        Initialize toolpath-SDF bridge.
        
        Args:
            dim: Grid dimensions
            voxel_size: Voxel size in mm
        """
        self.gpu = SDFEngineGPU(dim=dim, vox=voxel_size)
        self.frame_count = 0
        self.update_interval = 10
    
    def run(self, toolpath, cutter_def):
        """
        Execute toolpath on SDF GPU engine (generator).
        
        Args:
            toolpath: List of (position, orientation) tuples
            cutter_def: Cutter definition from sdf_tool_models
            
        Yields:
            SDF array at update intervals
        """
        print(f"Running SDF toolpath with {len(toolpath)} positions...")
        
        start_time = time.time()
        
        for i, (pos, orient) in enumerate(toolpath):
            # Apply tool step
            self.gpu.step_tool(pos, orient, cutter_def)
            self.frame_count += 1
            
            # Yield SDF at update intervals
            if self.frame_count % self.update_interval == 0:
                sdf = self.gpu.download()
                yield sdf
            
            # Progress reporting
            if (i + 1) % 100 == 0:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed
                print(f"  Progress: {i+1}/{len(toolpath)} ({rate:.1f} steps/s)")
        
        # Final SDF
        sdf = self.gpu.download()
        
        elapsed = time.time() - start_time
        print(f"✓ SDF toolpath complete in {elapsed:.2f}s")
        
        yield sdf
    
    def run_batch(self, toolpath, cutter_def):
        """
        Execute toolpath in batch mode (no streaming).
        
        Args:
            toolpath: List of (position, orientation) tuples
            cutter_def: Cutter definition
            
        Returns:
            Dictionary with statistics and final SDF
        """
        print(f"Running SDF toolpath (batch mode)...")
        
        start_time = time.time()
        
        for i, (pos, orient) in enumerate(toolpath):
            self.gpu.step_tool(pos, orient, cutter_def)
            
            if (i + 1) % 100 == 0:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed
                print(f"  Progress: {i+1}/{len(toolpath)} ({rate:.1f} steps/s)")
        
        elapsed = time.time() - start_time
        sdf = self.gpu.download()
        volume = self.gpu.get_volume()
        
        print(f"✓ Complete in {elapsed:.2f}s")
        print(f"  Remaining volume: {volume:.2f} mm³")
        
        return {
            'elapsed_time': elapsed,
            'steps': len(toolpath),
            'rate': len(toolpath) / elapsed,
            'volume': volume,
            'sdf': sdf
        }
