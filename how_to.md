# AxiomBench — How-To Guide

Practical recipes for every common use case. Each section is self-contained — jump to what you need.

---

## Table of Contents

1. [First-Time Setup](#1-first-time-setup)
2. [Generate Your First Dataset](#2-generate-your-first-dataset)
3. [Generate Tasks by Domain](#3-generate-tasks-by-domain)
4. [Generate Across All Domains](#4-generate-across-all-domains)
5. [Filter by Difficulty](#5-filter-by-difficulty)
6. [Generate Coding Tasks (Docker)](#6-generate-coding-tasks-docker)
7. [Read and Use a Dataset File](#7-read-and-use-a-dataset-file)
8. [Inspect the Manifest](#8-inspect-the-manifest)
9. [Read the Run Log](#9-read-the-run-log)
10. [Run with Verbose Logging](#10-run-with-verbose-logging)
11. [Use the Python API Directly](#11-use-the-python-api-directly)
12. [Run the Test Suite](#12-run-the-test-suite)
13. [Extend with a New Generator](#13-extend-with-a-new-generator)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. First-Time Setup

### Install Python dependencies

```bash
cd AxiomBench
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### Verify the install

```bash
python -c "from axiombench.schema import Task; print('Schema OK')"
python -c "import sympy, networkx, ortools; print('Libraries OK')"
```

### (Optional) Build the Docker sandbox image

Only needed if you plan to generate coding tasks:

```bash
docker build -t axiombench-sandbox:latest axiombench/sandbox/
```

---

## 2. Generate Your First Dataset

```bash
python -m axiombench.main --category logic --count 5
```

Expected output:

```
[ACCEPTED] id=3f4a1b2c-... category=logic difficulty=6 method=standard
[ACCEPTED] id=7e9d0a1f-... category=logic difficulty=4 method=standard
...

Generation complete.
  Accepted: 5
  Rejected: 0
  Output: datasets/logic_20240101T120000.json
```

The dataset file and a log file are created automatically. The `datasets/` and `logs/` directories are created on first run if they don't exist.

---

## 3. Generate Tasks by Domain

### Logic reasoning (seating arrangements, ordering puzzles)

```bash
python -m axiombench.main --category logic --count 20
```

Generates tasks like: *"There are 5 people to be seated. Alice cannot sit next to Bob. Carol must sit at position 1. Determine the valid arrangements."*

### Mathematics (number theory, algebra, symbolic reasoning)

```bash
python -m axiombench.main --category math --count 20
```

Generates tasks like: *"Find all roots of the polynomial: x**3 - 6*x**2 + 11*x - 6 = 0."*

### Constraint optimization (scheduling, allocation, assignment)

```bash
python -m axiombench.main --category constraint --count 20
```

Generates tasks like: *"Schedule 3 workers over 5 days with 2 shifts per day, ensuring each shift is covered by exactly one worker."*

### Graph reasoning (shortest path, cycles, components)

```bash
python -m axiombench.main --category graph --count 20
```

Generates tasks like: *"Find the shortest path from node 0 to node 7 in the following graph. Nodes: [0, 1, 2, ...]. Edges: [(0, 1), (1, 3), ...]."*

### Coding (code-tracing, output prediction)

```bash
python -m axiombench.main --category coding --count 10
```

Requires Docker. Generates tasks like: *"What is the output of this Python code?"* followed by a factorial or list comprehension snippet.

---

## 4. Generate Across All Domains

```bash
python -m axiombench.main --category all --count 50
```

Distributes 50 tasks across all active domains (10 per domain). If Docker is unavailable, coding is skipped and the remaining 4 domains share the count.

Distribution rule: if count is not divisible by 5, the first `count % 5` domains get one extra task.

```bash
# 51 tasks → logic:11, math:10, coding:10, constraint:10, graph:10
python -m axiombench.main --category all --count 51
```

---

## 5. Filter by Difficulty

Only accept tasks with difficulty score between 4 and 7 (inclusive):

```bash
python -m axiombench.main --category math --count 30 --difficulty 4 7
```

Tasks outside the range are generated and verified but not written to the dataset. They appear in the rejection summary as `difficulty_filter`.

Generate only hard tasks (difficulty 8–10):

```bash
python -m axiombench.main --category graph --count 50 --difficulty 8 10
```

Generate only easy tasks (difficulty 1–3):

```bash
python -m axiombench.main --category logic --count 20 --difficulty 1 3
```

---

## 6. Generate Coding Tasks (Docker)

### Prerequisites

1. Docker Desktop must be running.
2. The sandbox image must be built (or will be built automatically).

### Build the image manually

```bash
docker build -t axiombench-sandbox:latest axiombench/sandbox/
```

### Generate coding tasks

```bash
python -m axiombench.main --category coding --count 10
```

### What happens if Docker is unavailable

The engine detects Docker unavailability at startup and prints a warning:

```
Warning: Docker is not available. Coding_Generator disabled for this run.
```

It then continues generating tasks for all other active domains. If you used `--category coding` specifically, the run exits with code 3.

### Resource limits enforced per container

| Limit | Value |
|---|---|
| CPU time | 10 seconds |
| Memory | 128 MB |
| Network | Disabled |
| stdout/stderr | Truncated to 512 KB |

---

## 7. Read and Use a Dataset File

Dataset files are at `datasets/{category}_{timestamp}.json`.

### Load in Python

```python
import json
from pathlib import Path

dataset_path = Path("datasets/logic_20240101T120000.json")
data = json.loads(dataset_path.read_text(encoding="utf-8"))

print(f"Category: {data['metadata']['category']}")
print(f"Task count: {data['metadata']['task_count']}")

for task in data["tasks"]:
    print(f"\nID: {task['id']}")
    print(f"Difficulty: {task['difficulty']}")
    print(f"Prompt: {task['prompt'][:100]}...")
    print(f"Answer: {task['golden_response']['answer']}")
```

### Load as Pydantic Task objects

```python
import json
from pathlib import Path
from axiombench.schema import Task

data = json.loads(Path("datasets/logic_20240101T120000.json").read_text())
tasks = [Task(**t) for t in data["tasks"]]

# Access typed fields
for task in tasks:
    print(task.id, task.category, task.difficulty)
    print(task.prompt)
    print(task.golden_response.answer)
    print(task.golden_response.reasoning)
```

### Filter tasks by difficulty

```python
hard_tasks = [t for t in tasks if t.difficulty >= 7]
easy_tasks = [t for t in tasks if t.difficulty <= 3]
```

### Export prompts for evaluation

```python
prompts = [
    {"id": t.id, "prompt": t.prompt, "answer": t.golden_response.answer}
    for t in tasks
]

import json
Path("eval_prompts.json").write_text(json.dumps(prompts, indent=2))
```

---

## 8. Inspect the Manifest

The manifest at `datasets/manifest.json` tracks every generated dataset file:

```python
import json
from pathlib import Path

manifest = json.loads(Path("datasets/manifest.json").read_text())

for file_path, entry in manifest.items():
    print(f"{file_path}: {entry['task_count']} tasks, category={entry['category']}")
```

---

## 9. Read the Run Log

Log files are at `logs/run_{timestamp}.log` in JSON Lines format (one JSON object per line).

### Read all log entries

```python
import json
from pathlib import Path

log_path = Path("logs/run_20240101T120000.log")
entries = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]

# Count acceptances and rejections
accepted = [e for e in entries if e["event"] == "task_accepted"]
rejected = [e for e in entries if e["event"] == "task_rejected"]
errors = [e for e in entries if e["event"] == "exception"]

print(f"Accepted: {len(accepted)}, Rejected: {len(rejected)}, Errors: {len(errors)}")
```

### Find rejection reasons

```python
from collections import Counter

reasons = Counter(e["rejection_reason"] for e in rejected)
for reason, count in reasons.most_common():
    print(f"  {reason}: {count}")
```

### Find all exceptions

```python
for e in errors:
    print(f"Module: {e['module']}")
    print(f"Error: {e['exception_type']}: {e['message']}")
    print()
```

---

## 10. Run with Verbose Logging

```bash
python -m axiombench.main --category logic --count 5 --verbose
```

Verbose mode sets DEBUG-level logging. The log file will contain additional internal structure details for each generation step, useful for diagnosing why tasks are being rejected.

---

## 11. Use the Python API Directly

You can use any component independently without going through the CLI.

### Run the full pipeline for a single task

```python
from axiombench.generators.logic_generator import LogicGenerator
from axiombench.solvers.logic_solver import LogicSolver
from axiombench.verifiers.logic_verifier import LogicVerifier
from axiombench.scoring.difficulty_scorer import DifficultyScorer
from axiombench.logging.structured_logger import StructuredLogger
from axiombench.orchestrator import run_pipeline

logger = StructuredLogger(run_timestamp="test", log_dir="logs")
scorer = DifficultyScorer()

task = run_pipeline(
    generator=LogicGenerator(),
    solver=LogicSolver(),
    verifier=LogicVerifier(),
    scorer=scorer,
    logger=logger,
    params={"entity_count": 4, "constraint_count": 3},
    generation_method="standard",
)

if task:
    print(task.prompt)
    print(task.golden_response.answer)

logger.close()
```

### Generate a structure and solve it manually

```python
from axiombench.generators.math_generator import MathGenerator
from axiombench.solvers.math_solver import MathSolver
from axiombench.verifiers.math_verifier import MathVerifier

gen = MathGenerator()
sol = MathSolver()
ver = MathVerifier()

structure = gen.generate_structure(task_type="polynomial_roots")
answer = sol.solve(structure)
is_valid = ver.verify(structure, answer)

print(f"Prompt: {gen.render_prompt(structure)}")
print(f"Answer: {answer}")
print(f"Verified: {is_valid}")
```

### Use the adversarial generator

```python
from axiombench.adversarial.adversarial_generator import AdversarialGenerator
from axiombench.generators.graph_generator import GraphGenerator
from axiombench.solvers.graph_solver import GraphSolver
from axiombench.verifiers.graph_verifier import GraphVerifier
from axiombench.scoring.difficulty_scorer import DifficultyScorer
from axiombench.logging.structured_logger import StructuredLogger
from axiombench.orchestrator import run_pipeline

logger = StructuredLogger(run_timestamp="adv_test", log_dir="logs")
scorer = DifficultyScorer()
gen = GraphGenerator()
sol = GraphSolver()
ver = GraphVerifier()

def pipeline_fn(params, generation_method="adversarial"):
    return run_pipeline(gen, sol, ver, scorer, logger, params, generation_method)

adv = AdversarialGenerator(logger=logger)
tasks = adv.run("graph", pipeline_fn, min_examples=20)

print(f"Adversarial tasks collected: {len(tasks)}")
logger.close()
```

### Export tasks to a dataset file

```python
from axiombench.export.dataset_exporter import DatasetExporter
from axiombench.export.manifest import ManifestManager

exporter = DatasetExporter(run_timestamp="20240101T120000", datasets_dir="datasets")
manifest = ManifestManager(datasets_dir="datasets")

# tasks is a list of Task objects
file_path = exporter.export(tasks, category="graph")
manifest.upsert(
    file_path=file_path,
    category="graph",
    task_count=len(tasks),
    generation_timestamp="20240101T120000",
)
print(f"Saved to: {file_path}")
```

---

## 12. Run the Test Suite

### Run all tests

```bash
python -m pytest tests/ -v
```

### Run fast (skip adversarial Hypothesis tests)

```bash
python -m pytest tests/ --ignore=tests/test_adversarial_generator.py -q
```

Expected: 505 tests, ~11 seconds.

### Run tests for a specific domain

```bash
# Logic
python -m pytest tests/test_logic_generator.py tests/test_logic_solver_verifier.py -v

# Math
python -m pytest tests/test_math_generator.py tests/test_math_solver_verifier.py -v

# Graph
python -m pytest tests/test_graph_generator.py tests/test_graph_solver_verifier.py -v

# Constraint
python -m pytest tests/test_constraint_generator.py tests/test_constraint_solver_verifier.py -v

# Coding (mock-based, no Docker needed)
python -m pytest tests/test_coding_generator.py tests/test_coding_solver_verifier.py -v
```

### Run Docker-related tests (mock-based)

```bash
python -m pytest tests/test_docker_sandbox.py tests/test_docker_sandbox_execute.py tests/test_docker_unavailability.py -v
```

### Run CLI tests

```bash
python -m pytest tests/test_main.py -v
```

### Run orchestrator tests

```bash
python -m pytest tests/test_orchestrator.py -v
```

---

## 13. Extend with a New Generator

To add a new domain (e.g., "algebra"):

### 1. Create the internal structure

```python
# axiombench/generators/algebra_generator.py
from dataclasses import dataclass
from axiombench.generators.base import BaseGenerator, InternalStructure

@dataclass
class AlgebraStructure(InternalStructure):
    expression: str
    params: dict

class AlgebraGenerator(BaseGenerator):
    category = "algebra"

    def generate_structure(self, **params) -> AlgebraStructure:
        # Build internal structure — no natural language yet
        ...

    def render_prompt(self, structure: AlgebraStructure) -> str:
        # Convert structure to natural language
        return f"Solve: {structure.expression}"

    def get_difficulty_inputs(self, structure: AlgebraStructure) -> dict:
        return {"params": structure.params}
```

### 2. Create the solver and verifier

```python
# axiombench/solvers/algebra_solver.py
from axiombench.solvers.base import BaseSolver

class AlgebraSolver(BaseSolver):
    def solve(self, structure):
        # Compute deterministic answer
        ...

# axiombench/verifiers/algebra_verifier.py
from axiombench.verifiers.base import BaseVerifier

class AlgebraVerifier(BaseVerifier):
    def verify(self, structure, solver_answer) -> bool:
        # Independently confirm the answer
        ...
```

### 3. Register in main.py

Add to the `_build_domain_registry` function in `axiombench/main.py`:

```python
from axiombench.generators.algebra_generator import AlgebraGenerator
from axiombench.solvers.algebra_solver import AlgebraSolver
from axiombench.verifiers.algebra_verifier import AlgebraVerifier

registry["algebra"] = (AlgebraGenerator(), AlgebraSolver(), AlgebraVerifier())
```

### 4. Add to VALID_CATEGORIES

In `axiombench/main.py`:

```python
VALID_CATEGORIES = ("logic", "math", "coding", "constraint", "graph", "algebra")
```

---

## 15. Dashboard (Web UI)

AxiomBench includes a FastAPI-based local dashboard for browsing datasets, monitoring generation runs, and downloading exports.

### Start the dashboard

```bash
cd AxiomBench
python -m axiombench.app
```

Then open `http://127.0.0.1:8000` in your browser.

### API endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Glassmorphic dashboard UI |
| `/api/status` | GET | Engine status, Docker availability, config |
| `/api/stats` | GET | Task counts by category and difficulty |
| `/api/datasets` | GET | List all dataset files |
| `/api/dataset/{file}/tasks` | GET | Browse tasks with pagination, search, filters |
| `/api/dataset/{file}/download` | GET | Download a dataset file |
| `/api/logs` | GET | Recent log entries across all runs |
| `/api/log_files` | GET | List all log files |
| `/api/logs/{file}` | GET | Entries from a specific log file |
| `/api/generate` | GET | Stream task generation in real-time |
| `/docs` | GET | Interactive Swagger API docs |

### Query parameters for `/api/dataset/{file}/tasks`

```
?page=1&limit=10&search=Alice&category=logic&min_difficulty=3&max_difficulty=8
```

### Query parameters for `/api/generate`

```
?category=logic&count=10&min_diff=1&max_diff=10&fmt=json
```

Supported `fmt` values: `json`, `jsonl`, `csv`, `hf`

### Interactive API docs

FastAPI auto-generates Swagger UI at `http://127.0.0.1:8000/docs` — you can test every endpoint directly from the browser.


### "Zero tasks accepted" (exit code 2)

The pipeline is rejecting all tasks. Common causes:

- **Difficulty filter too narrow**: try widening `--difficulty` or removing it entirely.
- **Verifier mismatch**: check the log file for `task_rejected` entries with `rejection_reason: verifier_mismatch`.
- **OR-Tools infeasibility**: constraint tasks may be generating infeasible models. Check for `infeasible` rejections in the log.

```bash
# Check rejection reasons in the log
python -c "
import json; from pathlib import Path
entries = [json.loads(l) for l in Path('logs').glob('*.log') and open(sorted(Path('logs').glob('*.log'))[-1]).readlines() if l.strip()]
for e in entries:
    if e.get('event') == 'task_rejected':
        print(e['rejection_reason'])
"
```

### "Docker is not available"

- Make sure Docker Desktop is running.
- On Windows, check that Docker is set to use Linux containers.
- Try: `docker ps` — if this fails, Docker isn't running.
- The engine will automatically skip coding tasks and continue with other domains.

### "ModuleNotFoundError: No module named 'ortools'"

```bash
pip install ortools>=9.7,<10.0
```

### "ModuleNotFoundError: No module named 'sympy'"

```bash
pip install sympy>=1.12,<2.0
```

### Tests fail with import errors

Make sure you're running from the `AxiomBench/` root directory and your virtual environment is activated:

```bash
cd AxiomBench
.venv\Scripts\activate   # Windows
python -m pytest tests/ -q
```

### Slow test runs

The adversarial generator tests use Hypothesis and can be slow. Skip them for fast feedback:

```bash
python -m pytest tests/ --ignore=tests/test_adversarial_generator.py -q
```

### Dataset file grows unexpectedly large

Within the same run session (same timestamp), tasks are appended to the existing file. Each new run creates a new file. If you see a `_2` suffix on a filename, it means a file with the same name already existed from a different run.

### Log file is empty

The logger writes to `logs/run_{timestamp}.log`. If the file is empty, the run may have exited before any tasks were processed (e.g., invalid CLI args exit before the logger is initialized).
