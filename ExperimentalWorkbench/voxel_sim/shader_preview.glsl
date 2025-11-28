#version 330 core
// SPDX-License-Identifier: LGPL-2.1-or-later
// Phase 12 – GLSL Shader for Dynamic Voxel Preview

uniform sampler3D stockVolume;
uniform vec3 lightDir;
uniform float voxelScale;

out vec4 FragColor;

void main()
{
    // Sample voxel volume at fragment position
    vec3 coord = gl_FragCoord.xyz * voxelScale;
    float density = texture(stockVolume, coord).r;
    
    // Simple directional lighting
    float shade = pow(max(dot(normalize(lightDir), vec3(0, 0, 1)), 0.0), 1.5);
    
    // Output color with lighting
    FragColor = vec4(vec3(density) * shade, density);
}
