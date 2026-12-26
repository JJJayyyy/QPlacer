#!/usr/bin/env python3
"""Lightweight end-to-end smoke tests for QPlacer (run inside the Docker container)."""

import os
import shutil
import subprocess
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QPLACER_DIR = os.path.join(REPO_ROOT, "qplacer")
sys.path.insert(0, QPLACER_DIR)

from qplacer_eval.device_characterization import analyze_collisions, load_testcase


class QPlacerSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_cwd = os.getcwd()
        os.chdir(QPLACER_DIR)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._orig_cwd)

    def _cleanup_run(self, topology, suffix):
        for path in [
            os.path.join(QPLACER_DIR, "benchmarks", "Qplace_benchmark", f"{topology}_{suffix}"),
            os.path.join(QPLACER_DIR, "benchmarks", "Qplace_benchmark", f"{topology}_{suffix}_classical"),
            os.path.join(QPLACER_DIR, "test", topology, suffix),
            os.path.join(QPLACER_DIR, "test", topology, f"{suffix}_classical"),
            os.path.join(QPLACER_DIR, "results", f"{topology}_{suffix}"),
            os.path.join(QPLACER_DIR, "results", f"{topology}_{suffix}_classical"),
        ]:
            shutil.rmtree(path, ignore_errors=True)
        logs_dir = os.path.join(QPLACER_DIR, "logs")
        if os.path.isdir(logs_dir):
            for fn in os.listdir(logs_dir):
                if suffix in fn:
                    try:
                        os.remove(os.path.join(logs_dir, fn))
                    except OSError:
                        pass

    def test_bundled_grid25_characterization(self):
        tc_qp = load_testcase("grid-25", suffix="wp_wf_03")
        tc_cls = load_testcase("grid-25", suffix="classical")
        self.assertIsNotNone(tc_qp)
        self.assertIsNotNone(tc_cls)

        res_qp = analyze_collisions(tc_qp, "smoke_ref_qp")
        res_cls = analyze_collisions(tc_cls, "smoke_ref_cls")
        self.assertEqual(len(res_qp["qubit_adjacency_map"]), 0)
        self.assertLess(res_qp["hs_pct"], 0.01)
        self.assertLess(res_qp["hs_pct"], res_cls["hs_pct"])
        self._cleanup_run("grid-25", "smoke_ref")

    def test_end_to_end_grid4_with_classical(self):
        suffix = "smoke_g4"
        try:
            subprocess.run(
                [
                    sys.executable,
                    "run_qplacer.py",
                    "--topology", "grid-4",
                    "--suffix", suffix,
                    "--compare-classical",
                    "--cpu",
                    "--no-plot",
                ],
                cwd=QPLACER_DIR,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            tc = load_testcase("grid-4", suffix=suffix, prefer_fresh=True)
            self.assertIsNotNone(tc)
            res = analyze_collisions(tc, suffix)
            self.assertEqual(len(res["qubit_adjacency_map"]), 0)
            self.assertEqual(len(res["edge_collision_map"]), 0)
            self.assertAlmostEqual(res["hs_pct"], 0.0, places=6)
        finally:
            self._cleanup_run("grid-4", suffix)

    def test_pure_lg_no_dp_falcon(self):
        suffix = "smoke_falcon_nodp"
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    "run_qplacer.py",
                    "--topology", "falcon",
                    "--suffix", suffix,
                    "--no-dp",
                    "--cpu",
                    "--no-plot",
                ],
                cwd=QPLACER_DIR,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertIn("Qubit legality check [PASSED]", proc.stdout)
            self.assertNotIn("Frequency detailed placement:", proc.stdout)

            tc = load_testcase("falcon", suffix=suffix, prefer_fresh=True)
            self.assertIsNotNone(tc)
            res = analyze_collisions(tc, suffix)
            self.assertEqual(len(res["qubit_adjacency_map"]), 0)
            self.assertEqual(len(res["edge_collision_map"]), 0)
            self.assertAlmostEqual(res["hs_pct"], 0.0, places=6)
        finally:
            self._cleanup_run("falcon", suffix)


if __name__ == "__main__":
    unittest.main(verbosity=2)
