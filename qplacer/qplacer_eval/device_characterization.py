import argparse
import os
import pickle
import sys
import warnings
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qplacer_bm.collision_check import FreqCollisionChecker
from qplacer_bm import qplacement_database, qplacement_param

sys.modules['qplacement_database'] = qplacement_database
sys.modules['qplacement_param'] = qplacement_param
warnings.filterwarnings("ignore", message=".*is not valid file")


DEFAULT_TOPOLOGIES = ["grid-25"]
DEFAULT_PLACEMENTS = ["wp_wf_03", "classical", "default"]
DEFAULT_OUTPUT_FILE = "device_data.pkl"


def load_testcase(topology, topology_setup_dir, suffix='wp_wf'):
    testcase_name = f"{topology}_{suffix}"
    suffix_dir_path = os.path.join(topology_setup_dir, testcase_name)

    if not os.path.isdir(suffix_dir_path):
        warnings.warn(f"{suffix_dir_path} is not valid directory", UserWarning)
        return None

    testcase = defaultdict()
    for cur_file in sorted(os.listdir(suffix_dir_path)):
        file_path = os.path.join(suffix_dir_path, cur_file)
        if file_path.endswith('.log'):
            testcase["log"] = file_path
        elif file_path.endswith(f'{testcase_name}_params.pkl'):
            with open(file_path, 'rb') as f:
                testcase['params'] = pickle.load(f)
        elif file_path.endswith(f'{testcase_name}_db.pkl'):
            with open(file_path, 'rb') as f:
                testcase['db'] = pickle.load(f)

    assert 'params' in testcase and 'db' in testcase, (
        f"Missing params/db pkl files in {suffix_dir_path}"
    )

    testcase["lef"] = testcase['params'].file_paths["lef"]
    testcase["def"] = os.path.join(suffix_dir_path, f"{testcase_name}.gp.def")
    testcase["lg_def"] = os.path.join(suffix_dir_path, f"{testcase_name}.lg.def")
    return testcase


def analyze_collisions(testcase, suffix):
    collision_checker = FreqCollisionChecker(
        testcase["lg_def"],
        testcase["params"],
        testcase["db"],
    )

    impacted_qubits = collision_checker.plot_collisions(
        verbal=False,
        suffix=f"_{suffix}",
    )

    collision_checker.check_integration(verbal=False)
    edge_collision_map = collision_checker.edge_collision_map
    qubit_adjacency_map = collision_checker.qubit_touch_check(verbal=False)

    poly_area = collision_checker.get_total_area()
    mbr_area = collision_checker.get_min_bounding_rect().area
    collision_length = collision_checker.total_collision_length
    hotspot_area = collision_length * int(
        collision_checker.params.partition_size * collision_checker.params.scale_factor
    )
    hotspot_pct = hotspot_area / poly_area

    return {
        "db": testcase["db"],
        "params": testcase["params"],
        "def_path": testcase["lg_def"],
        "edge_collision_map": edge_collision_map,
        "qubit_adjacency_map": qubit_adjacency_map,
        "poly_area": poly_area,
        "mbr_area": mbr_area,
        "collision_length": collision_length,
        "hs_pct": hotspot_pct,
        "impactq": impacted_qubits,
    }


def main():
    parser = argparse.ArgumentParser(description="Characterize QPlacer device layouts and frequency collisions.")
    parser.add_argument("--topologies", nargs="+", default=DEFAULT_TOPOLOGIES, help="Topologies to evaluate")
    parser.add_argument("--placements", nargs="+", default=DEFAULT_PLACEMENTS, help="Placement suffixes to compare")
    parser.add_argument("--results-dir", default="results", help="Root results directory")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_FILE, help="Output pickle file path")
    args = parser.parse_args()

    os.makedirs('logs', exist_ok=True)
    results = defaultdict(dict)

    print(f"{'Topology':<12} {'Placement':<14} {'Q-Adj':>6} {'E-Coll':>7} {'MBR (mm^2)':>12} {'Hotspot (%)':>12}")
    print("-" * 68)

    for topology in args.topologies:
        topology_setup_dir = os.path.join(args.results_dir, topology)
        for placement_suffix in args.placements:
            testcase = load_testcase(topology, topology_setup_dir, suffix=placement_suffix)
            if testcase is None:
                continue

            data = analyze_collisions(testcase, placement_suffix)
            results[topology][placement_suffix] = data
            scale_sq = data["params"].scale_factor ** 2
            print(
                f"{topology:<12} {placement_suffix:<14} "
                f"{len(data['qubit_adjacency_map']):>6d} "
                f"{len(data['edge_collision_map']):>7d} "
                f"{data['mbr_area'] / scale_sq:>12.2f} "
                f"{data['hs_pct'] * 100:>11.2f}%"
            )

    with open(args.output, 'wb') as f:
        pickle.dump(results, f)
    print(f"\nSaved characterization data to {args.output}")


if __name__ == '__main__':
    main()
