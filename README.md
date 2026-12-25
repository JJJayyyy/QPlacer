<h1><p align="center"> QPlacer: Deep learning toolkit-enable Superconducting Physical Qubit Placement </p></h2>


#### What it is doing
An efficient tool leveraging deep learning techniques to optimize nonlinear superconducting physical qubit layouts. Developed based on [Dreamplace](https://github.com/limbo018/DREAMPlace) with flexible deep learning toolkits, it runs on both CPUs and GPUs for versatile deployment.

#### Who will benefit
Researchers on quantum hardware device design, quantum device manufacture, and quantum design automation.

#### Reference Flow
<p align="center">
    <img src="images/overview.png" width="100%">
</p>

#### Sample Result
<p align="center">
    <img src="images/demo.gif" width="25%">
    <!-- <img src="images/eagle.png" width="68%"> -->
    <img src="images/falcon.png" width="44%">
</p>


## Publications

-  Junyao Zhang, Hanrui Wang, Qi Ding, Jiaqi Gu, Reouven Assouly, William D. Oliver, Song Han, Kenneth R. Brown, Hai “Helen” Li, Yiran Chen. **“QPlacer: Frequency-Aware Placement for Superconducting Quantum Computers”**. ACM/IEEE 52nd Annual International Symposium on Computer Architecture (ISCA), 2025
  ([paper](https://arxiv.org/abs/2401.17450))
-  **(Best Paper Candidate)** Junyao Zhang, Guanglei Zhou, Feng Cheng, Jonathan Hao-Cheng Ku, Qi Ding, Jiaqi Gu, Hanrui Wang, Hai “Helen” Li, Yiran Chen. “qLDP: Quantum Legalization and Detailed Placement for Superconducting Quantum Computers”. Design, Automation & Test in Europe Conference & Exhibition (DATE), 2025 
  ([paper](https://arxiv.org/abs/2411.02447))


## Quick Start (Recommended)

After cloning the repository and starting Docker, a single `Makefile` auto-detects **Linux + NVIDIA GPU** vs **macOS (Apple Silicon / Intel) & CPU-only Linux**:

```bash
# 1. Build the matching Docker image (qplacer:cuda or qplacer:cpu) and compile C++ operators
make setup

# 2. Run end-to-end: benchmark generation -> QPlacer + Classical placement -> collision & circuit evaluation
make run TOPOLOGY=grid-25

# Or run another topology (e.g., falcon, grid-64, eagle, Aspen-11, xtree-53)
make run TOPOLOGY=falcon

# Or open an interactive shell inside the container
make shell
```

Inside the container, you can also invoke `qplacer/run_qplacer.py` directly for fine-grained control:
```bash
python run_qplacer.py --topology falcon --partition-size 0.3 --compare-classical --eval --simulate
```

## Manual Installation

This project is best built using a [Docker](https://hub.docker.com) container to streamline the process and manage all dependencies efficiently. [CMake](https://cmake.org) is adopted as the makefile system.

1. **Docker Installation:** Begin by installing Docker. Choose the appropriate version for your operating system:
   - [Windows](https://docs.docker.com/docker-for-windows/)
   - [Mac](https://docs.docker.com/docker-for-mac/)
   - [Linux](https://docs.docker.com/install/)

2. **Enabling GPU Features (Optional):** For GPU support, install [NVIDIA-docker](https://github.com/NVIDIA/nvidia-docker). This step can be skipped if GPU features are not needed.

3. **Clone the Repository:** The repository can be cloned in one of two ways:

   - **Full Recursive Clone:**
   This option clones the repository and all its submodules:

      ```bash
      git clone --recursive https://github.com/JJJayyyy/Qplacer.git
      cd Qplacer
      ```

   - **Selective Submodule Clone:** 
   This option only clones the necessary submodule of the project, which can save time and disk space:

      ```bash
      git clone https://github.com/JJJayyyy/Qplacer.git
      cd Qplacer

      git submodule init thirdparty/cub
      git submodule init thirdparty/pybind11
      git submodule init thirdparty/Limbo_qplacer_backup/limbo/thirdparty/OpenBLAS
      git submodule update
      ```

4. **Build the Docker Image:** Choose the Dockerfile matching your environment:

   - **Linux Server with NVIDIA GPU (CUDA 11.8):**
     ```bash
     docker build . --file Dockerfile --tag qplacer:cuda
     ```

   - **macOS (Apple Silicon M1–M4 / Intel) or CPU-only Linux:**
     ```bash
     docker build . --file Dockerfile.cpu --tag qplacer:cpu
     ```

5. **Launching the Container:** Start the Docker container and enter its bash environment (the `qplacer_env` conda environment and Python dependencies are pre-installed):

   - **With GPU on Linux:**
     ```bash
     docker run --gpus 1 --name qplacer_container -it -v $(pwd):/Qplacer -w /Qplacer qplacer:cuda bash
     ```

   - **On macOS or CPU-only Linux:**
     ```bash
     docker run --name qplacer_container -it -v $(pwd):/Qplacer -w /Qplacer qplacer:cpu bash
     ```

6. **Build:**
   Navigate to the `qplacer` directory and run `compile.sh` (automatically detects CPU cores, PyTorch ABI, and CUDA availability):
    ```bash
    cd qplacer
    ./compile.sh
    ```
    Where `build` is the directory used to compile the code, and `qplacer/operators` is where compiled operators are installed.

    - **Useful build flags:**
      - `./compile.sh --clean`: clean `build/` before rebuilding (recommended when switching between machines or CPU/GPU containers).
      - `./compile.sh --cpu` / `./compile.sh --cuda`: explicitly force a CPU-only or CUDA build.
      - `./compile.sh OFF`: build against the upstream `thirdparty/DREAMPlace` submodule instead of the bundled backup operators (may require full recursive submodule clone and could have compatibility differences).

    `build` directory can be removed after installation if you do not need incremental compilation later. To clean, go to the root directory:

    ```bash
    rm -rf build
    ```

## Get Benchmarks

To get quantum topology benchmarks, please refer to `qplacer/qplacer_example.ipynb` (or run `python qplacer_bm/benchmark_generation.py --benchmark qplacer_bm/benchmark_params.json --topology grid-25 --suffix wp_wf`). The benchmark files and placement configuration files will be saved in `qplacer/benchmarks` and `qplacer/test`, respectively.

## Run Placer

Before running, make sure the **benchmarks** have been created and the python dependency packages/operators have been installed/built successfully.

Navigate to directory `qplacer` and run `qplacer_engine/Placer.py` with a `json` configuration file for full placement (add `--cpu` to force CPU mode even if `"gpu": 1` is set in the JSON):

```bash
python qplacer_engine/Placer.py test/grid-25/wp_wf/grid-25_wp_wf.json
```

## Evaluation and Analysis

1. **Evaluation Module:** 
Circuit evaluation framework adapted from [FastSC](https://github.com/yongshanding/FastSC). This module provides:
   - Success rate calculations considering crosstalk and decoherence
   - Quantum circuit simulation on characterized devices
   - Performance benchmarking tools

   For more details, see [qplacer/evaluation/README.md](qplacer/evaluation/README.md)

2. **QPlacer Evaluation Scripts:** 
Post-placement analysis tools for device characterization and circuit simulation. See [qplacer/qplacer_eval/README.md](qplacer/qplacer_eval/README.md) for setup and usage instructions.


## Contact
Please reach out via [GitHub Issues](https://github.com/JJJayyyy/Qplacer/issues).


## Citation
```
@misc{zhang2024qplacer,
      title={Qplacer: Frequency-Aware Component Placement for Superconducting Quantum Computers}, 
      author={Junyao Zhang and Hanrui Wang and Qi Ding and Jiaqi Gu and Reouven Assouly and William D. Oliver and Song Han and Kenneth R. Brown and Hai "Helen" Li and Yiran Chen},
      year={2024},
      eprint={2401.17450},
      archivePrefix={arXiv},
      primaryClass={quant-ph}
}
```
```
@misc{zhang2024qgdpquantumlegalizationdetailed,
      title={qGDP: Quantum Legalization and Detailed Placement for Superconducting Quantum Computers}, 
      author={Junyao Zhang and Guanglei Zhou and Feng Cheng and Jonathan Ku and Qi Ding and Jiaqi Gu and Hanrui Wang and Hai "Helen" Li and Yiran Chen},
      year={2024},
      eprint={2411.02447},
      archivePrefix={arXiv},
      primaryClass={quant-ph},
      url={https://arxiv.org/abs/2411.02447}, 
}
```
