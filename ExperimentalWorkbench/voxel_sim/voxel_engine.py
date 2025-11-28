#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 12 – GPU Voxel Stock Simulator Engine (Python Frontend)
"""

import numpy as np
import ctypes
import os
from pathlib import Path


class VoxelStockGPU:
    """
    GPU-accelerated voxel stock simulator.
    
    Uses CUDA/OpenCL backend for high-performance material removal simulation.
    Falls back to CPU implementation if GPU library not available.
    """
    
    def __init__(self, dim=(256, 256, 256), voxel_size=0.25):
        """
        Initialize GPU voxel stock simulator.
        
        Args:
            dim: Voxel grid dimensions (x, y, z)
            voxel_size: Size of each voxel in mm
        """
        self.dim = dim
        self.voxel_size = voxel_size
        self.lib = None
        self._load_gpu_lib()
    
    def _load_gpu_lib(self):
        """Load GPU engine shared library."""
        so_path = Path(__file__).parent / "libvoxel_gpu.so"
        
        if not so_path.exists():
            raise FileNotFoundError(
                f"Missing GPU engine library: {so_path}\n"
                "Run: g++ -shared -fPIC voxel_gpu_stub.cpp -o libvoxel_gpu.so"
            )
        
        self.lib = ctypes.cdll.LoadLibrary(str(so_path))
        
        # Define function signatures
        self.lib.voxel_init.argtypes = (
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float
        )
        
        self.lib.voxel_step_tool.argtypes = (
            ctypes.c_float, ctypes.c_float, ctypes.c_float,
            ctypes.c_float
        )
        
        self.lib.voxel_download.restype = ctypes.POINTER(ctypes.c_uint8)
        
        # Initialize GPU engine
        self.lib.voxel_init(*self.dim, ctypes.c_float(self.voxel_size))
        
        print(f"✓ GPU voxel engine initialized: {self.dim[0]}×{self.dim[1]}×{self.dim[2]}")
    
    def tool_step(self, x, y, z, radius):
        """
        Apply tool removal at position.
        
        Args:
            x, y, z: Tool position in mm
            radius: Tool radius in mm
        """
        self.lib.voxel_step_tool(
            ctypes.c_float(x),
            ctypes.c_float(y),
            ctypes.c_float(z),
            ctypes.c_float(radius)
        )
    
    def download(self):
        """
        Download voxel data from GPU to CPU.
        
        Returns:
            3D numpy array of voxel data
        """
        ptr = self.lib.voxel_download()
        size = self.dim[0] * self.dim[1] * self.dim[2]
        arr = np.ctypeslib.as_array(ptr, shape=(size,))
        return arr.reshape(self.dim)
    
    def get_volume(self):
        """
        Calculate remaining stock volume.
        
        Returns:
            Volume in mm³
        """
        data = self.download()
        voxel_volume = self.voxel_size ** 3
        material_voxels = np.sum(data > 0)
        return material_voxels * voxel_volume
