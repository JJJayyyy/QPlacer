#include "utility/src/torch.h"
#include "utility/src/utils.h"
#include <vector>


QPLACER_BEGIN_NAMESPACE

template <typename T>
void computeRepulsionCSRCudaLauncher(
    const T* pos_tensor, const T* node_size_x_tensor, const T* node_size_y_tensor,
    const int32_t* active_nodes, const int32_t* row_ptr, const int32_t* col_idx,
    int num_active, T epsilon, T cutoff_x, T cutoff_y, T force_ratio,
    int num_nodes, T* grad_tensor, T* node_energy);

std::vector<at::Tensor> frequency_repulsion_csr_cuda(
    at::Tensor pos, at::Tensor node_size_x, at::Tensor node_size_y,
    at::Tensor active_nodes, at::Tensor row_ptr, at::Tensor col_idx,
    double cutoff_x, double cutoff_y,
    double force_ratio, double epsilon, int num_nodes) {

    CHECK_FLAT_CUDA(pos);
    CHECK_EVEN(pos);
    CHECK_CONTIGUOUS(pos);
    CHECK_FLAT_CUDA(active_nodes);
    CHECK_CONTIGUOUS(active_nodes);
    CHECK_FLAT_CUDA(row_ptr);
    CHECK_CONTIGUOUS(row_ptr);
    CHECK_FLAT_CUDA(col_idx);
    CHECK_CONTIGUOUS(col_idx);

    at::Tensor grad = at::zeros_like(pos);
    const int num_active = static_cast<int>(active_nodes.numel());
    if (num_active == 0) {
        at::Tensor energy = at::zeros({1}, pos.options());
        return {energy, grad};
    }

    at::Tensor node_energy = at::zeros({num_active}, pos.options());
    QPLACER_DISPATCH_FLOATING_TYPES(pos, "computeRepulsionCSRCudaLauncher", [&] {
        QPLACER_NAMESPACE::computeRepulsionCSRCudaLauncher<scalar_t>(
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
            QPLACER_TENSOR_DATA_PTR(node_energy, scalar_t));
    });

    at::Tensor energy = node_energy.sum().reshape({1});
    return {energy, grad};
}

QPLACER_END_NAMESPACE


PYBIND11_MODULE(TORCH_EXTENSION_NAME, m) {
    m.def("frequency_repulsion_csr", &QPLACER_NAMESPACE::frequency_repulsion_csr_cuda,
        "Smooth 2D Frequency Electric Repulsion (CSR + CUDA)");
}
