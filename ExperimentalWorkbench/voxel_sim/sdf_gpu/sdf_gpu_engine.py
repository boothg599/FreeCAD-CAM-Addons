#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 13 – SDF GPU Engine (Python Bindings)

Provides GPU-accelerated Signed Distance Field operations for
precise tool cutting simulation with support for multiple tool types
and 5-axis orientation.
"""

import ctypes
import numpy as np
from pathlib import Path


class SDFEngineGPU:
    """
    GPU-accelerated SDF engine for tool cutting simulation.
    
    Supports:
    - Ball endmills
    - Flat endmills
    - Bull-nose endmills
    - 5-axis tool orientation
    - Boolean subtract operations
    """
    
    def __init__(self, dim=(256, 256, 256), vox=0.25):
        """
        Initialize SDF GPU engine.
        
        Args:
            dim: Grid dimensions (x, y, z)
            vox: Voxel size in mm
        """
        self.dim = dim
        self.voxel_size = vox
        self.lib = None
        self._load_gpu_lib()
    
    def _load_gpu_lib(self):
        """Load SDF GPU shared library."""
        so = Path(__file__).parent / "libsdf_gpu.so"
        
        if not so.exists():
            raise FileNotFoundError(
                f"Missing SDF GPU library: {so}\n"
                "Run: g++ -shared -fPIC sdf_gpu_kernel.cpp -o libsdf_gpu.so"
            )
        
        self.lib = ctypes.cdll.LoadLibrary(str(so))
        
        # Define function signatures
        self.lib.sdf_init.argtypes = (
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float
        )
        
        self.lib.sdf_step_tool.argtypes = (
            ctypes.c_float, ctypes.c_float, ctypes.c_float,   # tool position
            ctypes.c_float, ctypes.c_float, ctypes.c_float,   # tool orientation
            ctypes.c_float, ctypes.c_float,                   # R, flat_len
            ctypes.c_int                                      # tool type enum
        )
        
        self.lib.sdf_download.restype = ctypes.POINTER(ctypes.c_float)
        
        # Initialize SDF grid
        self.lib.sdf_init(*self.dim, ctypes.c_float(self.voxel_size))
        
        print(f"✓ SDF GPU engine initialized: {self.dim[0]}×{self.dim[1]}×{self.dim[2]}")
    
    def step_tool(self, pos, orient, cutter):
        """
        Apply tool cutting operation with SDF.
        
        Args:
            pos: Tool position (x, y, z) in mm
            orient: Tool orientation vector (i, j, k)
            cutter: Cutter definition (radius, flat_len, tool_type)
        """
        (x, y, z) = pos
        (i, j, k) = orient
        (radius, flat_len, tool_type) = cutter
        
        self.lib.sdf_step_tool(
            ctypes.c_float(x), ctypes.c_float(y), ctypes.c_float(z),
            ctypes.c_float(i), ctypes.c_float(j), ctypes.c_float(k),
            ctypes.c_float(radius), ctypes.c_float(flat_len),
            ctypes.c_int(tool_type)
        )
    
    def download(self):
        """
        Download SDF data from GPU to CPU.
        
        Returns:
            3D numpy array of SDF values
        """
        ptr = self.lib.sdf_download()
        size = self.dim[0] * self.dim[1] * self.dim[2]
        arr = np.ctypeslib.as_array(ptr, shape=(size,))
        return arr.reshape(self.dim)
    
    def get_volume(self):
        """
        Calculate remaining stock volume from SDF.
        
        Returns:
            Volume in mm³
        """
        sdf = self.download()
        # Count voxels with negative SDF (inside material)
        material_voxels = np.sum(sdf < 0)
        voxel_volume = self.voxel_size ** 3
        return material_voxels * voxel_volume
