# AxiomBench

A locally hosted synthetic benchmark and reasoning-task generation engine. AxiomBench algorithmically generates verifiable AI evaluation prompts across five domains — logic reasoning, mathematics, coding, constraint optimization, and graph reasoning — and exports them as structured JSON datasets with provably correct golden responses.

**Core philosophy: "solver owns truth."** Every problem is built as an internal data structure, solved deterministically, independently verified, and only then rendered into natural language. No human annotation required.

---

## Table of Contents

- [Features](#features)
- [Architecture Overview](#architecture-overview)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Docker Setup (required for coding tasks)](#docker-setup)
- [Running the Engine](#running-the-engine)
- [CLI Reference](#cli-reference)
- [Output Format](#output-format)
- [Project Structure](#project-structure)
- [Running Tests](#running-tests)
- [Configuration](#configuration)
- [Roadmap](#roadmap)

---

## Features

- **Five task domains**: logic reasoning, mathematics, coding (code-tracing), constraint optimization, graph reasoning
- **Dual-algorithm verification**: every answer is cross-checked by an independent algorithm before acceptance
- **Difficulty scoring**: calibrated 1–10 score per task based on structural complexity
- **Docker sandbox**: coding tasks execute in an isolated container — no host risk
- **Adversarial generation**: Hypothesis-driven boundary-value exploration for edge cases
- **Structured JSON output**: datasets with golden responses ready for AI model evaluation
- **JSON Lines logging**: full audit trail of every acceptance, rejection, and error

---

## Architecture Overview

```
CLI (main.py)
    └── Orchestrator (orchestrator.py)
            ├── Generator  →  builds internal problem structure
            ├── Solver     →  computes deterministic answer
            ├── Verifier   →  independently confirms answer
            ├── Scorer     →  assigns difficulty score
            └── Exporter   →  writes JSON dataset + manifest
```

Each stage is independently testable. A failure at any stage discards the task and logs the reason — the run never halts.

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | 3.14 tested |
| Docker Desktop | 4.x+ | Required for coding tasks only |
| pip | latest | For installing dependencies |

---

## Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd AxiomBench
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

The `requirements.txt` pins the following packages:

| Package | Purpose |
|---|---|
| `pydantic>=2.0,<3.0` | Task schema validation |
| `sympy>=1.12,<2.0` | Math solver and verifier |
| `networkx>=3.0,<4.0` | Graph solver and verifier |
| `ortools>=9.7,<10.0` | Constraint optimization (OR-Tools CP-SAT) |
| `hypothesis>=6.0,<7.0` | Adversarial edge-case generation |
| `docker>=6.0,<8.0` | Docker SDK for Python (sandbox) |

### 4. Verify the installation

```bash
python -c "import axiombench; print('OK')"
```

---

## Docker Setup

Docker is required **only for coding tasks**. If Docker is unavailable, the engine automatically disables the coding generator and continues with the other four domains.

### Install Docker Desktop

Download from [https://www.docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop) and start it.

### Build the sandbox image

```bash
docker build -t axiombench-sandbox:latest axiombench/sandbox/
```

Or let the engine build it automatically on first use:

```bash
python -m axiombench.main --category coding --count 1
```

The sandbox image uses `python:3.11-slim` with no network access and enforces:
- CPU time limit: 10 seconds
- Memory limit: 128 MB
- stdout/stderr truncated to 512 KB

---

## Running the Engine

All commands are run from the `AxiomBench/` root directory.

### Generate 10 logic tasks

```bash
python -m axiombench.main --category logic --count 10
```

### Generate 50 math tasks

```bash
python -m axiombench.main --category math --count 50
```

### Generate 20 tasks across all five domains

```bash
python -m axiombench.main --category all --count 20
```

Tasks are distributed evenly: 4 per domain (with the first domain getting an extra task if count is not divisible by 5).

### Generate tasks with a difficulty filter

Only accept tasks with difficulty between 5 and 8:

```bash
python -m axiombench.main --category graph --count 30 --difficulty 5 8
```

### Enable verbose (DEBUG) logging

```bash
python -m axiombench.main --category constraint --count 10 --verbose
```

### Generate coding tasks (requires Docker)

```bash
python -m axiombench.main --category coding --count 5
```

---

## CLI Reference

```
python -m axiombench.main --category CATEGORY --count N [--difficulty MIN MAX] [--verbose]
```

| Flag | Required | Type | Description |
|---|---|---|---|
| `--category` | Yes | string | `logic`, `math`, `coding`, `constraint`, `graph`, or `all` |
| `--count` | Yes | int | Number of tasks to generate (1–10,000) |
| `--difficulty` | No | int int | Difficulty filter: `min max` both in [1, 10] |
| `--verbose` | No | flag | Enable DEBUG-level logging |

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success — at least one task accepted |
| 1 | Invalid CLI arguments |
| 2 | Zero tasks accepted |
| 3 | Unrecoverable startup failure |

### Progress output

Each accepted task prints a progress line:

```
[ACCEPTED] id=<uuid> category=logic difficulty=7 method=standard
```

### Summary output

```
Generation complete.
  Accepted: 18
  Rejected: 2 (pipeline_failure: 2)
  Output: datasets/logic_20240101T120000.json
```

---

## Output Format

### Dataset file

Saved to `datasets/{category}_{timestamp}.json`:

```json
{
  "metadata": {
    "category": "logic",
    "generation_timestamp": "20240101T120000",
    "task_count": 10
  },
  "tasks": [
    {
      "id": "3f4a1b2c-...",
      "category": "logic",
      "difficulty": 7,
      "prompt": "There are 4 people to be seated in 4 positions: Alice, Bob, Carol, Dave. ...",
      "golden_response": {
        "answer": "[('Alice', 'Carol', 'Bob', 'Dave')]",
        "reasoning": ["Computed by solver."]
      },
      "verification": {
        "method": "solver_verification",
        "metadata": {
          "generation_method": "standard"
        }
      }
    }
  ]
}
```

### Manifest file

`datasets/manifest.json` tracks all generated datasets:

```json
{
  "datasets/logic_20240101T120000.json": {
    "category": "logic",
    "task_count": 10,
    "generation_timestamp": "20240101T120000",
    "file_path": "datasets/logic_20240101T120000.json"
  }
}
```

### Log file

`logs/run_{timestamp}.log` — one JSON object per line:

```jsonl
{"iso_timestamp": "2024-01-01T12:00:01.123456+00:00", "event": "task_accepted", "task_id": "3f4a...", "category": "logic", "difficulty": 7, "generation_method": "standard"}
{"iso_timestamp": "2024-01-01T12:00:02.456789+00:00", "event": "task_rejected", "category": "math", "rejection_reason": "verifier_mismatch", "internal_structure": {...}}
```

---

## Project Structure

```
AxiomBench/
├── axiombench/
│   ├── main.py                        # CLI entry point
│   ├── orchestrator.py                # Pipeline orchestration
│   ├── schema.py                      # Pydantic Task models
│   ├── generators/
│   │   ├── base.py                    # BaseGenerator ABC
│   │   ├── logic_generator.py         # Seating/ordering puzzles
│   │   ├── math_generator.py          # SymPy-based math tasks
│   │   ├── coding_generator.py        # Code-tracing templates
│   │   ├── constraint_generator.py    # OR-Tools scheduling/allocation
│   │   └── graph_generator.py         # NetworkX graph tasks
│   ├── solvers/
│   │   ├── logic_solver.py
│   │   ├── math_solver.py
│   │   ├── coding_solver.py
│   │   ├── constraint_solver.py
│   │   └── graph_solver.py
│   ├── verifiers/
│   │   ├── logic_verifier.py
│   │   ├── math_verifier.py
│   │   ├── coding_verifier.py
│   │   ├── constraint_verifier.py
│   │   └── graph_verifier.py
│   ├── sandbox/
│   │   ├── docker_sandbox.py          # Container lifecycle management
│   │   └── Dockerfile                 # Sandbox image definition
│   ├── scoring/
│   │   └── difficulty_scorer.py       # Unified difficulty scoring
│   ├── adversarial/
│   │   └── adversarial_generator.py   # Hypothesis-driven edge cases
│   ├── export/
│   │   ├── dataset_exporter.py        # JSON file writing
│   │   └── manifest.py                # Manifest management
│   └── logging/
│       └── structured_logger.py       # JSON Lines logger
├── tests/                             # 505 unit tests
├── datasets/                          # Generated datasets (auto-created)
├── logs/                              # Run logs (auto-created)
├── requirements.txt
├── README.md
└── how_to.md
```

---

## Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run a specific test file
python -m pytest tests/test_logic_solver_verifier.py -v

# Run tests for a specific domain
python -m pytest tests/test_math_generator.py tests/test_math_solver_verifier.py -v

# Skip slow adversarial tests
python -m pytest tests/ --ignore=tests/test_adversarial_generator.py -q
```

The full suite (excluding adversarial) runs in under 15 seconds.

---

## Configuration

No configuration file is required. All parameters are passed via CLI flags.

The following constants can be adjusted in source if needed:

| Location | Constant | Default | Description |
|---|---|---|---|
| `sandbox/docker_sandbox.py` | `CPU_LIMIT_SECONDS` | 10 | Sandbox CPU time limit |
| `sandbox/docker_sandbox.py` | `MEMORY_LIMIT_MB` | 128 | Sandbox memory limit |
| `sandbox/docker_sandbox.py` | `OUTPUT_TRUNCATE_BYTES` | 524288 | Max stdout/stderr size |
| `main.py` | `COUNT_MAX` | 10000 | Maximum `--count` value |

---

## Roadmap

| Phase | Status | Description |
|---|---|---|
| Phase 1 | ✅ Complete | Local generators, JSON export, CLI, Docker sandbox, logging |
| Phase 2 | Planned | Validators, difficulty calibration, CSV/JSONL/HuggingFace export |
| Phase 3 | Planned | FastAPI layer, Dashboard UI, Benchmark Runner |
| Phase 4 | Planned | Image/chart reasoning domain |
