import argparse
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from evaluation.src.benchmarks import get_circuit
from evaluation.src.models import Device, get_layer_circuits, get_map_circuit
from evaluation.src.static import static_coloring
from evaluation.src.success_rate import compute_crosstalk_by_layer, compute_decoherence


DEFAULT_TOPOLOGIES = ["grid-25"]
DEFAULT_CIRCUITS = [(4, 'bv'), (9, 'bv')]


def simulate(device, circuit, mapping, seed=0, verbose=0):
    initial_layout = {circuit.qubits[i]: mapping[i] for i in range(circuit.num_qubits)}
    circ_mapped = get_map_circuit(
        circuit,
        device.coupling,
        initial_layout=initial_layout,
        seed=seed,
        verbose=verbose,
    )
    circ_layers = get_layer_circuits(circ_mapped)
    ir = static_coloring(device=device, circ_layers=circ_layers, verbose=verbose)
    err, swap_err, leak_err, gate_err, q_xtalk_err, e_xtalk_err = compute_crosstalk_by_layer(
        device, ir, device.cqq, verbose
    )
    qde_err = compute_decoherence(device, ir)

    success = (1.0 - err) * (1.0 - qde_err)
    not_x_suc = (1.0 - gate_err) * (1.0 - qde_err)

    if verbose:
        print("-----------------------------")
        print(f"Final success rate : {success:12.10f}")
        print(f"Swap error         : {swap_err:12.10f}")
        print(f"Leakage error      : {leak_err:12.10f}")
        print(f"Qubit gate error   : {gate_err:12.10f}")
        print(f"Qubit xtalk error  : {q_xtalk_err:12.10f}")
        print(f"Edge xtalk error   : {e_xtalk_err:12.10f}")
        print(f"Decoherence error  : {qde_err:12.10f}")
        print(f"Human success rate : {not_x_suc:12.10f}")
        print("-----------------------------")
    return success, not_x_suc


def build_device(device_entry, name):
    return Device(
        g_connect=device_entry['db'].c_graph,
        q_xtalk=device_entry['qubit_adjacency_map'],
        e_xtalk=device_entry['edge_collision_map'],
        qubits_frequency=device_entry['db'].qubit_to_freq_map,
        edges_frequency=device_entry['db'].edge_to_freq_map,
        name=name,
    )


def main():
    parser = argparse.ArgumentParser(description="Simulate quantum circuits on characterized QPlacer devices.")
    parser.add_argument("--data", default="device_data.pkl", help="Input device characterization pickle")
    parser.add_argument("--result-dir", default="simulation_result", help="Directory to store simulation pickles")
    parser.add_argument("--topologies", nargs="+", default=DEFAULT_TOPOLOGIES, help="Topologies to simulate")
    parser.add_argument("--qplacer-key", default="wp_wf_03", help="Placement key for QPlacer")
    parser.add_argument("--classic-key", default="classical", help="Placement key for Classical baseline")
    parser.add_argument("--num-mappings", type=int, default=1, help="Number of random qubit mappings")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--verbose", action="store_true", help="Print detailed per-mapping error breakdown")
    args = parser.parse_args()

    os.makedirs(args.result_dir, exist_ok=True)
    with open(args.data, 'rb') as f:
        device_data = pickle.load(f)

    np.random.seed(args.seed)
    classic_result = defaultdict(dict)
    qplacer_result = defaultdict(dict)
    human_result = defaultdict(dict)

    print(f"{'Topology':<12} {'Circuit':<10} {'QPlacer':>12} {'Classical':>12} {'Human Ideal':>12}")
    print("-" * 62)

    for topology in args.topologies:
        qplacer_device = build_device(device_data[topology][args.qplacer_key], name='QPlacer')
        classic_device = build_device(device_data[topology][args.classic_key], name='Classic')

        permuted_indices = [
            np.random.permutation(qplacer_device.num_qubits) for _ in range(args.num_mappings)
        ]

        for num_qubits, circuit_name in DEFAULT_CIRCUITS:
            if circuit_name == 'qrng':
                circuit = get_circuit(
                    num_qubits,
                    circuit_name,
                    path="evaluation/src/benchmarks/qrng_9qubit.qasm",
                )
            else:
                circuit = get_circuit(num_qubits, circuit_name)

            tmp_qplacer, tmp_classic, tmp_human = [], [], []
            for mapping in permuted_indices:
                classic_suc, _ = simulate(
                    classic_device, circuit, mapping, seed=args.seed, verbose=int(args.verbose)
                )
                qplacer_suc, human_suc = simulate(
                    qplacer_device, circuit, mapping, seed=args.seed, verbose=int(args.verbose)
                )
                tmp_classic.append(classic_suc)
                tmp_qplacer.append(qplacer_suc)
                tmp_human.append(human_suc)

            avg_qplacer = float(np.average(tmp_qplacer))
            avg_classic = float(np.average(tmp_classic))
            avg_human = float(np.average(tmp_human))

            circuit_key = f'{circuit_name}_{num_qubits}'
            qplacer_result[topology][circuit_key] = avg_qplacer
            classic_result[topology][circuit_key] = avg_classic
            human_result[topology][circuit_key] = avg_human

            print(
                f"{topology:<12} {circuit_key:<10} "
                f"{avg_qplacer:>12.6f} {avg_classic:>12.6f} {avg_human:>12.6f}"
            )

    for result, name in [
        (classic_result, "result_classic.pkl"),
        (qplacer_result, "result_qplacer.pkl"),
        (human_result, "result_human.pkl"),
    ]:
        out_path = os.path.join(args.result_dir, name)
        with open(out_path, 'wb') as f:
            pickle.dump(result, f)
    print(f"\nSaved simulation results to {args.result_dir}/")


if __name__ == '__main__':
    main()
