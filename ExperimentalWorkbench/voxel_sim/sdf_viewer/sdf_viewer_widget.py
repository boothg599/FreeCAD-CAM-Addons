"""
PySide2 + OpenGL widget for real-time ray-marched SDF visualization.
Supports camera orbit, pan, zoom, and live SDF updates from GPU engine.
"""

from PySide2 import QtWidgets, QtCore, QtGui
from PySide2.QtOpenGL import QGLWidget, QGLFormat
from OpenGL.GL import *
from OpenGL.GLU import *
import numpy as np
import os


class SDFViewer(QGLWidget):
    """OpenGL widget for ray-marched SDF visualization with SSAO and edge detection."""
    
    def __init__(self, parent=None):
        fmt = QGLFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QGLFormat.CoreProfile)
        fmt.setSampleBuffers(True)
        super().__init__(fmt, parent)
        
        self.shader_program = None
        self.tex_id = None
        self.sdf_data = None
        self.sdf_shape = (64, 64, 64)
        
        # Camera state
        self.camera = {
            "pos": np.array([0.5, 0.5, 1.5], dtype=np.float32),
            "rot": np.identity(4, dtype=np.float32),
            "dist": 3.0,
            "yaw": 0.0,
            "pitch": 0.0
        }
        
        # Rendering parameters
        self.voxel_scale = 1.0 / 64.0
        self.step_scale = 0.5
        self.max_dist = 10.0
        self.clip_plane = -1000.0
        
        # Mouse interaction
        self.last_mouse_pos = None
        self.setMouseTracking(True)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        
        # Force vector overlay (Phase 15)
        self.force_vec = np.zeros(3, dtype=np.float32)
        self.show_force_overlay = True
        
    def initializeGL(self):
        """Initialize OpenGL context and load shaders."""
        glClearColor(0.12, 0.12, 0.15, 1.0)
        glEnable(GL_DEPTH_TEST)
        
        self._load_shader()
        self._init_texture()
        
    def _load_shader(self):
        """Load and compile GLSL fragment shader."""
        shader_dir = os.path.dirname(os.path.abspath(__file__))
        frag_path = os.path.join(shader_dir, "raymarch_sdf.frag")
        
        if not os.path.exists(frag_path):
            print(f"⚠️ Shader not found: {frag_path}")
            return
            
        with open(frag_path, 'r') as f:
            frag_src = f.read()
        
        # Vertex shader (passthrough)
        vert_src = """
        #version 330 core
        layout(location = 0) in vec2 position;
        void main() {
            gl_Position = vec4(position, 0.0, 1.0);
        }
        """
        
        # Compile shaders
        vs = glCreateShader(GL_VERTEX_SHADER)
        glShaderSource(vs, vert_src)
        glCompileShader(vs)
        if not glGetShaderiv(vs, GL_COMPILE_STATUS):
            print("Vertex shader error:", glGetShaderInfoLog(vs).decode())
            return
            
        fs = glCreateShader(GL_FRAGMENT_SHADER)
        glShaderSource(fs, frag_src)
        glCompileShader(fs)
        if not glGetShaderiv(fs, GL_COMPILE_STATUS):
            print("Fragment shader error:", glGetShaderInfoLog(fs).decode())
            return
        
        # Link program
        self.shader_program = glCreateProgram()
        glAttachShader(self.shader_program, vs)
        glAttachShader(self.shader_program, fs)
        glLinkProgram(self.shader_program)
        
        if not glGetProgramiv(self.shader_program, GL_LINK_STATUS):
            print("Shader link error:", glGetProgramInfoLog(self.shader_program).decode())
            return
            
        glDeleteShader(vs)
        glDeleteShader(fs)
        
        print("✓ Shader compiled successfully")
        
    def _init_texture(self):
        """Initialize 3D texture for SDF data."""
        self.tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_3D, self.tex_id)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE)
        
    def update_sdf(self, sdf):
        """Update SDF texture with new data from GPU engine."""
        self.sdf_data = sdf.astype(np.float32)
        self.sdf_shape = sdf.shape
        self.voxel_scale = 1.0 / max(sdf.shape)
        
        glBindTexture(GL_TEXTURE_3D, self.tex_id)
        glTexImage3D(
            GL_TEXTURE_3D, 0, GL_R32F,
            sdf.shape[0], sdf.shape[1], sdf.shape[2],
            0, GL_RED, GL_FLOAT, self.sdf_data
        )
        
        self.update()
        
    def resizeGL(self, w, h):
        """Handle window resize."""
        glViewport(0, 0, w, h)
        
    def paintGL(self):
        """Render the SDF using ray marching."""
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        
        if self.shader_program is None or self.tex_id is None:
            return
            
        glUseProgram(self.shader_program)
        
        # Bind SDF texture
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_3D, self.tex_id)
        glUniform1i(glGetUniformLocation(self.shader_program, b"sdfTex"), 0)
        
        # Update camera rotation matrix
        self._update_camera_rotation()
        
        # Set uniforms
        glUniform3f(glGetUniformLocation(self.shader_program, b"camPos"), 
                    *self.camera["pos"])
        glUniformMatrix4fv(glGetUniformLocation(self.shader_program, b"camRot"),
                          1, GL_FALSE, self.camera["rot"])
        glUniform2f(glGetUniformLocation(self.shader_program, b"resolution"),
                    float(self.width()), float(self.height()))
        glUniform1f(glGetUniformLocation(self.shader_program, b"voxelScale"),
                    self.voxel_scale)
        glUniform1f(glGetUniformLocation(self.shader_program, b"stepScale"),
                    self.step_scale)
        glUniform1f(glGetUniformLocation(self.shader_program, b"maxDist"),
                    self.max_dist)
        glUniform1f(glGetUniformLocation(self.shader_program, b"clipPlane"),
                    self.clip_plane)
        
        # Draw fullscreen triangle
        glBegin(GL_TRIANGLES)
        glVertex2f(-1, -1)
        glVertex2f(3, -1)
        glVertex2f(-1, 3)
        glEnd()
        
        # Draw force vector overlay (Phase 15)
        if self.show_force_overlay and np.linalg.norm(self.force_vec) > 0.01:
            self._draw_force_overlay()
        
    def _update_camera_rotation(self):
        """Update camera rotation matrix from yaw/pitch."""
        yaw = self.camera["yaw"]
        pitch = self.camera["pitch"]
        
        # Rotation matrices
        cos_y, sin_y = np.cos(yaw), np.sin(yaw)
        cos_p, sin_p = np.cos(pitch), np.sin(pitch)
        
        rot_y = np.array([
            [cos_y, 0, sin_y, 0],
            [0, 1, 0, 0],
            [-sin_y, 0, cos_y, 0],
            [0, 0, 0, 1]
        ], dtype=np.float32)
        
        rot_p = np.array([
            [1, 0, 0, 0],
            [0, cos_p, -sin_p, 0],
            [0, sin_p, cos_p, 0],
            [0, 0, 0, 1]
        ], dtype=np.float32)
        
        self.camera["rot"] = rot_y @ rot_p
        
    def mousePressEvent(self, event):
        """Handle mouse press for camera control."""
        self.last_mouse_pos = event.pos()
        
    def mouseMoveEvent(self, event):
        """Handle mouse drag for camera orbit."""
        if self.last_mouse_pos is None:
            return
            
        if event.buttons() & QtCore.Qt.LeftButton:
            dx = event.x() - self.last_mouse_pos.x()
            dy = event.y() - self.last_mouse_pos.y()
            
            self.camera["yaw"] += dx * 0.01
            self.camera["pitch"] += dy * 0.01
            self.camera["pitch"] = np.clip(self.camera["pitch"], -np.pi/2, np.pi/2)
            
            self.update()
            
        elif event.buttons() & QtCore.Qt.RightButton:
            dx = event.x() - self.last_mouse_pos.x()
            dy = event.y() - self.last_mouse_pos.y()
            
            self.camera["pos"][0] -= dx * 0.001 * self.camera["dist"]
            self.camera["pos"][1] += dy * 0.001 * self.camera["dist"]
            
            self.update()
            
        self.last_mouse_pos = event.pos()
        
    def wheelEvent(self, event):
        """Handle mouse wheel for camera zoom."""
        delta = event.angleDelta().y()
        self.camera["dist"] *= 0.9 if delta > 0 else 1.1
        self.camera["dist"] = np.clip(self.camera["dist"], 0.5, 20.0)
        
        # Update camera position based on distance
        self.camera["pos"][2] = 0.5 + self.camera["dist"] * 0.5
        
        self.update()
        
    def keyPressEvent(self, event):
        """Handle keyboard input."""
        if event.key() == QtCore.Qt.Key_R:
            # Reset camera
            self.camera["pos"] = np.array([0.5, 0.5, 1.5], dtype=np.float32)
            self.camera["yaw"] = 0.0
            self.camera["pitch"] = 0.0
            self.camera["dist"] = 3.0
            self.update()
        elif event.key() == QtCore.Qt.Key_F:
            # Toggle force overlay
            self.show_force_overlay = not self.show_force_overlay
            self.update()
            
    def update_force_vector(self, force_vec):
        """
        Update force vector for overlay display (Phase 15).
        
        Args:
            force_vec: 3D force vector (N) or dict with 'force_vec' key
        """
        if isinstance(force_vec, dict):
            force_vec = force_vec.get("force_vec", np.zeros(3))
        self.force_vec = np.array(force_vec, dtype=np.float32)
        self.update()
        
    def _draw_force_overlay(self):
        """
        Draw force vector as 3D arrow overlay.
        Uses legacy OpenGL for simplicity.
        """
        # Disable shader for overlay
        glUseProgram(0)
        
        # Setup 3D projection
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        aspect = self.width() / max(self.height(), 1)
        gluPerspective(45.0, aspect, 0.1, 100.0)
        
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        # Apply camera transform
        gluLookAt(
            self.camera["pos"][0], self.camera["pos"][1], self.camera["pos"][2],
            0.5, 0.5, 0.5,  # Look at center
            0, 1, 0  # Up vector
        )
        
        # Draw force vector as arrow
        force_scale = 0.001  # Scale force to visible size
        force_scaled = self.force_vec * force_scale
        
        # Arrow origin (center of volume)
        origin = np.array([0.5, 0.5, 0.5])
        
        # Arrow tip
        tip = origin + force_scaled
        
        # Draw arrow shaft
        glLineWidth(3.0)
        glColor3f(1.0, 0.2, 0.2)  # Red
        glBegin(GL_LINES)
        glVertex3f(*origin)
        glVertex3f(*tip)
        glEnd()
        
        # Draw arrow head (cone)
        arrow_length = np.linalg.norm(force_scaled)
        if arrow_length > 0.01:
            glPushMatrix()
            glTranslatef(*tip)
            
            # Orient cone along force direction
            force_dir = force_scaled / arrow_length
            # Compute rotation to align with force direction
            # (simplified - just draw cone)
            
            glColor3f(1.0, 0.1, 0.1)
            # Simple cone approximation with lines
            cone_size = min(arrow_length * 0.2, 0.05)
            for i in range(8):
                angle = i * np.pi / 4
                x = cone_size * np.cos(angle)
                y = cone_size * np.sin(angle)
                glBegin(GL_LINES)
                glVertex3f(0, 0, 0)
                glVertex3f(x, y, -cone_size)
                glEnd()
            
            glPopMatrix()
        
        # Draw force magnitude label (text would require additional setup)
        # For now, just draw a small sphere at origin
        glColor3f(1.0, 1.0, 0.0)  # Yellow
        glPointSize(8.0)
        glBegin(GL_POINTS)
        glVertex3f(*origin)
        glEnd()
        
        # Restore matrices
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
