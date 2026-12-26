<div align="center">

# QPlacer

### Frequency-Aware Physical Component Placement & Legalization for Superconducting Quantum Processors

[![ISCA 2025](https://img.shields.io/badge/ISCA%202025-ACM%20DL-0085CA?style=for-the-badge&logo=acm)](https://doi.org/10.1145/3695053.3730994)
[![DATE 2025](https://img.shields.io/badge/DATE%202025-IEEE%20Xplore%20(Best%20Paper%20Candidate)-00629B?style=for-the-badge&logo=ieee)](https://doi.org/10.23919/DATE64628.2025.10993236)
[![Docker](https://img.shields.io/badge/Docker-CUDA%20%7C%20CPU%20(x86__64%20%26%20ARM64)-2496ED?style=for-the-badge&logo=docker&logoColor=white)](#quick-start)
[![License](https://img.shields.io/badge/License-BSD--3--Clause-2EA44F?style=for-the-badge)](LICENSE)

*GPU/CPU-accelerated analytical placement & legalization built on PyTorch and [DREAMPlace](https://github.com/limbo018/DREAMPlace), reducing superconducting quantum chip area while eliminating frequency-crosstalk hotspots.*

[Overview](#overview) · [Publications](#publications) · [Quick Start](#quick-start) · [Evaluation](#evaluation) · [Citation](#citation)

</div>

---

## Overview

**QPlacer** is an open-source physical design automation framework for superconducting quantum processors. It formulates frequency-aware qubit and coupler placement as a differentiable nonlinear optimization problem and pairs it with **qGDP**, a dedicated legalization engine that preserves qubit spacing and linear-coupler continuity.

- **Frequency-Aware Global Placement**: Jointly optimizes wirelength, spatial density, and frequency-collision repulsion across qubits and couplers.
- **Quantum Legalization (qGDP)**: Legalizes qubits via Hannan-grid + constraint-graph LP and aligns partitioned coupler wireblocks with zero overlap.
- **Lightweight & Cross-Platform**: Minimal 8-package Python stack with native Docker support for **Linux NVIDIA CUDA GPUs** and **macOS (Apple Silicon M1–M4 / Intel) & CPU-only Linux**.
- **End-to-End Evaluation**: Integrated collision/hotspot characterization and crosstalk-aware quantum circuit simulation adapted from [FastSC](https://github.com/yongshanding/FastSC).

### Reference Flow

<p align="center">
  <img src="images/overview.png" width="96%" alt="QPlacer Reference Flow">
</p>

### Sample Placement Progression & Result

<p align="center">
  <img src="images/demo.gif" width="28%" alt="Placement Optimization Animation">&nbsp;&nbsp;&nbsp;
  <img src="images/falcon.png" width="48%" alt="IBM Falcon Placement Layout">
</p>

---

## Publications

- **QPlacer: Frequency-Aware Component Placement for Superconducting Quantum Computers**  
  Junyao Zhang, Hanrui Wang, Qi Ding, Jiaqi Gu, Reouven Assouly, William D. Oliver, Song Han, Kenneth R. Brown, Hai "Helen" Li, Yiran Chen  
  *Proceedings of the 52nd Annual International Symposium on Computer Architecture (ISCA '25)*, ACM/IEEE, 2025  
  [[ACM Digital Library](https://doi.org/10.1145/3695053.3730994)] [[arXiv](https://arxiv.org/abs/2401.17450)]

- **qGDP: Quantum Legalization and Detailed Placement for Superconducting Quantum Computers** *(Best Paper Candidate)*  
  Junyao Zhang, Guanglei Zhou, Feng Cheng, Jonathan Hao-Cheng Ku, Qi Ding, Jiaqi Gu, Hanrui Wang, Hai "Helen" Li, Yiran Chen  
  *Design, Automation & Test in Europe Conference (DATE '25)*, IEEE, 2025  
  [[IEEE Xplore](https://doi.org/10.23919/DATE64628.2025.10993236)] [[arXiv](https://arxiv.org/abs/2411.02447)]

---

## Quick Start

### 1. Clone the Repository

```bash
git clone --recursive https://github.com/JJJayyyy/Qplacer.git
cd Qplacer
```

### 2. Build & Run with One Command

Make sure [Docker](https://docs.docker.com/get-docker/) is running (for Linux GPUs, install [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)). The root `Makefile` automatically selects **CUDA (`qplacer:cuda`)** on NVIDIA Linux servers and **native CPU (`qplacer:cpu`)** on Apple Silicon / Intel macOS and CPU-only Linux:

```bash
# Build Docker image and compile C++/CUDA operators
make setup

# Run end-to-end: benchmark generation -> QPlacer & Classical placement -> collision & circuit evaluation
make run TOPOLOGY=grid-25

# Try other supported topologies: grid-4, grid-25, grid-64, falcon, hummingbird, eagle, Aspen-11, Aspen-M, xtree-5/17/53
make run TOPOLOGY=falcon

# Open an interactive shell inside the container
make shell
```

Inside the container, `run_qplacer.py` provides full control over experiment parameters:

```bash
python run_qplacer.py \
  --topology falcon \
  --partition-size 0.3 \
  --compare-classical \
  --eval --simulate
```

<details>
<summary><b>Manual Docker, CMake & Individual Stage Commands</b></summary>

#### Selective Submodule Clone
```bash
git clone https://github.com/JJJayyyy/Qplacer.git
cd Qplacer
git submodule init thirdparty/cub thirdparty/pybind11 thirdparty/Limbo_qplacer_backup/limbo/thirdparty/OpenBLAS
git submodule update
```

#### Build & Launch Docker Manually
- **Linux Server with NVIDIA GPU (CUDA 11.8):**
  ```bash
  docker build --file docker/Dockerfile.gpu --tag qplacer:cuda .
  docker run --gpus 1 --rm -it -v "$(pwd)":/Qplacer -w /Qplacer/qplacer qplacer:cuda bash
  ```
- **macOS (Apple Silicon / Intel) or CPU-only Linux:**
  ```bash
  docker build --file docker/Dockerfile.cpu --tag qplacer:cpu .
  docker run --rm -it -v "$(pwd)":/Qplacer -w /Qplacer/qplacer qplacer:cpu bash
  ```

#### Compile Operators
```bash
./compile.sh            # Auto-detects CPU cores, RAM, PyTorch C++ ABI, and CUDA
./compile.sh --clean    # Clean build/ before rebuilding
./compile.sh --cpu      # Force CPU-only build (or --cuda for CUDA)
./compile.sh OFF        # Build against upstream thirdparty/DREAMPlace submodule
```

#### Run Individual Stages
```bash
# 1. Generate benchmark files (benchmarks/ and test/)
python qplacer_bm/benchmark_generation.py \
  --benchmark qplacer_bm/benchmark_params.json \
  --topology grid-25 --suffix wp_wf

# 2. Run placement engine (outputs .gp.def, .lg.def, and layout plots in results/)
python qplacer_engine/Placer.py test/grid-25/wp_wf/grid-25_wp_wf.json  # add --cpu to force CPU
```

</details>

---

## Evaluation

A compact 5-file `grid-25` reference dataset is bundled in [`qplacer/results/grid-25/`](qplacer/results/grid-25/) (`grid-25.lef`, `metadata.json`, `wp_wf_03.lg.def`, `classical.lg.def`, `default.lg.def`). Run the evaluation pipeline directly inside the container:

```bash
python qplacer_eval/device_characterization.py
python qplacer_eval/circuit_simulation.py
```

See [`qplacer/qplacer_eval/README.md`](qplacer/qplacer_eval/README.md) and [`qplacer/evaluation/README.md`](qplacer/evaluation/README.md) for detailed configuration options.

---

## Repository Structure

```text
QPlacer/
├── Makefile                    # Auto-detecting CUDA/CPU Docker workflow
├── CMakeLists.txt              # Top-level C++/CUDA PyTorch extension build
├── docker/                     # Dockerfile.gpu, Dockerfile.cpu, and requirements.txt
├── images/                     # Architecture & layout overview figures
└── qplacer/
    ├── run_qplacer.py          # Unified CLI (benchmark -> placement -> evaluation)
    ├── compile.sh              # Memory- & architecture-aware operator build script
    ├── cmake/                  # PyTorch C++/CUDA CMake helper module
    ├── qplacer_bm/             # Topology, frequency assignment, LEF/DEF/JSON I/O & collision checker
    ├── qplacer_engine/         # Analytical placer + C++/CUDA ops (frequency_repulsion, qGDP legalizers)
    ├── qplacer_eval/           # Device characterization & circuit simulation CLI scripts
    ├── evaluation/             # FastSC-based crosstalk & decoherence simulation models
    └── results/grid-25/        # Compact 5-file reference benchmark for evaluation
```

---

## Citation

If you find QPlacer or qGDP useful in your research, please cite:

```bibtex
@inproceedings{zhang2025qplacer,
  title     = {QPlacer: Frequency-Aware Component Placement for Superconducting Quantum Computers},
  author    = {Zhang, Junyao and Wang, Hanrui and Ding, Qi and Gu, Jiaqi and Assouly, Reouven and Oliver, William D. and Han, Song and Brown, Kenneth R. and Li, Hai ``Helen'' and Chen, Yiran},
  booktitle = {Proceedings of the 52nd Annual International Symposium on Computer Architecture (ISCA)},
  year      = {2025},
  doi       = {10.1145/3695053.3730994}
}

@inproceedings{zhang2025qgdp,
  title     = {qGDP: Quantum Legalization and Detailed Placement for Superconducting Quantum Computers},
  author    = {Zhang, Junyao and Zhou, Guanglei and Cheng, Feng and Ku, Jonathan Hao-Cheng and Ding, Qi and Gu, Jiaqi and Wang, Hanrui and Li, Hai ``Helen'' and Chen, Yiran},
  booktitle = {Design, Automation and Test in Europe Conference (DATE)},
  year      = {2025},
  doi       = {10.23919/DATE64628.2025.10993236}
}
```

## Contact

For questions, bug reports, or collaboration, please open an issue on [GitHub Issues](https://github.com/JJJayyyy/Qplacer/issues).
