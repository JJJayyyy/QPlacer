import logging
from itertools import combinations

import networkx as nx
import numpy as np
from scipy.optimize import minimize


class FrequencyAssigner:
    def __init__(self, G, optimizer='SLSQP', seed=None):
        self.G = G
        self.opt = optimizer
        self.adjacency_matrix = nx.to_numpy_array(self.G)
        self.optimized_q_freqs = []
        if seed is not None:
            np.random.seed(seed)

    def assign_qubit_frequencies(self, q_freq_range=(4.8, 5.2), q_th=0.1, debugging=False):
        n = len(self.adjacency_matrix)
        adj_pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if self.adjacency_matrix[i, j] == 1]

        def q_freq_assign_obj(freqs):
            penalty = 0.0
            for i, j in adj_pairs:
                freq_diff = abs(freqs[i] - freqs[j])
                if freq_diff < q_th:
                    penalty += 5.0 / (freq_diff + 1e-1)
            return penalty

        init_q_freqs = np.random.uniform(q_freq_range[0], q_freq_range[1], n)
        q_freq_bounds = [(q_freq_range[0], q_freq_range[1])] * n
        q_result = minimize(q_freq_assign_obj, init_q_freqs, method=self.opt, bounds=q_freq_bounds)
        self.optimized_q_freqs = q_result.x
        node_to_freq_map = {f'Q{idx}': f'{round(f, 2)}Ghz' for idx, f in enumerate(self.optimized_q_freqs)}
        logging.debug(f"Optimized Qubit Frequencies: {node_to_freq_map}")
        return node_to_freq_map

    def assign_resonator_frequencies(self, res_freq_range=(6, 7), res_th=0.1, optimize=True, debugging=False):
        if len(self.optimized_q_freqs) == 0 and optimize:
            raise ValueError(
                f"Qubit frequencies must be assigned first; optimized_q_freqs={self.optimized_q_freqs}"
            )

        edges = [
            (j, i)
            for i in range(len(self.adjacency_matrix))
            for j in range(i)
            if self.adjacency_matrix[i, j] == 1
        ]
        num_edges = len(edges)
        edge_pairs = list(combinations(range(num_edges), 2))

        def res_freq_assign_obj(freqs):
            penalty = 0.0
            for idx_a, idx_b in edge_pairs:
                freq_diff = abs(freqs[idx_a] - freqs[idx_b])
                if freq_diff < res_th:
                    penalty += 5.0 / (freq_diff + 1e-1)
            if optimize:
                for edge, freq in zip(edges, freqs):
                    for qubit in edge:
                        penalty += abs(freq - self.optimized_q_freqs[qubit])
            return penalty

        init_res_freqs = np.random.uniform(res_freq_range[0], res_freq_range[1], num_edges)
        res_freq_bounds = [(res_freq_range[0], res_freq_range[1])] * num_edges
        res_result = minimize(res_freq_assign_obj, init_res_freqs, method='SLSQP', bounds=res_freq_bounds)
        optimized_res_freqs = res_result.x
        edge_to_freq_map = {
            (f'Q{edge[0]}', f'Q{edge[1]}'): f'{round(f, 2)}Ghz'
            for edge, f in zip(edges, optimized_res_freqs)
        }
        for edge, freq in edge_to_freq_map.items():
            logging.debug(f"Edge {edge}: Frequency {freq}")
        return edge_to_freq_map
