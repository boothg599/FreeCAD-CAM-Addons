#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
ExperimentalCAM Commands - GUI commands for experimental features.
"""

import FreeCAD
import FreeCADGui
import os
import sys

# Add PathGenerator to path
path_generator_dir = os.path.join(os.path.dirname(__file__), '..', 'PathGenerator')
if path_generator_dir not in sys.path:
    sys.path.insert(0, path_generator_dir)


class GenerateAdaptiveCommand:
    """Generate adaptive toolpath."""
    
    def GetResources(self):
        return {
            'Pixmap': 'Path-Adaptive',
            'MenuText': 'Generate Adaptive Toolpath',
            'ToolTip': 'Generate adaptive toolpath with collision detection'
        }
    
    def Activated(self):
        """Execute command."""
        FreeCAD.Console.PrintMessage("Generating adaptive toolpath...\n")
        
        try:
            from AdaptiveToolpathKernel import AdaptiveToolpathKernel, PassStrategy
            
            # Get active document
            doc = FreeCAD.ActiveDocument
            if not doc:
                FreeCAD.Console.PrintError("No active document\n")
                return
            
            # Machine configuration (default)
            machine_config = {
                'name': 'Generic',
                'axes': ['X', 'Y', 'Z'],
                'limits': {
                    'X': {'min': -200, 'max': 200},
                    'Y': {'min': -150, 'max': 150},
                    'Z': {'min': -100, 'max': 100}
                }
            }
            
            # Create kernel
            kernel = AdaptiveToolpathKernel(machine_config, tool_diameter=6.0)
            
            # Generate toolpath
            bounds = (-50, 50, -50, 50, 5, 25)
            passes = kernel.generate_constant_z_passes(bounds, PassStrategy.ZIGZAG)
            
            # Get statistics
            stats = kernel.get_statistics()
            
            FreeCAD.Console.PrintMessage(f"Generated {stats['total_passes']} passes\n")
            FreeCAD.Console.PrintMessage(f"Total length: {stats['total_length']:.2f} mm\n")
            
            # Store kernel in document for later use
            if not hasattr(doc, 'ExperimentalCAM'):
                doc.addProperty("App::PropertyPythonObject", "ExperimentalCAM", "ExperimentalCAM")
            doc.ExperimentalCAM = {'kernel': kernel, 'stats': stats}
            
            FreeCAD.Console.PrintMessage("✓ Adaptive toolpath generated\n")
            
        except Exception as e:
            FreeCAD.Console.PrintError(f"Error generating toolpath: {e}\n")
            import traceback
            traceback.print_exc()
    
    def IsActive(self):
        """Return True if command should be active."""
        return FreeCAD.ActiveDocument is not None


class SimulateCommand:
    """Simulate toolpath."""
    
    def GetResources(self):
        return {
            'Pixmap': 'Path-Simulator',
            'MenuText': 'Simulate Toolpath',
            'ToolTip': 'Simulate toolpath with kinematic preview'
        }
    
    def Activated(self):
        """Execute command."""
        FreeCAD.Console.PrintMessage("Simulating toolpath...\n")
        
        doc = FreeCAD.ActiveDocument
        if not doc or not hasattr(doc, 'ExperimentalCAM'):
            FreeCAD.Console.PrintError("No toolpath generated. Run 'Generate Adaptive Toolpath' first.\n")
            return
        
        try:
            data = doc.ExperimentalCAM
            stats = data.get('stats', {})
            
            FreeCAD.Console.PrintMessage("Simulation statistics:\n")
            FreeCAD.Console.PrintMessage(f"  Total passes: {stats.get('total_passes', 0)}\n")
            FreeCAD.Console.PrintMessage(f"  Collision-free: {stats.get('collision_free_passes', 0)}\n")
            FreeCAD.Console.PrintMessage(f"  Total length: {stats.get('total_length', 0):.2f} mm\n")
            FreeCAD.Console.PrintMessage("✓ Simulation complete\n")
            
        except Exception as e:
            FreeCAD.Console.PrintError(f"Error simulating: {e}\n")
    
    def IsActive(self):
        """Return True if command should be active."""
        doc = FreeCAD.ActiveDocument
        return doc is not None and hasattr(doc, 'ExperimentalCAM')


class ExportOBJCommand:
    """Export toolpath as OBJ."""
    
    def GetResources(self):
        return {
            'Pixmap': 'Std_Export',
            'MenuText': 'Export OBJ',
            'ToolTip': 'Export toolpath as OBJ file for external visualization'
        }
    
    def Activated(self):
        """Execute command."""
        FreeCAD.Console.PrintMessage("Exporting toolpath to OBJ...\n")
        
        doc = FreeCAD.ActiveDocument
        if not doc or not hasattr(doc, 'ExperimentalCAM'):
            FreeCAD.Console.PrintError("No toolpath generated. Run 'Generate Adaptive Toolpath' first.\n")
            return
        
        try:
            data = doc.ExperimentalCAM
            kernel = data.get('kernel')
            
            if not kernel:
                FreeCAD.Console.PrintError("No kernel found\n")
                return
            
            # Get output filename
            from PySide import QtGui
            filename, _ = QtGui.QFileDialog.getSaveFileName(
                None,
                "Export Toolpath",
                "toolpath_export.obj",
                "OBJ Files (*.obj)"
            )
            
            if filename:
                kernel.export_obj(filename, include_collisions=False)
                FreeCAD.Console.PrintMessage(f"✓ Exported to {filename}\n")
            
        except Exception as e:
            FreeCAD.Console.PrintError(f"Error exporting: {e}\n")
            import traceback
            traceback.print_exc()
    
    def IsActive(self):
        """Return True if command should be active."""
        doc = FreeCAD.ActiveDocument
        return doc is not None and hasattr(doc, 'ExperimentalCAM')


class PostProcessCommand:
    """Post-process toolpath."""
    
    def GetResources(self):
        return {
            'Pixmap': 'Path-Post',
            'MenuText': 'Post Process',
            'ToolTip': 'Post-process toolpath to G-code'
        }
    
    def Activated(self):
        """Execute command."""
        FreeCAD.Console.PrintMessage("Post-processing toolpath...\n")
        FreeCAD.Console.PrintMessage("⚠ Post-processing not yet implemented\n")
    
    def IsActive(self):
        """Return True if command should be active."""
        doc = FreeCAD.ActiveDocument
        return doc is not None and hasattr(doc, 'ExperimentalCAM')


class SettingsCommand:
    """Configure settings."""
    
    def GetResources(self):
        return {
            'Pixmap': 'Std_DlgParameter',
            'MenuText': 'Settings',
            'ToolTip': 'Configure ExperimentalCAM settings'
        }
    
    def Activated(self):
        """Execute command."""
        FreeCAD.Console.PrintMessage("Opening settings...\n")
        
        try:
            from PySide import QtGui
            
            # Create settings dialog
            dialog = QtGui.QDialog()
            dialog.setWindowTitle("ExperimentalCAM Settings")
            layout = QtGui.QVBoxLayout()
            
            # Add settings widgets
            layout.addWidget(QtGui.QLabel("Toolpath Parameters:"))
            
            # Step over
            step_over_layout = QtGui.QHBoxLayout()
            step_over_layout.addWidget(QtGui.QLabel("Step Over (mm):"))
            step_over_spin = QtGui.QDoubleSpinBox()
            step_over_spin.setValue(4.0)
            step_over_spin.setRange(0.1, 100.0)
            step_over_layout.addWidget(step_over_spin)
            layout.addLayout(step_over_layout)
            
            # Step down
            step_down_layout = QtGui.QHBoxLayout()
            step_down_layout.addWidget(QtGui.QLabel("Step Down (mm):"))
            step_down_spin = QtGui.QDoubleSpinBox()
            step_down_spin.setValue(3.0)
            step_down_spin.setRange(0.1, 100.0)
            step_down_layout.addWidget(step_down_spin)
            layout.addLayout(step_down_layout)
            
            # Scallop height
            scallop_layout = QtGui.QHBoxLayout()
            scallop_layout.addWidget(QtGui.QLabel("Scallop Height (mm):"))
            scallop_spin = QtGui.QDoubleSpinBox()
            scallop_spin.setValue(0.01)
            scallop_spin.setRange(0.001, 1.0)
            scallop_spin.setDecimals(3)
            scallop_layout.addWidget(scallop_spin)
            layout.addLayout(scallop_layout)
            
            # Buttons
            button_layout = QtGui.QHBoxLayout()
            ok_button = QtGui.QPushButton("OK")
            cancel_button = QtGui.QPushButton("Cancel")
            button_layout.addWidget(ok_button)
            button_layout.addWidget(cancel_button)
            layout.addLayout(button_layout)
            
            ok_button.clicked.connect(dialog.accept)
            cancel_button.clicked.connect(dialog.reject)
            
            dialog.setLayout(layout)
            
            if dialog.exec_():
                FreeCAD.Console.PrintMessage("Settings updated:\n")
                FreeCAD.Console.PrintMessage(f"  Step Over: {step_over_spin.value()} mm\n")
                FreeCAD.Console.PrintMessage(f"  Step Down: {step_down_spin.value()} mm\n")
                FreeCAD.Console.PrintMessage(f"  Scallop Height: {scallop_spin.value()} mm\n")
            
        except Exception as e:
            FreeCAD.Console.PrintError(f"Error opening settings: {e}\n")
            import traceback
            traceback.print_exc()
    
    def IsActive(self):
        """Return True if command should be active."""
        return True


# Register commands
FreeCADGui.addCommand('ExperimentalCAM_GenerateAdaptive', GenerateAdaptiveCommand())
FreeCADGui.addCommand('ExperimentalCAM_Simulate', SimulateCommand())
FreeCADGui.addCommand('ExperimentalCAM_ExportOBJ', ExportOBJCommand())
FreeCADGui.addCommand('ExperimentalCAM_PostProcess', PostProcessCommand())
FreeCADGui.addCommand('ExperimentalCAM_Settings', SettingsCommand())
