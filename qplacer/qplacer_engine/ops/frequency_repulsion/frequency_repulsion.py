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


logger = logging.getLogger(__name__)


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
        potential_collision_map,
        num_movable_nodes,
        num_filler_nodes,
        cutoff_x,
        cutoff_y,
    ):
        tt = time.time()
        num_nodes = pos.numel() // 2
        if pos.is_cuda:
            torch.cuda.synchronize()

        epsilon = 1e-3
        force_ratio = 1.0
        pos_cpu = pos.detach().cpu() if pos.is_cuda else pos.detach()
        nsx_cpu = node_size_x.detach().cpu() if node_size_x.is_cuda else node_size_x.detach()
        nsy_cpu = node_size_y.detach().cpu() if node_size_y.is_cuda else node_size_y.detach()

        energy, grad = frequency_repulsion_cpp.frequency_repulsion(
            pos_cpu,
            nsx_cpu,
            nsy_cpu,
            potential_collision_map,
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
        if grad_output.is_cuda:
            torch.cuda.synchronize()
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
        self.potential_collision_map = potential_collision_map
        # Cutoff margin in scaled grid (site) units; defaults to 4.0 sites
        site_w = float(placedb.site_width) if placedb is not None else 1.0
        row_h = float(placedb.row_height) if placedb is not None else 1.0
        self.cutoff_x = cutoff_sites * site_w
        self.cutoff_y = cutoff_sites * row_h

    def forward(self, pos):
        return FrequencyRepulsionFunction.apply(
            pos,
            self.node_size_x,
            self.node_size_y,
            self.potential_collision_map,
            self.num_movable_nodes,
            self.num_filler_nodes,
            self.cutoff_x,
            self.cutoff_y,
        )
