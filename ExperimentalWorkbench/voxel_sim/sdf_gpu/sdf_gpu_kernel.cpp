// SPDX-License-Identifier: LGPL-2.1-or-later
// Copyright (c) 2024 FreeCAD Multi-Axis Development Team
//
// Phase 13 – GPU SDF Cutter Kernel (CPU Fallback)
// Implements Signed Distance Field operations for precise tool cutting.
// This is a CPU fallback - replace with CUDA/OpenCL for GPU acceleration.

#include <vector>
#include <cmath>
#include <cstring>
#include <algorithm>

static int DX, DY, DZ;
static float VOX;
static std::vector<float> SDF;

/**
 * Ball endmill SDF.
 * Returns signed distance to sphere.
 */
static inline float ball_sdf(float x, float y, float z, float r)
{
    return sqrtf(x*x + y*y + z*z) - r;
}

/**
 * Flat endmill SDF.
 * Returns signed distance to cylinder with flat end.
 */
static inline float flat_sdf(float x, float y, float z, float r, float flat)
{
    float d = sqrtf(x*x + y*y) - r;
    if (fabsf(z) < flat) {
        return d;
    }
    return fmaxf(d, fabsf(z) - flat);
}

/**
 * Bull-nose endmill SDF.
 * Returns signed distance to cylinder with rounded corner.
 */
static inline float bull_sdf(float x, float y, float z, float r, float cr)
{
    float qx = sqrtf(x*x + y*y) - (r - cr);
    return sqrtf(qx*qx + z*z) - cr;
}

/**
 * Apply 3D rotation to point (simplified - no orientation matrix yet).
 */
static inline void rotate_point(float& x, float& y, float& z,
                                float ox, float oy, float oz)
{
    // Stub: In production, apply full rotation matrix based on orientation vector
    // For now, assume vertical tool (no rotation)
}

extern "C" {

/**
 * Initialize SDF grid.
 * 
 * @param x Grid size in X dimension
 * @param y Grid size in Y dimension
 * @param z Grid size in Z dimension
 * @param vox Voxel size in mm
 */
void sdf_init(int x, int y, int z, float vox)
{
    DX = x;
    DY = y;
    DZ = z;
    VOX = vox;
    
    // Initialize SDF to large positive value (outside material)
    SDF.assign(x * y * z, 1e6f);
}

/**
 * Apply tool cutting operation using SDF.
 * 
 * @param px Tool position X (mm)
 * @param py Tool position Y (mm)
 * @param pz Tool position Z (mm)
 * @param ox Tool orientation X component
 * @param oy Tool orientation Y component
 * @param oz Tool orientation Z component
 * @param R Tool radius (mm)
 * @param F Flat length or corner radius (mm)
 * @param tool_type Tool type (0=ball, 1=flat, 2=bull)
 */
void sdf_step_tool(
    float px, float py, float pz,
    float ox, float oy, float oz,
    float R, float F, int tool_type
)
{
    // CPU fallback: oriented SDF subtract
    // In production, this would be a CUDA/OpenCL kernel
    
    for (int i = 0; i < DX; i++) {
        for (int j = 0; j < DY; j++) {
            for (int k = 0; k < DZ; k++) {
                // Convert voxel indices to world coordinates
                float vx = (i * VOX - px);
                float vy = (j * VOX - py);
                float vz = (k * VOX - pz);
                
                // Apply orientation (stub - no rotation yet)
                rotate_point(vx, vy, vz, ox, oy, oz);
                
                // Calculate SDF based on tool type
                float d = 0.0f;
                if (tool_type == 0) {
                    // Ball endmill
                    d = ball_sdf(vx, vy, vz, R);
                }
                else if (tool_type == 1) {
                    // Flat endmill
                    d = flat_sdf(vx, vy, vz, R, F);
                }
                else if (tool_type == 2) {
                    // Bull-nose endmill
                    d = bull_sdf(vx, vy, vz, R, F);
                }
                
                // Boolean subtract: take minimum SDF value
                int idx = i + j * DX + k * DX * DY;
                SDF[idx] = fminf(SDF[idx], d);
            }
        }
    }
}

/**
 * Download SDF data from GPU to CPU.
 * 
 * @return Pointer to SDF data array
 */
float* sdf_download()
{
    return SDF.data();
}

} // extern "C"
