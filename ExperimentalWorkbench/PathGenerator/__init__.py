#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
PathGenerator - Adaptive toolpath generation for multi-axis machining.
"""

from .AdaptiveToolpathKernel import (
    AdaptiveToolpathKernel,
    ToolpathPass,
    PassStrategy
)

__all__ = [
    'AdaptiveToolpathKernel',
    'ToolpathPass',
    'PassStrategy'
]

__version__ = '1.0.0'
