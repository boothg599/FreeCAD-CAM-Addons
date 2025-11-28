#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 12 – GPU-Accelerated Voxel Stock Simulation
"""

from .voxel_engine import VoxelStockGPU
from .toolpath_voxel_bridge import ToolpathVoxelBridge

__all__ = ['VoxelStockGPU', 'ToolpathVoxelBridge']
__version__ = '1.0.0'
