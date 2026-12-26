#include "utility/src/torch.h"
#include "utility/src/utils.h"
#include <cmath>
#include <vector>


QPLACER_BEGIN_NAMESPACE

template <typename T>
void computeRepulsionCSRLauncher(
    const T* pos_tensor, const T* node_size_x_tensor, const T* node_size_y_tensor,
    const int32_t* active_nodes, const int32_t* row_ptr, const int32_t* col_idx,
    int num_active, T epsilon, T cutoff_x, T cutoff_y, T force_ratio,
    int num_nodes, T* grad_tensor, double* total_energy_out) {

    double total_energy = 0.0;
    const T eps_sq = epsilon * epsilon;

    #pragma omp parallel for reduction(+:total_energy) schedule(dynamic, 32)
    for (int idx = 0; idx < num_active; ++idx) {
        const int node = active_nodes[idx];
        const int start = row_ptr[idx];
        const int end = row_ptr[idx + 1];

        const T wx = node_size_x_tensor[node];
        const T wy = node_size_y_tensor[node];
        const T area_i = wx * wy;
        const T cx_i = pos_tensor[node] + static_cast<T>(0.5) * wx;
        const T cy_i = pos_tensor[node + num_nodes] + static_cast<T>(0.5) * wy;

        T gx_acc = static_cast<T>(0);
        T gy_acc = static_cast<T>(0);
        double local_energy = 0.0;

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

            // Fast bounding-box reject outside cutoff ellipse
            if (std::abs(dx) >= rx || std::abs(dy) >= ry) {
                continue;
            }

            const T nx = dx / rx;
            const T ny = dy / ry;
            const T r_norm = std::sqrt(nx * nx + ny * ny + eps_sq);

            if (r_norm < static_cast<T>(1.0)) {
                const T one_minus_r = static_cast<T>(1.0) - r_norm;
                // Weight by geometric mean cell area so large qubits receive balanced
                // repulsion after area-based preconditioning (wireblocks remain 1.0).
                const T pair_weight = force_ratio * std::sqrt(area_i * (c_wx * c_wy));
                // Pairwise potential U = 0.25 * pair_weight * (1 - r)^2
                // (factor 0.25 because symmetric map visits both (i,j) and (j,i))
                local_energy += 0.25 * static_cast<double>(pair_weight * one_minus_r * one_minus_r);

                // Exact gradient d(sum U)/dx_i = -pair_weight * (1 - r) / r * dx / rx^2
                const T coeff = -pair_weight * one_minus_r / r_norm;
                gx_acc += coeff * (dx / (rx * rx));
                gy_acc += coeff * (dy / (ry * ry));
            }
        }

        grad_tensor[node] = gx_acc;
        grad_tensor[node + num_nodes] = gy_acc;
        total_energy += local_energy;
    }

    *total_energy_out = total_energy;
}

std::vector<at::Tensor> frequency_repulsion_csr(
    at::Tensor pos, at::Tensor node_size_x, at::Tensor node_size_y,
    at::Tensor active_nodes, at::Tensor row_ptr, at::Tensor col_idx,
    double cutoff_x, double cutoff_y,
    double force_ratio, double epsilon, int num_nodes) {

    CHECK_FLAT_CPU(pos);
    CHECK_EVEN(pos);
    CHECK_CONTIGUOUS(pos);
    CHECK_FLAT_CPU(active_nodes);
    CHECK_CONTIGUOUS(active_nodes);
    CHECK_FLAT_CPU(row_ptr);
    CHECK_CONTIGUOUS(row_ptr);
    CHECK_FLAT_CPU(col_idx);
    CHECK_CONTIGUOUS(col_idx);

    at::Tensor grad = at::zeros_like(pos);
    double total_energy = 0.0;
    const int num_active = static_cast<int>(active_nodes.numel());

    if (num_active > 0) {
        QPLACER_DISPATCH_FLOATING_TYPES(pos, "computeRepulsionCSRLauncher", [&] {
            QPLACER_NAMESPACE::computeRepulsionCSRLauncher<scalar_t>(
                QPLACER_TENSOR_DATA_PTR(pos, scalar_t),
                QPLACER_TENSOR_DATA_PTR(node_size_x, scalar_t),
                QPLACER_TENSOR_DATA_PTR(node_size_y, scalar_t),
                QPLACER_TENSOR_DATA_PTR(active_nodes, int32_t),
                QPLACER_TENSOR_DATA_PTR(row_ptr, int32_t),
                QPLACER_TENSOR_DATA_PTR(col_idx, int32_t),
                num_active,
                static_cast<scalar_t>(epsilon),
                static_cast<scalar_t>(cutoff_x),
                static_cast<scalar_t>(cutoff_y),
                static_cast<scalar_t>(force_ratio),
                num_nodes,
                QPLACER_TENSOR_DATA_PTR(grad, scalar_t),
                &total_energy);
        });
    }

    at::Tensor energy = at::full({1}, total_energy, pos.options());
    return {energy, grad};
}

QPLACER_END_NAMESPACE


PYBIND11_MODULE(TORCH_EXTENSION_NAME, m) {
    m.def("frequency_repulsion_csr", &QPLACER_NAMESPACE::frequency_repulsion_csr,
        "Smooth 2D Frequency Electric Repulsion (CSR + OpenMP)");
}
