// SPDX-License-Identifier: LGPL-2.1-or-later
// Copyright (c) 2024 FreeCAD Multi-Axis Development Team
//
// Phase 12 – GPU Voxel Engine Stub (CPU Fallback)
// This is a minimal CPU implementation for testing.
// Replace with CUDA/OpenCL for GPU acceleration.

#include <vector>
#include <cstring>
#include <cmath>

static int DX, DY, DZ;
static float VOX;

static std::vector<unsigned char> stock;

extern "C" {

/**
 * Initialize voxel grid.
 * 
 * @param x Grid size in X dimension
 * @param y Grid size in Y dimension
 * @param z Grid size in Z dimension
 * @param vox Voxel size in mm
 */
void voxel_init(int x, int y, int z, float vox)
{
    DX = x;
    DY = y;
    DZ = z;
    VOX = vox;
    
    // Initialize stock as full (255 = material present)
    stock.assign(x * y * z, 255);
}

/**
 * Apply tool removal at position.
 * 
 * @param x Tool X position in mm
 * @param y Tool Y position in mm
 * @param z Tool Z position in mm
 * @param radius Tool radius in mm
 */
void voxel_step_tool(float x, float y, float z, float radius)
{
    // Convert world coordinates to voxel indices
    int cx = (int)(x / VOX);
    int cy = (int)(y / VOX);
    int cz = (int)(z / VOX);
    
    // Calculate voxel radius
    int voxel_radius = (int)(radius / VOX) + 1;
    
    // Simple CPU fallback: clear spherical region
    for (int i = -voxel_radius; i <= voxel_radius; i++) {
        for (int j = -voxel_radius; j <= voxel_radius; j++) {
            for (int k = -voxel_radius; k <= voxel_radius; k++) {
                int xx = cx + i;
                int yy = cy + j;
                int zz = cz + k;
                
                // Check bounds
                if (xx >= 0 && yy >= 0 && zz >= 0 &&
                    xx < DX && yy < DY && zz < DZ) {
                    
                    // Check if within sphere
                    float dist_sq = (float)(i*i + j*j + k*k);
                    float radius_sq = (radius / VOX) * (radius / VOX);
                    
                    if (dist_sq <= radius_sq) {
                        // Remove material (set to 0)
                        stock[xx + yy * DX + zz * DX * DY] = 0;
                    }
                }
            }
        }
    }
}

/**
 * Download voxel data from GPU to CPU.
 * 
 * @return Pointer to voxel data array
 */
unsigned char* voxel_download()
{
    return stock.data();
}

} // extern "C"
