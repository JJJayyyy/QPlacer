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


def _find_file(candidates):
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def load_testcase(topology, results_dir="results", suffix='wp_wf', test_dir="test", prefer_fresh=False):
    """Load placement outputs and metadata from either bundled or freshly generated layouts.

    Supports both:
      1. Bundled layout: results/<topology>/<topology>_<suffix>/{.gp.def,.lg.def,_params.pkl,_db.pkl}
      2. Fresh Placer output: results/<topology>_<suffix>/{.gp.def,.lg.def}
         paired with test/<topology>/<suffix>/{_params.pkl,_db.pkl}
    """
    testcase_name = f"{topology}_{suffix}"
    bundled_dir = os.path.join(results_dir, topology, testcase_name)
    flat_result_dir = os.path.join(results_dir, testcase_name)
    meta_dir = os.path.join(test_dir, topology, suffix)

    if prefer_fresh:
        meta_order = (flat_result_dir, meta_dir, bundled_dir)
        def_order = (flat_result_dir, bundled_dir)
    else:
        meta_order = (bundled_dir, flat_result_dir, meta_dir)
        def_order = (bundled_dir, flat_result_dir)

    search_dirs = [d for d in (bundled_dir, flat_result_dir, meta_dir) if os.path.isdir(d)]
    if not search_dirs:
        warnings.warn(
            f"No results directory found for {testcase_name} (checked {bundled_dir} and {flat_result_dir})",
            UserWarning,
        )
        return None

    params_path = _find_file([os.path.join(d, f"{testcase_name}_params.pkl") for d in meta_order])
    db_path = _find_file([os.path.join(d, f"{testcase_name}_db.pkl") for d in meta_order])
    gp_def_path = _find_file([os.path.join(d, f"{testcase_name}.gp.def") for d in def_order])
    lg_def_path = _find_file([os.path.join(d, f"{testcase_name}.lg.def") for d in def_order])

    if not params_path or not db_path:
        warnings.warn(f"Missing params/db pkl files for {testcase_name}", UserWarning)
        return None
    if not lg_def_path:
        warnings.warn(f"Missing legalized DEF ({testcase_name}.lg.def) for {testcase_name}", UserWarning)
        return None

    testcase = defaultdict()
    with open(params_path, 'rb') as f:
        testcase['params'] = pickle.load(f)
    with open(db_path, 'rb') as f:
        testcase['db'] = pickle.load(f)

    testcase["lef"] = testcase['params'].file_paths["lef"]
    testcase["def"] = gp_def_path
    testcase["lg_def"] = lg_def_path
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
    parser.add_argument("--test-dir", default="test", help="Root test metadata directory")
    parser.add_argument("--prefer-fresh", action="store_true", help="Prefer freshly generated results/<topology>_<suffix> over bundled examples")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_FILE, help="Output pickle file path")
    args = parser.parse_args()

    os.makedirs('logs', exist_ok=True)
    results = defaultdict(dict)

    print(f"{'Topology':<12} {'Placement':<14} {'Q-Adj':>6} {'E-Coll':>7} {'MBR (mm^2)':>12} {'Hotspot (%)':>12}")
    print("-" * 68)

    for topology in args.topologies:
        for placement_suffix in args.placements:
            testcase = load_testcase(
                topology,
                results_dir=args.results_dir,
                suffix=placement_suffix,
                test_dir=args.test_dir,
                prefer_fresh=args.prefer_fresh,
            )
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
