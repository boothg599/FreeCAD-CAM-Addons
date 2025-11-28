#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 13 – SDF Tool Model Definitions

Defines tool types and cutter geometry for SDF-based simulation.
"""

# Tool type enumerations
TOOL_BALL = 0
TOOL_FLAT = 1
TOOL_BULL = 2


def cutter_ball(radius):
    """
    Create ball endmill cutter definition.
    
    Args:
        radius: Tool radius in mm
        
    Returns:
        Cutter tuple (radius, flat_len, tool_type)
    """
    return (radius, 0.0, TOOL_BALL)


def cutter_flat(radius, flat_len):
    """
    Create flat endmill cutter definition.
    
    Args:
        radius: Tool radius in mm
        flat_len: Flat cutting length in mm
        
    Returns:
        Cutter tuple (radius, flat_len, tool_type)
    """
    return (radius, flat_len, TOOL_FLAT)


def cutter_bull(radius, corner_radius):
    """
    Create bull-nose endmill cutter definition.
    
    Args:
        radius: Tool radius in mm
        corner_radius: Corner radius in mm
        
    Returns:
        Cutter tuple (radius, corner_radius, tool_type)
    """
    return (radius, corner_radius, TOOL_BULL)


def get_tool_name(tool_type):
    """
    Get tool type name from enum.
    
    Args:
        tool_type: Tool type enum value
        
    Returns:
        Tool type name string
    """
    names = {
        TOOL_BALL: "Ball Endmill",
        TOOL_FLAT: "Flat Endmill",
        TOOL_BULL: "Bull-Nose Endmill"
    }
    return names.get(tool_type, "Unknown")
