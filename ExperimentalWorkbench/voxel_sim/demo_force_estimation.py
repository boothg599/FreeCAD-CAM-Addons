#!/usr/bin/env python3
"""
Phase 15 Demonstration: GPU-based Force Estimation

Demonstrates:
- Real-time cutting force calculation
- Cutter engagement analysis
- Torque and power estimation
- Force vector visualization overlay
- Integration of Phases 13, 14, and 15
"""

import sys
import numpy as np
from PySide2 import QtWidgets, QtCore

# Phase 13: SDF GPU Engine
from sdf_gpu.sdf_gpu_engine import SDFEngineGPU
from sdf_gpu.sdf_tool_models import cutter_ball

# Phase 15: Force Estimation
from sdf_gpu.force.force_bridge import ForceEstimatorBridge

# Phase 14: Viewer (with Phase 15 overlay)
from sdf_viewer.sdf_viewer_widget import SDFViewer


class ForceEstimationDemo(QtWidgets.QWidget):
    """
    Interactive demo showing real-time force estimation during machining.
    """
    
    def __init__(self):
        super().__init__()
        
        # Setup UI
        self.setWindowTitle("Phase 15: GPU Force Estimation Demo")
        self.resize(1200, 800)
        
        # Create layout
        layout = QtWidgets.QHBoxLayout()
        
        # Left panel: Controls and info
        control_panel = self._create_control_panel()
        layout.addWidget(control_panel, 1)
        
        # Right panel: 3D viewer
        self.viewer = SDFViewer()
        layout.addWidget(self.viewer, 3)
        
        self.setLayout(layout)
        
        # Initialize simulation
        self.engine = SDFEngineGPU(dim=(64, 64, 64), vox=1.0)
        self.force_bridge = ForceEstimatorBridge(self.engine)
        
        # Simulation state
        self.current_step = 0
        self.toolpath = []
        self.is_running = False
        
        # Timer for animation
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self._simulation_step)
        
    def _create_control_panel(self):
        """Create control panel with buttons and info display."""
        panel = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout()
        
        # Title
        title = QtWidgets.QLabel("<h2>Force Estimation</h2>")
        layout.addWidget(title)
        
        # Controls
        self.start_btn = QtWidgets.QPushButton("Start Simulation")
        self.start_btn.clicked.connect(self._start_simulation)
        layout.addWidget(self.start_btn)
        
        self.stop_btn = QtWidgets.QPushButton("Stop")
        self.stop_btn.clicked.connect(self._stop_simulation)
        self.stop_btn.setEnabled(False)
        layout.addWidget(self.stop_btn)
        
        self.reset_btn = QtWidgets.QPushButton("Reset")
        self.reset_btn.clicked.connect(self._reset_simulation)
        layout.addWidget(self.reset_btn)
        
        layout.addWidget(QtWidgets.QLabel("<hr>"))
        
        # Info display
        self.info_label = QtWidgets.QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setAlignment(QtCore.Qt.AlignTop)
        layout.addWidget(self.info_label)
        
        layout.addStretch()
        
        # Instructions
        instructions = QtWidgets.QLabel(
            "<b>Controls:</b><br>"
            "• Left drag: Orbit camera<br>"
            "• Right drag: Pan camera<br>"
            "• Wheel: Zoom<br>"
            "• R: Reset camera<br>"
            "• F: Toggle force overlay"
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        
        panel.setLayout(layout)
        panel.setMaximumWidth(350)
        
        return panel
        
    def _generate_toolpath(self):
        """Generate simple linear toolpath for demonstration."""
        # Linear plunge cut
        toolpath = []
        for z in range(35, 25, -1):
            toolpath.append(((32, 32, z), (0, 0, 1)))
        return toolpath
        
    def _start_simulation(self):
        """Start simulation."""
        if self.is_running:
            return
            
        # Generate toolpath
        self.toolpath = self._generate_toolpath()
        self.current_step = 0
        
        # Reset engine
        self.engine = SDFEngineGPU(dim=(64, 64, 64), vox=1.0)
        self.force_bridge = ForceEstimatorBridge(self.engine)
        
        # Update UI
        self.is_running = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        
        # Start timer (30 Hz)
        self.timer.start(33)
        
        print("✓ Simulation started")
        
    def _stop_simulation(self):
        """Stop simulation."""
        self.is_running = False
        self.timer.stop()
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        
        # Show statistics
        stats = self.force_bridge.get_statistics()
        print("\n=== Simulation Statistics ===")
        if stats:
            print(f"Force:      {stats['force']['mean']:.1f} ± {stats['force']['std']:.1f} N")
            print(f"            [{stats['force']['min']:.1f} - {stats['force']['max']:.1f}] N")
            print(f"Torque:     {stats['torque']['mean']:.3f} ± {stats['torque']['std']:.3f} N·m")
            print(f"Power:      {stats['power']['mean']:.1f} ± {stats['power']['std']:.1f} W")
            print(f"Engagement: {stats['engagement']['mean']*100:.1f}%")
        
        print("✓ Simulation stopped")
        
    def _reset_simulation(self):
        """Reset simulation."""
        self._stop_simulation()
        
        self.current_step = 0
        self.toolpath = []
        
        # Reset engine
        self.engine = SDFEngineGPU(dim=(64, 64, 64), vox=1.0)
        self.force_bridge = ForceEstimatorBridge(self.engine)
        
        # Update viewer
        sdf = self.engine.download()
        self.viewer.update_sdf(sdf)
        self.viewer.update_force_vector(np.zeros(3))
        
        self._update_info_display({
            "force_vec": np.zeros(3),
            "torque": 0.0,
            "engagement_pct": 0.0,
            "energy": 0.0,
            "contact_area": 0.0,
            "chip_thickness": 0.0
        })
        
        print("✓ Simulation reset")
        
    def _simulation_step(self):
        """Execute one simulation step."""
        if self.current_step >= len(self.toolpath):
            self._stop_simulation()
            return
            
        # Get current toolpath point
        pos, direction = self.toolpath[self.current_step]
        
        # Apply tool step
        cutter = cutter_ball(5.0)
        self.engine.step_tool(pos, direction, cutter)
        
        # Generate tool mask for force calculation
        tool_mask = self._generate_tool_mask(pos, cutter)
        
        # Compute forces
        feed_dir = np.array([0, 0, -1], dtype=np.float32)
        forces = self.force_bridge.evaluate(
            tool_mask, feed_dir,
            chip_load=0.04,
            spindle_rpm=10000,
            cutter_radius=5.0
        )
        
        # Update viewer
        sdf = self.engine.download()
        self.viewer.update_sdf(sdf)
        self.viewer.update_force_vector(forces)
        
        # Update info display
        self._update_info_display(forces)
        
        self.current_step += 1
        
    def _generate_tool_mask(self, pos, cutter_func):
        """Generate tool mask at given position."""
        dims = (64, 64, 64)
        x, y, z = np.meshgrid(
            np.arange(dims[0]),
            np.arange(dims[1]),
            np.arange(dims[2]),
            indexing='ij'
        )
        
        x = x - pos[0]
        y = y - pos[1]
        z = z - pos[2]
        
        tool_sdf = cutter_func(x, y, z)
        tool_mask = (tool_sdf < 0).astype(np.float32)
        
        return tool_mask
        
    def _update_info_display(self, forces):
        """Update info display with current force data."""
        force_vec = forces["force_vec"]
        force_mag = np.linalg.norm(force_vec)
        
        info_text = f"""
<b>Step:</b> {self.current_step} / {len(self.toolpath)}<br>
<br>
<b>Force Vector:</b><br>
Fx: {force_vec[0]:.2f} N<br>
Fy: {force_vec[1]:.2f} N<br>
Fz: {force_vec[2]:.2f} N<br>
Magnitude: {force_mag:.2f} N<br>
<br>
<b>Cutting Conditions:</b><br>
Torque: {forces['torque']:.3f} N·m<br>
Power: {forces['energy']:.1f} W<br>
Engagement: {forces['engagement_pct']*100:.1f}%<br>
Contact Area: {forces.get('contact_area', 0):.1f} mm²<br>
Chip Thickness: {forces.get('chip_thickness', 0):.3f} mm<br>
<br>
<b>Material Removal:</b><br>
Volume: {self.engine.get_volume():.1f} mm³
        """
        
        self.info_label.setText(info_text)


def main():
    """Run force estimation demo."""
    app = QtWidgets.QApplication(sys.argv)
    
    demo = ForceEstimationDemo()
    demo.show()
    
    print("=" * 60)
    print("Phase 15: GPU Force Estimation Demo")
    print("=" * 60)
    print("\nClick 'Start Simulation' to begin")
    print("Force vectors will be displayed as red arrows")
    print("\nPress 'F' to toggle force overlay")
    print("=" * 60)
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
