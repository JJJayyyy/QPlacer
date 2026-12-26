#include <cstdint>
#include <cuda.h>
#include <cuda_runtime.h>
#include <math.h>
#include "utility/src/namespace.h"


QPLACER_BEGIN_NAMESPACE

template <typename T>
__global__ void computeRepulsionCSRKernel(
    const T* __restrict__ pos_tensor,
    const T* __restrict__ node_size_x_tensor,
    const T* __restrict__ node_size_y_tensor,
    const int32_t* __restrict__ active_nodes,
    const int32_t* __restrict__ row_ptr,
    const int32_t* __restrict__ col_idx,
    int num_active, T epsilon, T cutoff_x, T cutoff_y, T force_ratio,
    int num_nodes, T* __restrict__ grad_tensor, T* __restrict__ node_energy) {

    const int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx >= num_active) {
        return;
    }

    const int node = active_nodes[idx];
    const int start = row_ptr[idx];
    const int end = row_ptr[idx + 1];

    const T wx = node_size_x_tensor[node];
    const T wy = node_size_y_tensor[node];
    const T area_i = wx * wy;
    const T cx_i = pos_tensor[node] + static_cast<T>(0.5) * wx;
    const T cy_i = pos_tensor[node + num_nodes] + static_cast<T>(0.5) * wy;
    const T eps_sq = epsilon * epsilon;

    T gx_acc = static_cast<T>(0);
    T gy_acc = static_cast<T>(0);
    T local_energy = static_cast<T>(0);

    for (int e = start; e < end; ++e) {
        const int collider = col_idx[e];
        const T c_wx = node_size_x_tensor[collider];
        const T c_wy = node_size_y_tensor[collider];
        const T cx_j = pos_tensor[collider] + static_cast<T>(0.5) * c_wx;
        const T cy_j = pos_tensor[collider + num_nodes] + static_cast<T>(0.5) * c_wy;

        const T rx = static_cast<T>(0.5) * (wx + c_wx) + cutoff_x;
        const T ry = static_cast<T>(0.5) * (wy + c_wy) + cutoff_y;

        const T dx = cx_i - cx_j;
        const T dy = cy_i - cy_j;

        if (fabs(static_cast<double>(dx)) >= static_cast<double>(rx) ||
            fabs(static_cast<double>(dy)) >= static_cast<double>(ry)) {
            continue;
        }

        const T nx = dx / rx;
        const T ny = dy / ry;
        const T r_norm = sqrt(nx * nx + ny * ny + eps_sq);

        if (r_norm < static_cast<T>(1.0)) {
            const T one_minus_r = static_cast<T>(1.0) - r_norm;
            const T pair_weight = force_ratio * sqrt(area_i * (c_wx * c_wy));
            local_energy += static_cast<T>(0.25) * pair_weight * one_minus_r * one_minus_r;

            const T coeff = -pair_weight * one_minus_r / r_norm;
            gx_acc += coeff * (dx / (rx * rx));
            gy_acc += coeff * (dy / (ry * ry));
        }
    }

    grad_tensor[node] = gx_acc;
    grad_tensor[node + num_nodes] = gy_acc;
    node_energy[idx] = local_energy;
}

template <typename T>
void computeRepulsionCSRCudaLauncher(
    const T* pos_tensor, const T* node_size_x_tensor, const T* node_size_y_tensor,
    const int32_t* active_nodes, const int32_t* row_ptr, const int32_t* col_idx,
    int num_active, T epsilon, T cutoff_x, T cutoff_y, T force_ratio,
    int num_nodes, T* grad_tensor, T* node_energy) {

    const int thread_count = 256;
    const int block_count = (num_active + thread_count - 1) / thread_count;
    computeRepulsionCSRKernel<T><<<block_count, thread_count>>>(
        pos_tensor, node_size_x_tensor, node_size_y_tensor,
        active_nodes, row_ptr, col_idx, num_active,
        epsilon, cutoff_x, cutoff_y, force_ratio,
        num_nodes, grad_tensor, node_energy);
}

#define REGISTER_KERNEL_LAUNCHER(T) \
    template void computeRepulsionCSRCudaLauncher<T>( \
        const T* pos_tensor, const T* node_size_x_tensor, const T* node_size_y_tensor, \
        const int32_t* active_nodes, const int32_t* row_ptr, const int32_t* col_idx, \
        int num_active, T epsilon, T cutoff_x, T cutoff_y, T force_ratio, \
        int num_nodes, T* grad_tensor, T* node_energy);

REGISTER_KERNEL_LAUNCHER(float);
REGISTER_KERNEL_LAUNCHER(double);

QPLACER_END_NAMESPACE
