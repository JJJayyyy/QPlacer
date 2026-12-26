# QPlacer Analysis Scripts

## Setup

### Environment Setup

```bash
conda create -n qplacer_eval python=3.9
conda activate qplacer_eval
pip install -r docker/requirements.txt
```


## Files

### 1. `device_characterization.py`
**Purpose**: Characterize quantum device layouts and analyze frequency collisions

**Functionality**:
- Loads placement results from `results/` directory
- Analyzes collision patterns for different placement strategies
- Computes metrics: edge collisions, qubit adjacency, hotspot areas
- Outputs: `device_data.pkl`

**Usage**:
```bash
python device_characterization.py
```

### 2. `circuit_simulation.py`
**Purpose**: Simulate quantum circuit execution on characterized devices

**Functionality**:
- Loads device characterization data from `device_data.pkl`
- Simulates quantum circuits on different device layouts
- Computes success rates considering crosstalk and decoherence
- Outputs: `simulation_result/result_{classic,qplacer,human}.pkl`

**Usage**:
```bash
python circuit_simulation.py
```

## Workflow

```
Placement Results → device_characterization.py → device_data.pkl
                                                         ↓
                                        circuit_simulation.py → simulation_result/
```

## Dependencies

All evaluation scripts share the lightweight dependency list in `docker/requirements.txt` (`numpy`, `scipy`, `networkx`, `shapely`, `matplotlib`, `qiskit==0.39.5`) — no `qiskit-metal` or `geopandas` required.

## Configuration

### device_characterization.py
- `TOPOLOGY`: Device topology to analyze
- `PLACEMENT_LIST`: Placement strategies to compare
- `OUTPUT_FILE`: Output data file

### circuit_simulation.py
- `TOPOLOGY`: Device topology
- `CIRCUITS`: Quantum circuits to simulate
- `NUM_MAPPING`: Number of qubit mappings to test
- `RESULT_DIR`: Output directory for results

## Example: Grid-25 Topology

A compact evaluation example for **grid-25** (5×5 grid topology) is bundled in `../results/grid-25/` with only 5 files:
- `grid-25.lef` — shared LEF macro definitions
- `metadata.json` — connectivity graph, qubit/coupler frequencies, and design parameters
- `wp_wf_03.lg.def` — QPlacer frequency-aware placement
- `classical.lg.def` — Traditional wirelength-driven placement
- `default.lg.def` — Human-designed placement

Run from the `qplacer/` directory:
```bash
python qplacer_eval/device_characterization.py
python qplacer_eval/circuit_simulation.py
```
