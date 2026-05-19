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
14. [How Generation Works: Question Bank vs Generator](#14-how-generation-works-question-bank-vs-generator)
15. [Maximum Questions per Domain](#15-maximum-questions-per-domain)
16. [Generate Self-Contained Prompt Folders](#16-generate-self-contained-prompt-folders)
17. [Dashboard (Web UI)](#17-dashboard-web-ui)
18. [Troubleshooting](#18-troubleshooting)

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

### Chemistry (PB-MS/MS analytical chemistry)

```bash
python -m axiombench.main --category chemistry --count 5
```

Generates file-backed PB-MS/MS lipid-site elucidation tasks with noisy peak tables and exact JSON outputs.

### Polymorph conformational analysis

```bash
python -m axiombench.main --category polymorph --count 5
```

Generates coordinate-file tasks requiring torsion-angle calculation, regression, and exact CSV answers.

### Computer science / data engineering

```bash
python -m axiombench.main --category computer_science --count 5
```

Generates multi-system reconciliation tasks with order, banking, and shipping resource files.

### Engineering inverse modeling

```bash
python -m axiombench.main --category engineering --count 5
```

Generates physically modeled cracked-beam inverse problems with modal data, static deflection, specimen metadata, and exact JSON outputs.

---

## 4. Generate Across All Domains

```bash
python -m axiombench.main --category all --count 50
```

Distributes 50 tasks across all active domains. Current categories are `logic`, `math`, `coding`, `constraint`, `graph`, `chemistry`, `polymorph`, `computer_science`, and `engineering`. If Docker is unavailable, `coding` is skipped and the remaining domains share the count.

Distribution rule: if count is not divisible by the number of active domains, the first `count % active_domain_count` domains get one extra task.

```bash
# With 9 active domains, 51 tasks → first 6 domains get 6 tasks, remaining 3 get 5 tasks.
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

## 14. How Generation Works: Question Bank vs Generator

AxiomBench is mostly **not** a static question bank. It is a generator pipeline:

```text
sample internal structure → solve deterministically → verify independently → render prompt → export files
```

That means a run does not pull pre-written prompts from a database. Instead, each domain has one or more **task families** or **templates**, and the generator samples parameters for that family. The solver computes the golden answer from the internal structure or exported resource files, and the verifier checks the answer before the task is accepted.

Important consequences:

- You can request many tasks with `--count`, but uniqueness depends on the parameter space of that domain.
- The CLI currently accepts `--count` values from `1` to `10000` per run.
- The engine retries up to `50 × count` attempts per category to collect the requested number of accepted tasks.
- Accepted tasks are exported both into a dataset file and into individual `datasets/task_<id>/` folders.
- For file-backed deep domains, the folder contains the prompt, resources, reference solution, and machine-readable golden outputs together.

The current task families are:

| Category | Task family style |
|---|---|
| `logic` | randomized seating / placement constraint systems |
| `math` | six symbolic/number-theory families |
| `coding` | nine code-tracing / execution families; Docker required |
| `constraint` | worker scheduling, resource allocation, assignment optimization |
| `graph` | shortest path, topological ordering, cycle detection, connected components |
| `chemistry` | PB-MS/MS lipid double-bond site elucidation |
| `polymorph` | conformational torsion + IR regression analysis |
| `computer_science` | multi-system reconciliation; currently one canonical scenario |
| `engineering` | cracked-beam inverse structural-health modeling |

---

## 15. Maximum Questions per Domain

There are two different meanings of “maximum”:

1. **CLI maximum per run:** `10000` requested accepted tasks for any single category.
2. **Unique-core maximum:** how many genuinely different underlying task instances exist before repeats become likely or guaranteed.

| Category | CLI max per run | Current unique-core capacity |
|---|---:|---|
| `logic` | 10000 | Very large. Samples 6–8 entities from 12 names and 4–7 constraints from seven constraint types. Repeats are possible but unlikely at normal counts. |
| `math` | 10000 | Large but template-bounded. Six families: CRT, polynomial composition, Diophantine filter, modular chain, polynomial GCD roots, and number-theory filter. |
| `coding` | 10000 | Medium. Nine code patterns with bounded parameters. Requires Docker for real execution. |
| `constraint` | 10000 | Large. Three OR-Tools families with randomized dimensions, weights, costs, and capacities. |
| `graph` | 10000 | Large. Four graph families with 4–20 nodes and 3–40 edges. |
| `chemistry` | 10000 | About 1,365 distinct double-bond-position answer cores, plus many noisy peak/intensity/background variants. |
| `polymorph` | 10000 | Extremely large. Samples 12 torsion angles from 22–177°, plus spectral phase/base/amplitude choices. |
| `computer_science` | 10000 | Currently **1 canonical scenario**. You can generate many folders, but the underlying reconciliation case repeats until we add more variants. |
| `engineering` | 10000 | Currently about **180 physical specimen cores**: 6 crack locations × 6 stiffness levels × 5 damping levels. |

Practical advice:

- For high variety today, use `logic`, `math`, `constraint`, `graph`, `polymorph`, and `engineering`.
- Avoid large `computer_science` runs until we add more scenario variants.
- If you want thousands of deep engineering/chemistry tasks, the next upgrade should expand their parameter spaces and add more task families per category.

---

## 16. Generate Self-Contained Prompt Folders

Every CLI generation run writes two kinds of output:

1. A dataset file, e.g. `datasets/engineering_20260519T120000.json`.
2. One self-contained folder per accepted task, e.g. `datasets/task_7c64274d-0ead-4229-a6d3-c486e095f1c5/`.

### Generate one engineering prompt with all details

```bash
python -m axiombench.main --category engineering --count 1
```

After the run, inspect the newest task folder:

```bash
# PowerShell
Get-ChildItem datasets -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
```

Typical folder contents:

```text
datasets/task_<id>/
├── prompt.txt                  # prompt given to the model
├── resources.zip               # zipped input files for /app/data/
├── sources.txt                 # manifest explaining files and expected outputs
├── golden_response.txt         # human-readable answer
├── golden_response.json        # machine-readable golden answer
├── details.txt                 # category, difficulty, source metadata
├── dataset.json                # structured task metadata
├── solution.py                 # reference solution when available
├── expected_outputs/           # exact files the solver should create
│   └── results.json            # engineering expected output
├── modal_test.csv              # loose copy of input resource
├── static_tip_deflection.txt   # loose copy of input resource
└── specimen_metadata.json      # loose copy of input resource
```

For other deep domains, expected outputs differ:

| Category | Required model output | Expected output file in folder |
|---|---|---|
| `chemistry` | `/app/output/output.json` | `expected_outputs/output.json` |
| `polymorph` | `/app/output/TB3_Conf_Answers.csv` | `expected_outputs/TB3_Conf_Answers.csv` |
| `computer_science` | `/app/output/reconciliation.csv` and `/app/output/summary.json` | `expected_outputs/reconciliation.csv`, `expected_outputs/summary.json` |
| `engineering` | `/app/output/results.json` | `expected_outputs/results.json` |

### Generate each deep domain

```bash
python -m axiombench.main --category chemistry --count 1
python -m axiombench.main --category polymorph --count 1
python -m axiombench.main --category computer_science --count 1
python -m axiombench.main --category engineering --count 1
```

### Generate many task folders

```bash
python -m axiombench.main --category engineering --count 25
```

This creates 25 accepted engineering tasks if the solver/verifier accepts them. Each accepted task gets its own `datasets/task_<uuid>/` folder with prompt, resources, golden answer, details, and expected output files.

### Generate JSONL instead of JSON

```bash
python -m axiombench.main --category engineering --count 25 --format jsonl
```

The per-task folders are still generated; `--format` only controls the aggregate dataset file format.

---

## 17. Dashboard (Web UI)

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


---

## 18. Troubleshooting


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
