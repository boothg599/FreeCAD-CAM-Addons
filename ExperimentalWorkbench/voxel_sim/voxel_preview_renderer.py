#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2024 FreeCAD Multi-Axis Development Team

"""
Phase 12 – Python OpenGL Preview Renderer
"""

import numpy as np

try:
    from OpenGL.GL import *
    from OpenGL.GL.shaders import compileProgram, compileShader
    OPENGL_AVAILABLE = True
except ImportError:
    OPENGL_AVAILABLE = False
    print("⚠ OpenGL not available - preview rendering disabled")


class VoxelPreviewRenderer:
    """
    OpenGL-based voxel volume renderer.
    
    Uses GLSL shaders for real-time visualization of voxel stock.
    """
    
    def __init__(self, glsl_path):
        """
        Initialize OpenGL renderer.
        
        Args:
            glsl_path: Path to GLSL shader file
        """
        if not OPENGL_AVAILABLE:
            raise ImportError("OpenGL not available")
        
        # Load shader source
        with open(glsl_path) as f:
            self.shader_src = f.read()
        
        # Compile shader program
        try:
            self.program = compileProgram(
                compileShader(self.shader_src, GL_FRAGMENT_SHADER)
            )
        except Exception as e:
            print(f"⚠ Shader compilation failed: {e}")
            self.program = None
        
        # Create 3D texture
        self.volume_tex = glGenTextures(1)
        
        print("✓ OpenGL voxel renderer initialized")
    
    def upload_volume(self, volume_3d):
        """
        Upload voxel volume to GPU texture.
        
        Args:
            volume_3d: 3D numpy array of voxel data
        """
        if not OPENGL_AVAILABLE or self.program is None:
            return
        
        glBindTexture(GL_TEXTURE_3D, self.volume_tex)
        
        # Set texture parameters
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE)
        
        # Upload texture data
        glTexImage3D(
            GL_TEXTURE_3D, 0, GL_RED,
            volume_3d.shape[0],
            volume_3d.shape[1],
            volume_3d.shape[2],
            0,
            GL_RED, GL_UNSIGNED_BYTE, volume_3d
        )
    
    def draw(self):
        """Draw voxel volume using shader."""
        if not OPENGL_AVAILABLE or self.program is None:
            return
        
        glUseProgram(self.program)
        glBindTexture(GL_TEXTURE_3D, self.volume_tex)
        
        # Draw full-screen quad
        glDrawArrays(GL_TRIANGLES, 0, 6)
