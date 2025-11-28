"""
Force estimation bridge connecting Phase 13 SDF engine to Phase 15 force model.

Provides high-level interface for:
- Real-time force estimation during toolpath simulation
- Cutter engagement analysis
- Torque and power monitoring
- Energy field generation for thermal simulation
"""

import numpy as np
from .force_kernel import GPUEngagementForces


class ForceEstimatorBridge:
    """
    Bridges SDFEngineGPU (Phase 13) with GPUEngagementForces (Phase 15).
    
    Provides convenient interface for force estimation during simulation.
    """
    
    def __init__(self, sdf_engine, material_hardness=1.0, specific_cutting_force=1200.0):
        """
        Args:
            sdf_engine: SDFEngineGPU instance from Phase 13
            material_hardness: Material hardness multiplier (1.0 = aluminum)
            specific_cutting_force: N/mm² (default: 1200 for aluminum)
        """
        self.sdf_engine = sdf_engine
        self.force_kernel = GPUEngagementForces(material_hardness, specific_cutting_force)
        self.force_history = []
        
    def evaluate(self, tool_mask, feed_dir, chip_load=0.04, 
                spindle_rpm=10000, cutter_radius=5.0):
        """
        Evaluate cutting forces for current SDF state.
        
        Args:
            tool_mask: Binary mask of cutter volume (3D array)
            feed_dir: Feed direction vector (3D)
            chip_load: Feed per tooth in mm
            spindle_rpm: Spindle speed in RPM
            cutter_radius: Cutter radius in mm
            
        Returns:
            Dictionary with force estimation results
        """
        # Download current SDF from GPU engine
        sdf = self.sdf_engine.download()
        
        # Compute forces
        forces = self.force_kernel.compute_forces(
            sdf, tool_mask, feed_dir, 
            chip_load, spindle_rpm, cutter_radius
        )
        
        # Store in history
        self.force_history.append(forces)
        
        return forces
        
    def evaluate_multi_axis(self, tool_mask, tool_axis, feed_dir, 
                           chip_load=0.04, spindle_rpm=10000, cutter_radius=5.0):
        """
        Evaluate forces for 4/5-axis machining with arbitrary tool orientation.
        
        Args:
            tool_mask: Binary mask of cutter volume
            tool_axis: Tool axis direction (3D unit vector)
            feed_dir: Feed direction vector (3D)
            chip_load: Feed per tooth in mm
            spindle_rpm: Spindle speed in RPM
            cutter_radius: Cutter radius in mm
            
        Returns:
            Dictionary with force components in tool coordinate system
        """
        sdf = self.sdf_engine.download()
        
        forces = self.force_kernel.compute_multi_axis_forces(
            sdf, tool_mask, tool_axis, feed_dir,
            chip_load, spindle_rpm, cutter_radius
        )
        
        self.force_history.append(forces)
        
        return forces
        
    def get_energy_field(self, tool_mask, feed_dir, chip_load=0.04):
        """
        Get voxel-wise energy deposition field for thermal simulation.
        
        Args:
            tool_mask: Binary mask of cutter volume
            feed_dir: Feed direction vector
            chip_load: Feed per tooth in mm
            
        Returns:
            3D array of energy deposition (J/mm³)
        """
        sdf = self.sdf_engine.download()
        return self.force_kernel.compute_energy_field(sdf, tool_mask, feed_dir, chip_load)
        
    def get_force_history(self):
        """
        Get history of force measurements.
        
        Returns:
            List of force dictionaries
        """
        return self.force_history
        
    def clear_history(self):
        """Clear force history."""
        self.force_history = []
        
    def get_statistics(self):
        """
        Compute statistics over force history.
        
        Returns:
            Dictionary with min/max/mean/std for each metric
        """
        if not self.force_history:
            return {}
            
        # Extract time series
        force_magnitudes = [np.linalg.norm(f["force_vec"]) for f in self.force_history]
        torques = [f["torque"] for f in self.force_history]
        engagements = [f["engagement_pct"] for f in self.force_history]
        energies = [f["energy"] for f in self.force_history]
        
        return {
            "force": {
                "min": float(np.min(force_magnitudes)),
                "max": float(np.max(force_magnitudes)),
                "mean": float(np.mean(force_magnitudes)),
                "std": float(np.std(force_magnitudes))
            },
            "torque": {
                "min": float(np.min(torques)),
                "max": float(np.max(torques)),
                "mean": float(np.mean(torques)),
                "std": float(np.std(torques))
            },
            "engagement": {
                "min": float(np.min(engagements)),
                "max": float(np.max(engagements)),
                "mean": float(np.mean(engagements)),
                "std": float(np.std(engagements))
            },
            "power": {
                "min": float(np.min(energies)),
                "max": float(np.max(energies)),
                "mean": float(np.mean(energies)),
                "std": float(np.std(energies))
            }
        }
        
    def export_history_csv(self, filepath):
        """
        Export force history to CSV file.
        
        Args:
            filepath: Output CSV file path
        """
        if not self.force_history:
            print("⚠️ No force history to export")
            return
            
        import csv
        
        with open(filepath, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # Header
            writer.writerow([
                'step', 'force_x', 'force_y', 'force_z', 'force_magnitude',
                'torque', 'engagement_pct', 'power', 'contact_area', 'chip_thickness'
            ])
            
            # Data
            for i, forces in enumerate(self.force_history):
                fv = forces["force_vec"]
                writer.writerow([
                    i,
                    float(fv[0]), float(fv[1]), float(fv[2]),
                    float(np.linalg.norm(fv)),
                    forces["torque"],
                    forces["engagement_pct"],
                    forces["energy"],
                    forces.get("contact_area", 0.0),
                    forces.get("chip_thickness", 0.0)
                ])
                
        print(f"✓ Exported {len(self.force_history)} force measurements to {filepath}")


class ToolpathForceAnalyzer:
    """
    Analyze forces over entire toolpath before execution.
    Useful for optimization and collision detection.
    """
    
    def __init__(self, sdf_engine, force_bridge):
        """
        Args:
            sdf_engine: SDFEngineGPU instance
            force_bridge: ForceEstimatorBridge instance
        """
        self.sdf_engine = sdf_engine
        self.force_bridge = force_bridge
        
    def analyze_toolpath(self, toolpath, cutter_func, chip_load=0.04, 
                        spindle_rpm=10000, cutter_radius=5.0):
        """
        Simulate entire toolpath and collect force data.
        
        Args:
            toolpath: List of (position, direction) tuples
            cutter_func: SDF cutter function
            chip_load: Feed per tooth in mm
            spindle_rpm: Spindle speed in RPM
            cutter_radius: Cutter radius in mm
            
        Returns:
            Dictionary with analysis results
        """
        self.force_bridge.clear_history()
        
        print(f"Analyzing toolpath with {len(toolpath)} steps...")
        
        for i, (pos, direction) in enumerate(toolpath):
            # Apply tool step
            self.sdf_engine.step_tool(pos, direction, cutter_func)
            
            # Generate tool mask (simplified - use cutter function)
            tool_mask = self._generate_tool_mask(pos, cutter_func)
            
            # Evaluate forces
            feed_dir = np.array(direction, dtype=np.float32)
            self.force_bridge.evaluate(
                tool_mask, feed_dir, chip_load, spindle_rpm, cutter_radius
            )
            
            if (i + 1) % 10 == 0:
                print(f"  Analyzed {i+1}/{len(toolpath)} steps")
                
        # Get statistics
        stats = self.force_bridge.get_statistics()
        
        print("✓ Toolpath analysis complete")
        
        return {
            "statistics": stats,
            "history": self.force_bridge.get_force_history(),
            "total_steps": len(toolpath)
        }
        
    def _generate_tool_mask(self, pos, cutter_func):
        """
        Generate tool mask at given position.
        Simplified version - creates mask from cutter SDF.
        """
        # Get SDF dimensions
        sdf = self.sdf_engine.download()
        dims = sdf.shape
        
        # Create coordinate grid
        x, y, z = np.meshgrid(
            np.arange(dims[0]),
            np.arange(dims[1]),
            np.arange(dims[2]),
            indexing='ij'
        )
        
        # Offset by tool position
        x = x - pos[0]
        y = y - pos[1]
        z = z - pos[2]
        
        # Evaluate cutter SDF
        tool_sdf = cutter_func(x, y, z)
        
        # Binary mask (inside cutter)
        tool_mask = (tool_sdf < 0).astype(np.float32)
        
        return tool_mask
