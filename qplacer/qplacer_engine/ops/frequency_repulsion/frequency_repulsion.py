##
# @file   frequency_repulsion.py
# @author Junyao Zhang
# @date   Oct 2023
# @brief  Smooth 2D frequency repulsion potential between colliding components
#

import logging
import time
import torch
from torch import nn
from torch.autograd import Function

import operators.qplacement.ops.frequency_repulsion.frequency_repulsion_cpp as frequency_repulsion_cpp

try:
    import operators.qplacement.ops.frequency_repulsion.frequency_repulsion_cuda as frequency_repulsion_cuda
except ImportError:
    frequency_repulsion_cuda = None


logger = logging.getLogger(__name__)


def _build_collision_csr(potential_collision_map):
    """Pre-flatten {node: [colliders...]} once into contiguous int32 CSR tensors."""
    active = []
    row_ptr = [0]
    col_idx = []
    for k in sorted(potential_collision_map.keys()):
        colliders = potential_collision_map[k]
        if not colliders:
            continue
        active.append(int(k))
        col_idx.extend(int(c) for c in colliders)
        row_ptr.append(len(col_idx))
    return (
        torch.tensor(active, dtype=torch.int32),
        torch.tensor(row_ptr, dtype=torch.int32),
        torch.tensor(col_idx, dtype=torch.int32),
    )


class FrequencyRepulsionFunction(Function):
    """
    @brief Compute smooth 2D frequency repulsion potential and exact analytical gradient
    """
    @staticmethod
    def forward(
        ctx,
        pos,
        node_size_x,
        node_size_y,
        active_nodes,
        row_ptr,
        col_idx,
        cutoff_x,
        cutoff_y,
    ):
        tt = time.time()
        num_nodes = pos.numel() // 2
        epsilon = 1e-3
        force_ratio = 1.0

        if pos.is_cuda and frequency_repulsion_cuda is not None:
            energy, grad = frequency_repulsion_cuda.frequency_repulsion_csr(
                pos.detach(),
                node_size_x.detach(),
                node_size_y.detach(),
                active_nodes,
                row_ptr,
                col_idx,
                cutoff_x,
                cutoff_y,
                force_ratio,
                epsilon,
                num_nodes,
            )
        else:
            pos_cpu = pos.detach().cpu() if pos.is_cuda else pos.detach()
            nsx_cpu = node_size_x.detach().cpu() if node_size_x.is_cuda else node_size_x.detach()
            nsy_cpu = node_size_y.detach().cpu() if node_size_y.is_cuda else node_size_y.detach()
            active_cpu = active_nodes.cpu() if active_nodes.is_cuda else active_nodes
            ptr_cpu = row_ptr.cpu() if row_ptr.is_cuda else row_ptr
            col_cpu = col_idx.cpu() if col_idx.is_cuda else col_idx

            energy, grad = frequency_repulsion_cpp.frequency_repulsion_csr(
                pos_cpu,
                nsx_cpu,
                nsy_cpu,
                active_cpu,
                ptr_cpu,
                col_cpu,
                cutoff_x,
                cutoff_y,
                force_ratio,
                epsilon,
                num_nodes,
            )
            if pos.is_cuda:
                energy = energy.to(pos.device)
                grad = grad.to(pos.device)

        ctx.grad = grad
        logger.debug("frequency repulsion forward %.3f ms" % ((time.time() - tt) * 1000))
        return energy.squeeze(0)

    @staticmethod
    def backward(ctx, grad_output):
        tt = time.time()
        output = ctx.grad * grad_output
        logger.debug("frequency repulsion backward %.3f ms" % ((time.time() - tt) * 1000))
        return output, None, None, None, None, None, None, None


class FrequencyRepulsion(nn.Module):
    """
    @brief Compute frequency electric repulsion
    """
    def __init__(
        self,
        node_size_x,
        node_size_y,
        num_movable_nodes,
        num_filler_nodes,
        potential_collision_map,
        qubit_dist_threhold_x,
        qubit_dist_threhold_y,
        coupler_dist_threhold_x=None,
        coupler_dist_threhold_y=None,
        placedb=None,
        cutoff_sites=4.0,
    ):
        super(FrequencyRepulsion, self).__init__()
        self.placedb = placedb
        self.node_size_x = node_size_x
        self.node_size_y = node_size_y
        self.num_movable_nodes = num_movable_nodes
        self.num_filler_nodes = num_filler_nodes

        active, row_ptr, col_idx = _build_collision_csr(potential_collision_map or {})
        target_device = node_size_x.device if (node_size_x.is_cuda and frequency_repulsion_cuda is not None) else torch.device("cpu")
        self.active_nodes = active.to(target_device)
        self.row_ptr = row_ptr.to(target_device)
        self.col_idx = col_idx.to(target_device)

        # Cutoff margin in scaled grid (site) units; defaults to 4.0 sites
        site_w = float(placedb.site_width) if placedb is not None else 1.0
        row_h = float(placedb.row_height) if placedb is not None else 1.0
        self.cutoff_x = cutoff_sites * site_w
        self.cutoff_y = cutoff_sites * row_h

    def forward(self, pos):
        if pos.is_cuda and frequency_repulsion_cuda is not None and not self.active_nodes.is_cuda:
            self.active_nodes = self.active_nodes.to(pos.device)
            self.row_ptr = self.row_ptr.to(pos.device)
            self.col_idx = self.col_idx.to(pos.device)
        return FrequencyRepulsionFunction.apply(
            pos,
            self.node_size_x,
            self.node_size_y,
            self.active_nodes,
            self.row_ptr,
            self.col_idx,
            self.cutoff_x,
            self.cutoff_y,
        )
