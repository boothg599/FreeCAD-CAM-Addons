#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
ExperimentalCAM Workbench GUI initialization.
"""

import FreeCAD
import FreeCADGui


class ExperimentalCAMWorkbench(FreeCADGui.Workbench):
    """
    Experimental CAM Workbench for multi-axis machining.
    """
    
    MenuText = "ExperimentalCAM"
    ToolTip = "Experimental multi-axis CAM features"
    Icon = """
        /* XPM */
        static char *dummy[]={
        "16 16 2 1",
        "# c #000000",
        ". c #ffffff",
        "................",
        "................",
        "..####....####..",
        "..#..#....#..#..",
        "..#..#....#..#..",
        "..####....####..",
        "................",
        "................",
        "..##########....",
        "..#........#....",
        "..#........#....",
        "..##########....",
        "................",
        "................",
        "................",
        "................"};
        """
    
    def Initialize(self):
        """Initialize workbench."""
        import ExperimentalCAMCommands
        
        # List of command names
        self.commands = [
            "ExperimentalCAM_GenerateAdaptive",
            "ExperimentalCAM_Simulate",
            "ExperimentalCAM_ExportOBJ",
            "ExperimentalCAM_PostProcess",
            "ExperimentalCAM_Settings"
        ]
        
        # Create toolbar
        self.appendToolbar("ExperimentalCAM", self.commands)
        
        # Create menu
        self.appendMenu("&ExperimentalCAM", self.commands)
        
        FreeCAD.Console.PrintMessage("ExperimentalCAM Workbench loaded\n")
    
    def Activated(self):
        """Called when workbench is activated."""
        FreeCAD.Console.PrintMessage("ExperimentalCAM Workbench activated\n")
    
    def Deactivated(self):
        """Called when workbench is deactivated."""
        pass
    
    def ContextMenu(self, recipient):
        """Define context menu."""
        self.appendContextMenu("ExperimentalCAM", self.commands)
    
    def GetClassName(self):
        """Return workbench class name."""
        return "Gui::PythonWorkbench"


# Register workbench
FreeCADGui.addWorkbench(ExperimentalCAMWorkbench())
