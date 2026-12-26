#!/usr/bin/env python3
"""Unified CLI entrypoint for QPlacer: benchmark generation, placement, and evaluation."""

import argparse
import copy
import json
import math
import os
import pickle
import subprocess
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from qplacer_bm.benchmark_generation import BenchmarkGenerator, qubit_num_dict
from qplacer_bm.utils import load_freq_db


DEFAULT_SUBSTRATE_AREA = {
    'grid-4': (6000, 6000),
    'grid-25': (10000, 10000),
    'grid-64': (16000, 16000),
    'falcon': (10000, 10000),
    'hummingbird': (16000, 14000),
    'eagle': (24000, 20400),
    'Aspen-11': (12000, 12000),
    'Aspen-M': (18000, 18000),
    'xtree-5': (6000, 6000),
    'xtree-17': (10000, 10000),
    'xtree-53': (14000, 14000),
}


def _align_to_step(value, step):
    return int(math.ceil(value / step) * step)


def run_placer(json_path, force_cpu=False, gpu_override=None, no_plot=False, no_dp=False):
    if gpu_override is not None or no_plot or no_dp:
        with open(json_path, 'r') as f:
            cfg = json.load(f)
        if gpu_override is not None:
            cfg['gpu'] = gpu_override
        if no_plot:
            cfg['plot_flag'] = 0
        if no_dp:
            cfg['frequency_dp_flag'] = 0
        with open(json_path, 'w') as f:
            json.dump(cfg, f, indent=4)

    cmd = [sys.executable, os.path.join(ROOT_DIR, 'qplacer_engine', 'Placer.py'), json_path]
    if force_cpu:
        cmd.append('--cpu')
    if no_dp:
        cmd.append('--no-dp')
    subprocess.run(cmd, cwd=ROOT_DIR, check=True)


def run_evaluation(topology, suffixes, run_sim=False, qplacer_key='wp_wf', classic_key='classical', num_mappings=1, seed=0):
    eval_char_cmd = [
        sys.executable,
        os.path.join(ROOT_DIR, 'qplacer_eval', 'device_characterization.py'),
        '--topologies', topology,
        '--placements', *suffixes,
        '--prefer-fresh',
    ]
    subprocess.run(eval_char_cmd, cwd=ROOT_DIR, check=True)

    if run_sim:
        if classic_key not in suffixes:
            print(f"[INFO] Skipping circuit simulation (requires baseline '{classic_key}'; pass --compare-classical).")
            return
        eval_sim_cmd = [
            sys.executable,
            os.path.join(ROOT_DIR, 'qplacer_eval', 'circuit_simulation.py'),
            '--topologies', topology,
            '--qplacer-key', qplacer_key,
            '--classic-key', classic_key,
            '--num-mappings', str(num_mappings),
            '--seed', str(seed),
        ]
        subprocess.run(eval_sim_cmd, cwd=ROOT_DIR, check=True)


def main():
    parser = argparse.ArgumentParser(
        description="Run QPlacer end-to-end: benchmark generation -> placement -> optional evaluation."
    )
    parser.add_argument('--topology', default='grid-25', choices=sorted(qubit_num_dict.keys()),
                        help='Quantum device connectivity topology (default: grid-25)')
    parser.add_argument('--suffix', default='wp_wf', help='Experiment suffix (default: wp_wf)')
    parser.add_argument('--benchmark', default='qplacer_bm/benchmark_params.json',
                        help='Base benchmark parameter JSON (default: qplacer_bm/benchmark_params.json)')
    parser.add_argument('--partition-size', type=float, default=None,
                        help='Override wireblock partition size in mm (e.g., 0.2 or 0.3)')
    parser.add_argument('--area', type=int, nargs=2, metavar=('WIDTH', 'HEIGHT'), default=None,
                        help='Override substrate area in microns (auto-selected per topology by default)')
    parser.add_argument('--seed', type=int, default=None, help='Override random seed')
    parser.add_argument('--compare-classical', action='store_true',
                        help='Also run a classical baseline sharing the exact same frequency assignment')
    parser.add_argument('--eval', action='store_true',
                        help='Run post-placement collision & area characterization')
    parser.add_argument('--simulate', action='store_true',
                        help='Run FastSC circuit simulation (implies --eval and --compare-classical)')
    parser.add_argument('--num-mappings', type=int, default=1,
                        help='Number of random qubit mappings for circuit simulation (default: 1)')
    parser.add_argument('--gpu', action='store_true', help='Request CUDA GPU acceleration')
    parser.add_argument('--cpu', action='store_true', help='Force CPU execution')
    parser.add_argument('--no-plot', action='store_true', help='Disable intermediate layout PNG plotting')
    parser.add_argument('--no-dp', action='store_true',
                        help='Disable post-legalization frequency detailed placement (pure GP -> LG)')
    parser.add_argument('--skip-gen', action='store_true', help='Skip benchmark generation and reuse existing JSON')
    args = parser.parse_args()

    os.chdir(ROOT_DIR)

    if args.simulate:
        args.eval = True
        args.compare_classical = True

    with open(args.benchmark, 'r') as f:
        bm_cfg = json.load(f)

    if args.partition_size is not None:
        bm_cfg['partition_size'] = args.partition_size
    if args.seed is not None:
        bm_cfg['seed'] = args.seed

    step = int(bm_cfg['partition_size'] * bm_cfg['scale_factor'])
    if args.area is not None:
        substrate_area = (_align_to_step(args.area[0], step), _align_to_step(args.area[1], step))
    else:
        raw_x, raw_y = DEFAULT_SUBSTRATE_AREA.get(args.topology, (10000, 10000))
        substrate_area = (_align_to_step(raw_x, step), _align_to_step(raw_y, step))

    gpu_override = 1 if args.gpu else (0 if args.cpu else None)
    suffixes_run = [args.suffix]

    # 1. QPlacer (frequency-aware)
    qplacer_json = os.path.join('test', args.topology, args.suffix, f'{args.topology}_{args.suffix}.json')
    if not args.skip_gen:
        print(f"\n=== [1/3] Generating QPlacer benchmark: {args.topology} ({args.suffix}), area={substrate_area} ===", flush=True)
        gen = BenchmarkGenerator(bm_json=copy.deepcopy(bm_cfg), suffix=args.suffix)
        gen(topology=args.topology, substrate_area=substrate_area)

    print(f"\n=== [2/3] Running QPlacer: {qplacer_json} ===", flush=True)
    run_placer(qplacer_json, force_cpu=args.cpu, gpu_override=gpu_override, no_plot=args.no_plot, no_dp=args.no_dp)

    # 2. Optional Classical baseline sharing the exact same frequency assignment
    classic_suffix = f'{args.suffix}_classical'
    if args.compare_classical:
        suffixes_run.append(classic_suffix)
        classic_json = os.path.join('test', args.topology, classic_suffix, f'{args.topology}_{classic_suffix}.json')
        if not args.skip_gen:
            freq_db = load_freq_db(args.topology, os.path.join('test', args.topology))
            classic_cfg = copy.deepcopy(bm_cfg)
            classic_cfg['freq_assign'] = False
            print(f"\n=== Generating Classical baseline (shared frequencies): {args.topology} ({classic_suffix}) ===", flush=True)
            classic_gen = BenchmarkGenerator(bm_json=classic_cfg, suffix=classic_suffix)
            classic_gen(topology=args.topology, substrate_area=substrate_area, frequency_database=freq_db)

        print(f"\n=== Running Classical baseline: {classic_json} ===", flush=True)
        run_placer(classic_json, force_cpu=args.cpu, gpu_override=gpu_override, no_plot=args.no_plot, no_dp=args.no_dp)

    # 3. Optional Evaluation
    if args.eval:
        print(f"\n=== [3/3] Evaluating placements: {suffixes_run} ===", flush=True)
        run_evaluation(
            topology=args.topology,
            suffixes=suffixes_run,
            run_sim=args.simulate,
            qplacer_key=args.suffix,
            classic_key=classic_suffix,
            num_mappings=args.num_mappings,
            seed=bm_cfg.get('seed', 0),
        )


if __name__ == '__main__':
    main()
