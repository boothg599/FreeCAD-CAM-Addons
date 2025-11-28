"""
GPU-accelerated cutter engagement force estimation for SDF-based machining.

Computes:
- Cutter contact points via SDF threshold
- Local surface normals via SDF gradient
- Chip thickness approximation from engagement
- Force vectors (Fx, Fy, Fz) based on cutting mechanics
- Torque estimate (N·m) from moment arm
- Energy deposition (J/s) for thermal simulation

Compatible with 3, 4, and 5-axis machining.
"""

import numpy as np


class GPUEngagementForces:
    """
    GPU-style cutter engagement estimator for SDF-based machining.
    
    Uses numerical gradient of SDF to compute surface normals,
    then applies empirical cutting force model based on:
    - Engagement percentage
    - Chip load (feed per tooth)
    - Material properties (hardness factor)
    """
    
    def __init__(self, material_hardness=1.0, specific_cutting_force=1200.0):
        """
        Args:
            material_hardness: Material hardness multiplier (1.0 = aluminum)
            specific_cutting_force: N/mm² (default: 1200 for aluminum)
        """
        self.material_hardness = material_hardness
        self.specific_cutting_force = specific_cutting_force
        
    def compute_gradient(self, sdf):
        """
        Compute 3D gradient of SDF using central differences.
        
        Returns:
            Tuple of (gx, gy, gz) gradient arrays
        """
        gx = np.gradient(sdf, axis=0)
        gy = np.gradient(sdf, axis=1)
        gz = np.gradient(sdf, axis=2)
        return gx, gy, gz
        
    def contact_mask(self, sdf, cutter_mask, threshold=0.0001):
        """
        Identify voxels in contact between cutter and workpiece.
        
        Args:
            sdf: Signed distance field (negative = inside material)
            cutter_mask: Binary mask of cutter volume
            threshold: SDF threshold for contact detection
            
        Returns:
            Boolean mask of contact voxels
        """
        # Contact occurs where SDF is near zero and cutter is present
        return (np.abs(sdf) < threshold) & (cutter_mask > 0.5)
        
    def compute_forces(self, sdf, cutter_mask, feed_dir, chip_load=0.04, 
                      spindle_rpm=10000, cutter_radius=5.0):
        """
        Compute cutting forces from SDF and cutter engagement.
        
        Args:
            sdf: Signed distance field array
            cutter_mask: Binary mask of cutter volume
            feed_dir: Feed direction vector (3D)
            chip_load: Feed per tooth in mm (default: 0.04)
            spindle_rpm: Spindle speed in RPM (default: 10000)
            cutter_radius: Cutter radius in mm (default: 5.0)
            
        Returns:
            Dictionary with:
                - force_vec: 3D force vector (N)
                - torque: Spindle torque (N·m)
                - engagement_pct: Percentage of cutter engaged (0-1)
                - energy: Power dissipation (W)
                - contact_area: Contact area (mm²)
                - chip_thickness: Average chip thickness (mm)
        """
        # Compute SDF gradient for surface normals
        gx, gy, gz = self.compute_gradient(sdf)
        
        # Identify contact voxels
        mask = self.contact_mask(sdf, cutter_mask)
        
        # Stack gradients into normal vectors
        normals = np.stack([gx, gy, gz], axis=-1)
        
        # Normalize (avoid division by zero)
        norm_magnitude = np.linalg.norm(normals, axis=-1, keepdims=True)
        normals = normals / np.maximum(norm_magnitude, 1e-8)
        
        # Extract engaged normals
        engaged_normals = normals[mask]
        
        if engaged_normals.size == 0:
            # No engagement
            return {
                "force_vec": np.zeros(3),
                "torque": 0.0,
                "engagement_pct": 0.0,
                "energy": 0.0,
                "contact_area": 0.0,
                "chip_thickness": 0.0
            }
            
        # Average normal direction (surface orientation)
        avg_normal = engaged_normals.mean(axis=0)
        avg_normal = avg_normal / np.maximum(np.linalg.norm(avg_normal), 1e-8)
        
        # Engagement percentage
        total_cutter_voxels = np.sum(cutter_mask > 0.5)
        engaged_voxels = np.sum(mask)
        engagement_pct = engaged_voxels / max(total_cutter_voxels, 1)
        
        # Contact area (mm²) - approximate from voxel count
        voxel_area = 1.0  # Assume 1mm voxels
        contact_area = engaged_voxels * voxel_area
        
        # Chip thickness from feed and engagement
        chip_thickness = chip_load * engagement_pct
        
        # Cutting force model: F = Ks * A * h
        # Ks = specific cutting force (N/mm²)
        # A = contact area (mm²)
        # h = chip thickness (mm)
        cutting_force_magnitude = (
            self.specific_cutting_force * 
            self.material_hardness *
            contact_area * 
            chip_thickness
        )
        
        # Force direction: combination of normal and feed direction
        # Tangential component (feed direction)
        feed_dir_norm = np.array(feed_dir) / np.maximum(np.linalg.norm(feed_dir), 1e-8)
        
        # Force components:
        # - 70% tangential (cutting direction)
        # - 30% normal (thrust/radial)
        tangential_force = 0.7 * cutting_force_magnitude * feed_dir_norm
        normal_force = 0.3 * cutting_force_magnitude * avg_normal
        
        force_vec = tangential_force + normal_force
        
        # Torque calculation: T = F × r
        # Use perpendicular component of force
        force_magnitude = np.linalg.norm(force_vec)
        torque = force_magnitude * cutter_radius * 0.001  # Convert mm to m
        
        # Power calculation: P = T × ω
        # ω = 2π × RPM / 60
        angular_velocity = 2 * np.pi * spindle_rpm / 60.0
        energy = torque * angular_velocity  # Watts
        
        return {
            "force_vec": force_vec,
            "torque": float(torque),
            "engagement_pct": float(engagement_pct),
            "energy": float(energy),
            "contact_area": float(contact_area),
            "chip_thickness": float(chip_thickness)
        }
        
    def compute_energy_field(self, sdf, cutter_mask, feed_dir, chip_load=0.04):
        """
        Compute voxel-wise energy deposition field for thermal simulation.
        
        Args:
            sdf: Signed distance field
            cutter_mask: Binary mask of cutter volume
            feed_dir: Feed direction vector
            chip_load: Feed per tooth in mm
            
        Returns:
            3D array of energy deposition (J/mm³)
        """
        # Compute gradient
        gx, gy, gz = self.compute_gradient(sdf)
        
        # Contact mask
        mask = self.contact_mask(sdf, cutter_mask)
        
        # Energy field (proportional to gradient magnitude at contact)
        gradient_magnitude = np.sqrt(gx**2 + gy**2 + gz**2)
        
        # Energy deposition at contact points
        energy_field = np.zeros_like(sdf)
        energy_field[mask] = gradient_magnitude[mask] * chip_load * 100.0
        
        return energy_field
        
    def compute_multi_axis_forces(self, sdf, cutter_mask, tool_axis, feed_dir, 
                                  chip_load=0.04, spindle_rpm=10000, cutter_radius=5.0):
        """
        Compute forces for 4/5-axis machining with arbitrary tool orientation.
        
        Args:
            sdf: Signed distance field
            cutter_mask: Binary mask of cutter volume
            tool_axis: Tool axis direction (3D unit vector)
            feed_dir: Feed direction vector (3D)
            chip_load: Feed per tooth in mm
            spindle_rpm: Spindle speed in RPM
            cutter_radius: Cutter radius in mm
            
        Returns:
            Dictionary with force components in tool coordinate system
        """
        # Compute forces in world coordinates
        forces = self.compute_forces(sdf, cutter_mask, feed_dir, 
                                     chip_load, spindle_rpm, cutter_radius)
        
        # Transform to tool coordinate system
        tool_axis_norm = np.array(tool_axis) / np.maximum(np.linalg.norm(tool_axis), 1e-8)
        
        # Axial force (along tool axis)
        force_vec = forces["force_vec"]
        axial_force = np.dot(force_vec, tool_axis_norm)
        
        # Radial force (perpendicular to tool axis)
        radial_force_vec = force_vec - axial_force * tool_axis_norm
        radial_force = np.linalg.norm(radial_force_vec)
        
        # Add to results
        forces["axial_force"] = float(axial_force)
        forces["radial_force"] = float(radial_force)
        forces["tool_axis"] = tool_axis_norm
        
        return forces
