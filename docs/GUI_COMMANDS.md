# GUI Commands Reference

## Overview

The FreeCAD CAM Experimental Workbench provides GUI commands for adaptive toolpath generation, collision detection, and advanced visualization.

---

## Command List

### Adaptive Toolpath Commands

1. **Generate Adaptive Toolpath** - Create adaptive toolpaths
2. **Optimize Scallop Height** - Optimize step-down for target scallop
3. **Export Toolpath OBJ** - Export toolpath to OBJ file

### Collision Detection Commands

4. **Check Collisions** - Run collision detection
5. **Show Collision Zones** - Visualize collision areas
6. **Fix Collisions** - Automatic collision avoidance

### Visualization Commands

7. **Toolpath Preview** - 3D toolpath visualization
8. **Machine Status** - Display machine state
9. **GPU Status** - Monitor GPU usage

### Experimental 5-Axis Commands

10. **5-Axis Surface** - Generate 5-axis surface toolpath
11. **Tool Orientation** - Adjust tool lead/tilt angles
12. **Collision Avoidance** - Automatic tool orientation adjustment

---

## Adaptive Toolpath Commands

### 1. Generate Adaptive Toolpath

**Menu:** CAM → Experimental → Adaptive Toolpath  
**Toolbar:** Experimental CAM Toolbar → Adaptive Toolpath Icon  
**Shortcut:** Ctrl+Shift+A

#### Description

Generate adaptive toolpaths with scallop-height optimization and collision detection.

#### Usage

1. **Select Part**
   - Select the part to machine in the 3D view
   - Or select a face/surface

2. **Open Command**
   - Click "Adaptive Toolpath" button
   - Or use menu: CAM → Experimental → Adaptive Toolpath

3. **Configure Parameters**

   **Strategy Tab:**
   - **Strategy:** constant_z, spiral, or adaptive
   - **Step-Down:** Vertical step between passes (mm)
   - **Step-Over:** Horizontal step between passes (mm)
   - **Target Scallop:** Target scallop height for adaptive (mm)

   **Tool Tab:**
   - **Tool Diameter:** Tool diameter (mm)
   - **Tool Type:** Endmill, ball, or bull nose
   - **Flute Count:** Number of flutes

   **Machine Tab:**
   - **Machine:** Select machine configuration
   - **Work Envelope:** Display work envelope
   - **Collision Detection:** Enable/disable

   **Advanced Tab:**
   - **Fast Mode:** Enable fast generation (less accurate)
   - **Resolution:** Voxel resolution (mm)
   - **Optimization:** Enable scallop optimization

4. **Generate**
   - Click "Generate" button
   - Progress bar shows generation status
   - Preview appears in 3D view

5. **Review Results**
   - **Pass Count:** Number of passes generated
   - **Total Length:** Total toolpath length
   - **Estimated Time:** Machining time estimate
   - **Collisions:** Number of collision warnings

#### Example

```python
# Python API equivalent
from ExperimentalWorkbench.PathGenerator import AdaptiveToolpathKernel

kernel = AdaptiveToolpathKernel(
    machine_config=machine.get_config(),
    tool_diameter=6.0
)

passes = kernel.generate_passes(
    stock_bounds=(0, 0, 0, 100, 100, 50),
    strategy="adaptive",
    step_down=5.0,
    step_over=3.0,
    target_scallop=0.01
)
```

---

### 2. Optimize Scallop Height

**Menu:** CAM → Experimental → Optimize Scallop  
**Toolbar:** Experimental CAM Toolbar → Optimize Icon

#### Description

Optimize step-down values to achieve target scallop height across the part.

#### Usage

1. **Select Toolpath**
   - Select existing adaptive toolpath

2. **Open Command**
   - Click "Optimize Scallop" button

3. **Configure**
   - **Target Scallop:** Desired scallop height (mm)
   - **Tolerance:** Acceptable deviation (mm)
   - **Max Iterations:** Maximum optimization iterations

4. **Optimize**
   - Click "Optimize" button
   - Algorithm adjusts step-down values
   - Preview shows optimized toolpath

5. **Review**
   - **Scallop Map:** Color-coded scallop height visualization
   - **Min/Max Scallop:** Scallop height range
   - **Pass Count:** Number of passes after optimization

---

### 3. Export Toolpath OBJ

**Menu:** CAM → Experimental → Export OBJ  
**Toolbar:** Experimental CAM Toolbar → Export Icon  
**Shortcut:** Ctrl+Shift+E

#### Description

Export toolpath to OBJ file for external visualization.

#### Usage

1. **Select Toolpath**
   - Select toolpath to export

2. **Open Command**
   - Click "Export OBJ" button

3. **Configure**
   - **File Name:** Output file name
   - **Include Collisions:** Highlight collision zones
   - **Include Tool Orientation:** Show tool orientation (5-axis)
   - **Line Width:** Line width in OBJ file

4. **Export**
   - Click "Export" button
   - OBJ file is saved

5. **View**
   - Open in MeshLab, Blender, or online viewer
   - Green lines = safe toolpath
   - Red lines = collision zones

#### Example

```python
# Python API equivalent
kernel.export_obj(
    "toolpath.obj",
    highlight_collisions=True,
    include_tool_orientation=True
)
```

---

## Collision Detection Commands

### 4. Check Collisions

**Menu:** CAM → Experimental → Check Collisions  
**Toolbar:** Experimental CAM Toolbar → Collision Icon  
**Shortcut:** Ctrl+Shift+C

#### Description

Run collision detection on selected toolpath.

#### Usage

1. **Select Toolpath**
   - Select toolpath to check

2. **Open Command**
   - Click "Check Collisions" button

3. **Configure**
   - **Machine:** Select machine configuration
   - **Tolerance:** Collision detection tolerance (mm)
   - **Check Types:** Work envelope, fixture, holder, spindle

4. **Check**
   - Click "Check" button
   - Progress bar shows checking status

5. **Review Results**
   - **Collision List:** List of detected collisions
   - **Collision Type:** Type of each collision
   - **Line Number:** G-code line number
   - **Position:** XYZ position of collision

#### Example

```python
# Python API equivalent
from CAM.Path.PathSimulator import CollisionEngine

collision = CollisionEngine()
collision.load_machine(machine_config)
collision.load_toolpath(toolpath)

collisions = collision.detect()
for c in collisions:
    print(f"Line {c.line}: {c.type} at {c.position}")
```

---

### 5. Show Collision Zones

**Menu:** CAM → Experimental → Show Collision Zones  
**Toolbar:** Experimental CAM Toolbar → Zones Icon

#### Description

Visualize collision zones in 3D view.

#### Usage

1. **Select Toolpath**
   - Select toolpath with collisions

2. **Open Command**
   - Click "Show Collision Zones" button

3. **Visualization**
   - Red zones = collision areas
   - Yellow zones = warning areas
   - Green zones = safe areas

4. **Interact**
   - Click zone to see details
   - Hover for collision type
   - Right-click for fix options

---

### 6. Fix Collisions

**Menu:** CAM → Experimental → Fix Collisions  
**Toolbar:** Experimental CAM Toolbar → Fix Icon

#### Description

Automatically adjust toolpath to avoid collisions.

#### Usage

1. **Select Toolpath**
   - Select toolpath with collisions

2. **Open Command**
   - Click "Fix Collisions" button

3. **Configure**
   - **Fix Method:** Adjust Z, adjust orientation, or skip
   - **Safety Margin:** Additional clearance (mm)
   - **Max Adjustment:** Maximum adjustment allowed

4. **Fix**
   - Click "Fix" button
   - Algorithm adjusts toolpath
   - Preview shows fixed toolpath

5. **Review**
   - **Collisions Fixed:** Number of collisions resolved
   - **Remaining Collisions:** Collisions that couldn't be fixed
   - **Toolpath Changes:** Summary of adjustments

---

## Visualization Commands

### 7. Toolpath Preview

**Menu:** CAM → Experimental → Toolpath Preview  
**Toolbar:** Experimental CAM Toolbar → Preview Icon  
**Shortcut:** Ctrl+Shift+P

#### Description

Interactive 3D toolpath visualization with animation.

#### Usage

1. **Select Toolpath**
   - Select toolpath to preview

2. **Open Command**
   - Click "Toolpath Preview" button

3. **Preview Window**
   - **3D View:** Interactive 3D visualization
   - **Timeline:** Scrub through toolpath
   - **Controls:** Play, pause, speed control

4. **Features**
   - **Color Coding:** Feed moves (blue), rapid moves (green), collisions (red)
   - **Tool Visualization:** Show tool at current position
   - **Material Removal:** Show material being removed
   - **Animation:** Animate toolpath execution

5. **Export**
   - **Screenshot:** Save current view as image
   - **Video:** Export animation as video
   - **OBJ:** Export toolpath as OBJ file

---

### 8. Machine Status

**Menu:** CAM → Experimental → Machine Status  
**Toolbar:** Experimental CAM Toolbar → Status Icon

#### Description

Display real-time machine status and telemetry.

#### Usage

1. **Open Command**
   - Click "Machine Status" button

2. **Status Panel**
   - **Position:** Current XYZ position
   - **Axis Limits:** Visual representation of axis limits
   - **Spindle:** Spindle speed and status
   - **Feed Rate:** Current feed rate
   - **Coolant:** Coolant status

3. **Features**
   - **Real-time Updates:** Updates every 100ms
   - **Limit Warnings:** Highlights when near limits
   - **History Graph:** Shows position history

---

### 9. GPU Status

**Menu:** CAM → Experimental → GPU Status  
**Toolbar:** Experimental CAM Toolbar → GPU Icon

#### Description

Monitor GPU usage and performance.

#### Usage

1. **Open Command**
   - Click "GPU Status" button

2. **GPU Panel**
   - **GPU Name:** GPU model
   - **Memory:** Used/total memory
   - **Utilization:** GPU utilization percentage
   - **Temperature:** GPU temperature
   - **Performance:** Current performance metrics

3. **Features**
   - **Multi-GPU:** Shows all available GPUs
   - **History Graph:** GPU usage over time
   - **Warnings:** Alerts for high temperature or memory

---

## Experimental 5-Axis Commands

### 10. 5-Axis Surface

**Menu:** CAM → Experimental → 5-Axis Surface  
**Toolbar:** Experimental CAM Toolbar → 5-Axis Icon

#### Description

Generate 5-axis surface machining toolpath.

#### Usage

1. **Select Surface**
   - Select surface to machine

2. **Open Command**
   - Click "5-Axis Surface" button

3. **Configure**
   - **Machine:** Select 5-axis machine
   - **Strategy:** Simultaneous or indexed
   - **Lead Angle:** Tool lead angle (degrees)
   - **Tilt Angle:** Tool tilt angle (degrees)
   - **Step-Over:** Step-over distance (mm)

4. **Generate**
   - Click "Generate" button
   - Preview shows 5-axis toolpath with tool orientation

5. **Review**
   - **Pass Count:** Number of passes
   - **Tool Orientation:** Visual representation of tool angles
   - **Collisions:** Collision warnings

---

### 11. Tool Orientation

**Menu:** CAM → Experimental → Tool Orientation  
**Toolbar:** Experimental CAM Toolbar → Orientation Icon

#### Description

Adjust tool lead and tilt angles for 5-axis machining.

#### Usage

1. **Select Toolpath**
   - Select 5-axis toolpath

2. **Open Command**
   - Click "Tool Orientation" button

3. **Adjust**
   - **Lead Angle:** Drag slider or enter value
   - **Tilt Angle:** Drag slider or enter value
   - **Preview:** Real-time preview of tool orientation

4. **Apply**
   - Click "Apply" button
   - Toolpath is updated with new orientation

---

### 12. Collision Avoidance

**Menu:** CAM → Experimental → Collision Avoidance  
**Toolbar:** Experimental CAM Toolbar → Avoidance Icon

#### Description

Automatically adjust tool orientation to avoid collisions.

#### Usage

1. **Select Toolpath**
   - Select 5-axis toolpath with collisions

2. **Open Command**
   - Click "Collision Avoidance" button

3. **Configure**
   - **Method:** Adjust lead, adjust tilt, or both
   - **Max Adjustment:** Maximum angle adjustment (degrees)
   - **Safety Margin:** Additional clearance (mm)

4. **Optimize**
   - Click "Optimize" button
   - Algorithm adjusts tool orientation
   - Preview shows optimized toolpath

5. **Review**
   - **Collisions Avoided:** Number of collisions resolved
   - **Orientation Changes:** Summary of angle adjustments
   - **Remaining Collisions:** Collisions that couldn't be avoided

---

## Keyboard Shortcuts

| Shortcut | Command |
|----------|---------|
| Ctrl+Shift+A | Generate Adaptive Toolpath |
| Ctrl+Shift+C | Check Collisions |
| Ctrl+Shift+E | Export Toolpath OBJ |
| Ctrl+Shift+P | Toolpath Preview |
| Ctrl+Shift+S | Machine Status |
| Ctrl+Shift+G | GPU Status |
| Ctrl+Shift+5 | 5-Axis Surface |

---

## Toolbar Layout

```
┌─────────────────────────────────────────────────────────────┐
│ Experimental CAM Toolbar                                     │
├─────────────────────────────────────────────────────────────┤
│ [Adaptive] [Optimize] [Export] │ [Collision] [Zones] [Fix] │
│ [Preview] [Status] [GPU] │ [5-Axis] [Orient] [Avoid]       │
└─────────────────────────────────────────────────────────────┘
```

---

## Menu Structure

```
CAM
└── Experimental
    ├── Adaptive Toolpath
    │   ├── Generate Adaptive Toolpath
    │   ├── Optimize Scallop Height
    │   └── Export Toolpath OBJ
    │
    ├── Collision Detection
    │   ├── Check Collisions
    │   ├── Show Collision Zones
    │   └── Fix Collisions
    │
    ├── Visualization
    │   ├── Toolpath Preview
    │   ├── Machine Status
    │   └── GPU Status
    │
    └── 5-Axis
        ├── 5-Axis Surface
        ├── Tool Orientation
        └── Collision Avoidance
```

---

## Tips and Tricks

### Performance Optimization

1. **Use Fast Mode** for quick previews
2. **Reduce Resolution** for large parts
3. **Disable Collision Detection** during initial generation
4. **Use Constant-Z Strategy** for faster generation

### Collision Detection

1. **Check Early** - Run collision detection before post-processing
2. **Use Visualization** - Visual feedback helps identify issues
3. **Adjust Tolerance** - Increase tolerance for faster checking
4. **Fix Automatically** - Use automatic collision avoidance

### 5-Axis Machining

1. **Start with Small Angles** - Begin with 5-10° lead/tilt
2. **Check Axis Limits** - Ensure angles are within machine limits
3. **Use Collision Avoidance** - Let algorithm optimize orientation
4. **Preview Carefully** - Verify tool orientation before machining

---

## Troubleshooting

### Command Not Available

**Problem:** Command is grayed out or not available

**Solutions:**
- Ensure part is selected
- Check FreeCAD version (0.21+ required)
- Verify experimental workbench is installed
- Check if GPU features are available

### Slow Performance

**Problem:** Command takes too long to execute

**Solutions:**
- Enable fast mode
- Reduce resolution
- Use simpler strategy
- Disable collision detection
- Close other applications

### Collision Detection Issues

**Problem:** Collisions not detected or false positives

**Solutions:**
- Adjust tolerance
- Check machine configuration
- Verify work envelope
- Update collision engine

---

## See Also

- [Adaptive Toolpath Guide](ADAPTIVE_TOOLPATH.md)
- [Experimental 5-Axis Guide](EXPERIMENTAL_5AXIS.md)
- [OBJ Export Guide](OBJ_EXPORT.md)
- [API Reference](API_PATHGENERATOR.md)

---

**Version:** 1.0.0  
**Last Updated:** 2024-11-23  
**Status:** Production Ready
