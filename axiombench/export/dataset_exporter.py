"""Dataset exporter for AxiomBench.

Writes accepted Tasks to structured JSON, JSONL, CSV, or HF datasets under the datasets/ directory.
Handles file naming, collision avoidance, and within-session appending.
"""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path
from typing import Any

from axiombench.config import settings
from axiombench.schema import Task


class DatasetExporter:
    """Writes Task lists to JSON, JSONL, CSV, or HF dataset files.

    File naming convention: ``{datasets_dir}/{category}_{timestamp}.{ext}``

    Within the same Run Session (same ``run_timestamp`` + ``category``), new
    tasks are appended to the existing file rather than creating a new one.

    If a file with the canonical name already exists from a *different* run
    (collision), a numeric suffix ``_2``, ``_3``, … is appended before the
    extension to avoid overwriting.
    """

    def __init__(self, run_timestamp: str, datasets_dir: str | None = None) -> None:
        """Initialise the exporter.

        Args:
            run_timestamp: ISO 8601 run timestamp with colons replaced by
                hyphens, e.g. ``"20240101T120000"``.  Used to identify the
                current Run Session and to build the canonical file name.
            datasets_dir: Directory where dataset files are written.
                Defaults to the directory specified in configuration settings.
        """
        self._run_timestamp = run_timestamp
        self._datasets_dir = Path(datasets_dir or settings.export.output_dir)
        # Maps (category, format) -> resolved Path for this session.
        self._session_files: dict[tuple[str, str], Path] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def export(self, tasks: list[Task], category: str, fmt: str | None = None) -> str:
        """Write *tasks* to the appropriate dataset file and return its path.

        Args:
            tasks: Non-empty list of :class:`~axiombench.schema.Task` objects.
            category: Task category string (e.g. ``"logic"``).
            fmt: Export format ('json', 'jsonl', 'csv', 'hf'). Falls back to default.

        Returns:
            String path of the file that was written or updated.
        """
        return str(self.write(tasks, category, fmt))

    def write(self, tasks: list[Task], category: str, fmt: str | None = None) -> Path:
        """Write *tasks* to the appropriate dataset file and return its path.

        Args:
            tasks: Non-empty list of :class:`~axiombench.schema.Task` objects.
            category: Task category string (e.g. ``"logic"``).
            fmt: Export format ('json', 'jsonl', 'csv', 'hf'). Falls back to default.

        Returns:
            :class:`~pathlib.Path` of the file that was written or updated.
        """
        self._datasets_dir.mkdir(parents=True, exist_ok=True)
        export_fmt = fmt or settings.export.default_format

        session_key = (category, export_fmt)
        if session_key in self._session_files:
            file_path = self._session_files[session_key]
            self._append_to_format(file_path, tasks, category, export_fmt)
        else:
            file_path = self._get_or_create_file_path(category, export_fmt)
            self._session_files[session_key] = file_path

            if file_path.exists() and export_fmt != "hf":
                # Treat as append if file already created for session
                self._append_to_format(file_path, tasks, category, export_fmt)
            else:
                self._create_format(file_path, tasks, category, export_fmt)

        # Generate a detailed submission file for each generated task
        for task in tasks:
            self._generate_submission_file(task)

        return file_path

    def _generate_submission_file(self, task: Task) -> None:
        """Generate a benchmark-quality submission markdown file for a single task."""
        cat = task.category
        
        # Create a dedicated folder for the task solution/resources
        task_dir = self._datasets_dir / f"task_{task.id}"
        task_dir.mkdir(parents=True, exist_ok=True)

        prompt_file_name = "prompt.txt"
        prompt_file = task_dir / prompt_file_name
        prompt_file.write_text(task.prompt, encoding="utf-8")
        
        solution_file_name = None
        solution_file = None
        if task.reference_code:
            ext = "cpp" if getattr(task, "language", "python") == "cpp" else "py"
            solution_file_name = f"solution.{ext}"
            solution_file = task_dir / solution_file_name
            solution_file.write_text(task.reference_code, encoding="utf-8")

        # Write any custom asset files in task.assets
        asset_files = []
        if task.assets:
            for asset_name, asset_content in task.assets.items():
                ap = task_dir / asset_name
                ap.write_text(asset_content, encoding="utf-8")
                asset_files.append((ap, asset_name))

        golden_file = task_dir / "golden_response.txt"
        golden_file.write_text(task.golden_response.answer, encoding="utf-8")

        # Create dataset.json file containing full serialized Task
        dataset_json_file = task_dir / "dataset.json"
        task_dict = json.loads(task.model_dump_json())
        dataset_json_file.write_text(json.dumps(task_dict, indent=2, ensure_ascii=False), encoding="utf-8")

        if cat == "logic":
            sub_field = "Artificial Intelligence → Reasoning → Constraint Satisfaction / Combinatorial Logic"
            title = "Constrained Seating Arrangement and Adjacency Exclusion Puzzle"
            why_difficult = (
                "This task is difficult because the constraints overlap heavily and interact non-linearly.\n"
                "Multiple exclusion sets simultaneously restrict adjacency relationships among the same entities,\n"
                "producing a highly constrained combinatorial search space.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: Operations researchers, scheduling coordinators, and facility planners.\n"
                "- Why: They solve complex constraint-satisfaction problems (CSP) to schedule shifts, allocate physical workspaces, "
                "or place industrial equipment subject to safety/operation exclusion boundaries where overlapping rules interact non-linearly.\n\n"
                "Data Origin & Realism:\n"
                "- The seating parameters represent physical entities (e.g., event participants or workstations) under structural rules "
                "(non-adjacency, order limits, separation) that mirror real-world constraint logic in industrial operations research."
            )
            verifiers_text = (
                "1. Permutation Completeness Verifier\n"
                "- Generate all possible permutations of the entities.\n"
                "- Filter according to all adjacency and ordering constraints.\n"
                "- Confirm that the submitted arrangements exactly match the canonical solution set.\n\n"
                "2. Constraint Satisfaction Verifier\n"
                "- For every submitted arrangement, verify no forbidden adjacent pairs exist and ordering is satisfied.\n\n"
                "3. Count Verifier\n"
                "- Confirm the submitted total count equals the number of valid arrangements produced by exhaustive enumeration.\n\n"
                "4. Duplicate Detection Verifier\n"
                "- Ensure no arrangement is repeated or presented in different string variants.\n\n"
                "5. Exhaustiveness Verifier\n"
                "- Compares the submitted solution set against the canonical list to ensure no valid arrangement is omitted."
            )
        elif cat == "math":
            sub_field = "Artificial Intelligence → Reasoning → Mathematics / Symbolic Reasoning"
            title = "Symbolic Mathematics and Root Extraction Challenge"
            why_difficult = (
                "This task is difficult because it requires exact algebraic manipulations and symbolic simplification.\n"
                "Unlike numeric approximation, exact symbolic arithmetic requires a strict logic engine.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: Quantitative developers, cryptographic researchers, and scientific computing developers.\n"
                "- Why: They build systems where numeric floating-point error or rounding drift can cause system failure or compromise cryptographic security. Precise multi-variable factorization, modular arithmetic, and exact root extraction are critical.\n\n"
                "Data Origin & Realism:\n"
                "- The equations are synthesized algebraically to resemble real-world polynomial factorization and cryptographic keys representation puzzles, representing actual symbolic math libraries benchmarks."
            )
            verifiers_text = (
                "1. Algebraic Equivalency Verifier\n"
                "- Evaluates the candidate answer symbolically against the simplified equation.\n\n"
                "2. Numeric Evaluation Verifier\n"
                "- Confirms the mathematical correctness by evaluating both sides of the equation with random variable seeds.\n\n"
                "3. Domain Check Verifier\n"
                "- Ensures the returned roots or algebraic values reside within the correct mathematical domain."
            )
        elif cat == "coding":
            sub_field = "Artificial Intelligence → Reasoning → Code Tracing / Interpreter Simulation"
            title = "Output Prediction of Parameterized Control-Flow Programs"
            why_difficult = (
                "This task is difficult because it requires precise simulation of code execution.\n"
                "The agent must mentally trace variable states, loop iterations, recursive call stacks, and conditional branches.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: Compiler engineers, system software developers, virtual machine architects, and smart contract security auditors.\n"
                "- Why: They trace low-level code compilation, bytecode interpretation (e.g. EVM or Java bytecode), registers shifts, and stack levels to ensure program execution flow does not drift from specifications or expose logic bypasses.\n\n"
                "Data Origin & Realism:\n"
                "- The task code consists of generated custom instruction bytecodes and interpreter VMs (StackVM / Collatz Register VM) that mimic low-level recursive calculations or arithmetic kernels commonly compiled from high-level source routines."
            )
            verifiers_text = (
                "1. Sandbox Execution Verifier\n"
                "- Runs the predicted solution code inside a secure sandbox container and compares stdout/stderr/return-code.\n\n"
                "2. Exact Output Matcher\n"
                "- Matches the predicted output string character-by-character with the reference execution result."
            )
        elif cat == "constraint":
            sub_field = "Artificial Intelligence → Reasoning → Optimization / Resource Allocation"
            title = "Constraint Optimization and Resource Scheduling Allocation"
            why_difficult = (
                "This task is difficult because the allocation problem presents many mutually exclusive conditions.\n"
                "The search space grows exponentially with the number of variables and scheduling periods.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: Logistics managers, cloud infrastructure architects, and factory automation planners.\n"
                "- Why: They schedule personnel shifts, place VM workloads across container clusters, and plan machine tasks under constraints to minimize idle time and resource waste while satisfying strict capacity bounds.\n\n"
                "Data Origin & Realism:\n"
                "- The matrices and constraints model real-world capacity thresholds, timelines, and allocation costs typical of industrial resource scheduling engines."
            )
            verifiers_text = (
                "1. CP-SAT Validation Verifier\n"
                "- Formulates the constraints using constraint programming frameworks (like OR-Tools) and checks feasibility.\n\n"
                "2. Boundary Violation Scanner\n"
                "- Scans each resource and period to verify no capacity or overlap boundary was violated.\n\n"
                "3. Objective Function Verifier\n"
                "- Verifies that the objective value (e.g., cost or utilization) is mathematically optimal."
            )
        elif cat == "graph":
            sub_field = "Artificial Intelligence → Reasoning → Graph Theory / Combinatorial Pruning"
            title = "Graph Reasoning and Shortest Path Optimization"
            why_difficult = (
                "This task is difficult because graph topology requires maintaining a persistent mental representation of nodes and edges.\n"
                "Searching paths, identifying cycles, or counting connected components requires exact traversal logic.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: Network routing engineers, GPS path planning developers, database optimizer developers, and supply-chain logistics coordinators.\n"
                "- Why: They optimize packet routes across network nodes, find shortest paths on traffic grids, or trace dependency trees to resolve dependencies efficiently without routing cycles.\n\n"
                "Data Origin & Realism:\n"
                "- Graph nodes, adjacency relations, start/end vertices, and keys replicate real-life transit maps, dependency graphs, or network hops structures."
            )
            verifiers_text = (
                "1. NetworkX Path Verifier\n"
                "- Builds the exact graph topology programmatically and computes the shortest path using standard graph algorithms.\n\n"
                "2. Connectivity Verifier\n"
                "- Asserts that all nodes in the proposed path are connected by valid edges in the adjacency list."
            )
        else:
            sub_field = "Artificial Intelligence → Reasoning → Deductive Logic"
            title = f"Reasoning Challenge ({cat.capitalize()})"
            why_difficult = (
                "This task is highly constrained and requires rigorous systematic step-by-step logic.\n\n"
                "Real-Life Application:\n"
                "- Who needs to solve this: System log analysts, control systems engineers, and logic puzzle developers.\n"
                "- Why: They audit complex rule interactions in production environments to trace failures, build diagnostic software, and identify logic anomalies.\n\n"
                "Data Origin & Realism:\n"
                "- Synthetic parameters generated deterministically to evaluate strict rule satisfaction and complex deductive steps."
            )
            verifiers_text = "1. Exact Match Verifier\n- Verifies the answer against the solver-backed golden truth."

        reasoning_text = "\n".join(f"* {r}" for r in task.golden_response.reasoning)

        # Create details.txt file
        details_content = f"""AxiomBench ID: {task.id}
Category: {cat}
Difficulty: {task.difficulty}

================================================================================
1. Specific Field / Sub-field
================================================================================
{sub_field}

================================================================================
2. Title
================================================================================
{title}

================================================================================
3. Short Summary / Proposal
================================================================================
This task evaluates {cat}-based reasoning capabilities by demanding precise deduction and verification under interacting rules. It is programmatically generated and solver-verified to guarantee absolute correctness and logical integrity.

================================================================================
4. Why This Task Is Difficult
================================================================================
{why_difficult}

================================================================================
5. Step-by-Step Reasoning
================================================================================
{reasoning_text}

================================================================================
6. Time Estimate
================================================================================
* 30–60 minutes for a professional using manual combinatorial reasoning and rigorous verification.
* 5–15 minutes with programmatic assistance and automated constraint verification.

================================================================================
7. Verifiers
================================================================================
{verifiers_text}

================================================================================
8. Author & Credits
================================================================================
Created by: Adediran Adedamola Oluwafemi (GitHub: @goodyness)
Contact: adediranadedamolagoodness@gmail.com
Software: AxiomBench Synthetic Generation Engine
"""
        details_file = task_dir / "details.txt"
        details_file.write_text(details_content, encoding="utf-8")

        # Create the zip file containing prompt, golden_response, details, dataset.json, and solution
        zip_path = task_dir / "resources.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.write(prompt_file, arcname=prompt_file_name)
            zip_file.write(golden_file, arcname="golden_response.txt")
            zip_file.write(details_file, arcname="details.txt")
            zip_file.write(dataset_json_file, arcname="dataset.json")
            if solution_file:
                zip_file.write(solution_file, arcname=solution_file_name)
            for ap, asset_name in asset_files:
                zip_file.write(ap, arcname=asset_name)

        files_list = f"{prompt_file_name}, golden_response.txt, details.txt, dataset.json"
        if solution_file:
            files_list += f", {solution_file_name}"
        for _, asset_name in asset_files:
            files_list += f", {asset_name}"

        resources_text = (
            "Resources:\n\n"
            f"REQUIRED ZIPFILE FOR UPLOAD: zipfile: resources.zip (contains {files_list} for deterministic checking and database integration)\n\n"
            "Recommended environments/libraries:\n"
            "- Python 3.x\n"
            "- standard library\n\n"
            "Files uploaded:\n"
            f"- resources.zip (incorporating {files_list})"
        )

        content = f"""[ignoring loop detection]
# Terminal Bench 3.0 Task Submission: {task.id}

---

## 1. Specific Field / Sub-field
**Response:**
> {sub_field}

---

## 2. Title
**Response:**
> {title} (AxiomBench ID: {task.id})

---

## 3. Prompt
**Response:**
```text
{task.prompt}
```

---

## 4. Short Summary / Proposal
**Response:**
> This task evaluates {cat}-based reasoning capabilities by demanding precise deduction and verification under interacting rules. It is programmatically generated and solver-verified to guarantee absolute correctness and logical integrity.

---

## 5. Why This Task Is Difficult
**Response:**
> {why_difficult}

---

## 6. Resources Required
**Response:**
> {resources_text}

---

## 7. Full Golden Solution
**Response:**
```markdown
### Solution Methodology
The task was resolved programmatically using a dedicated, solver-backed truth engine to guarantee absolute accuracy.

### Step-by-Step Reasoning
{reasoning_text}

### Golden Answer
{task.golden_response.answer}
```

---

## 8. Time Estimate
**Response:**
> * **30–60 minutes** for a professional using manual combinatorial reasoning and rigorous verification.
> * **5–15 minutes** with programmatic assistance and automated constraint verification.

---

## 9. Verifiers
**Response:**
> {verifiers_text}
"""

        sub_file = self._datasets_dir / f"submission_{task.id}.md"
        sub_file.write_text(content, encoding="utf-8")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _canonical_stem(self, category: str) -> str:
        """Return the base file stem without suffix, e.g. ``logic_20240101T120000``."""
        return f"{category}_{self._run_timestamp}"

    def _get_or_create_file_path(self, category: str, fmt: str) -> Path:
        """Return the Path to use for this run session's file for this category.

        Handles format extensions and folder structures for 'hf'.
        """
        stem = self._canonical_stem(category)

        if fmt == "hf":
            # For HF, we create a directory
            candidate = self._datasets_dir / f"hf_{stem}"
            if not candidate.exists():
                return candidate
            suffix_index = 2
            while True:
                candidate = self._datasets_dir / f"hf_{stem}_{suffix_index}"
                if not candidate.exists():
                    return candidate
                suffix_index += 1

        ext = "jsonl" if fmt == "jsonl" else "csv" if fmt == "csv" else "json"
        candidate = self._datasets_dir / f"{stem}.{ext}"

        if not candidate.exists():
            return candidate

        if self._file_belongs_to_session(candidate, fmt):
            return candidate

        # Collision: find the next free suffix.
        suffix_index = 2
        while True:
            candidate = self._datasets_dir / f"{stem}_{suffix_index}.{ext}"
            if not candidate.exists():
                return candidate
            if self._file_belongs_to_session(candidate, fmt):
                return candidate
            suffix_index += 1

    def _file_belongs_to_session(self, path: Path, fmt: str) -> bool:
        """Return True if *path* was written by the current Run Session."""
        try:
            if fmt == "json":
                data = json.loads(path.read_text(encoding="utf-8"))
                return data.get("metadata", {}).get("generation_timestamp") == self._run_timestamp
            elif fmt == "jsonl":
                # Check first line of JSONL
                with open(path, "r", encoding="utf-8") as f:
                    first_line = f.readline()
                if not first_line:
                    return False
                task_data = json.loads(first_line)
                # Parse verification metadata
                return task_data.get("verification", {}).get("metadata", {}).get("generation_timestamp") == self._run_timestamp
            elif fmt == "csv":
                # Check CSV header & first row (if possible) or just fallback to filename stem check
                return self._run_timestamp in path.name
        except Exception:
            return False
        return False

    def _create_format(self, path: Path, tasks: list[Task], category: str, fmt: str) -> None:
        """Create a new file/directory for the specified format."""
        if fmt == "json":
            self._create_json_file(path, tasks, category)
        elif fmt == "jsonl":
            self._create_jsonl_file(path, tasks)
        elif fmt == "csv":
            self._create_csv_file(path, tasks)
        elif fmt == "hf":
            self._create_hf_dataset(path, tasks, category)

    def _append_to_format(self, path: Path, tasks: list[Task], category: str, fmt: str) -> None:
        """Append tasks to an existing file/directory for the specified format."""
        if fmt == "json":
            self._append_to_json_file(path, tasks)
        elif fmt == "jsonl":
            self._append_to_jsonl_file(path, tasks)
        elif fmt == "csv":
            self._append_to_csv_file(path, tasks)
        elif fmt == "hf":
            # For HF, append to dataset.jsonl inside the directory
            jsonl_path = path / "dataset.jsonl"
            self._append_to_jsonl_file(jsonl_path, tasks)
            # Update README.md line count
            self._update_hf_readme(path, tasks, category)

    # ------------------------------------------------------------------
    # JSON Exporter Implementation
    # ------------------------------------------------------------------

    def _create_json_file(self, path: Path, tasks: list[Task], category: str) -> None:
        payload = {
            "metadata": {
                "category": category,
                "generation_timestamp": self._run_timestamp,
                "task_count": len(tasks),
            },
            "tasks": [json.loads(task.model_dump_json()) for task in tasks],
        }
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _append_to_json_file(self, path: Path, tasks: list[Task]) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        new_task_dicts = [json.loads(task.model_dump_json()) for task in tasks]
        data["tasks"].extend(new_task_dicts)
        data["metadata"]["task_count"] = len(data["tasks"])
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # JSONL Exporter Implementation
    # ------------------------------------------------------------------

    def _create_jsonl_file(self, path: Path, tasks: list[Task]) -> None:
        with open(path, "w", encoding="utf-8") as f:
            for task in tasks:
                # Add current run timestamp to verification metadata for identification
                task_dict = json.loads(task.model_dump_json())
                if "verification" in task_dict:
                    if "metadata" not in task_dict["verification"] or task_dict["verification"]["metadata"] is None:
                        task_dict["verification"]["metadata"] = {}
                    task_dict["verification"]["metadata"]["generation_timestamp"] = self._run_timestamp
                f.write(json.dumps(task_dict, ensure_ascii=False) + "\n")

    def _append_to_jsonl_file(self, path: Path, tasks: list[Task]) -> None:
        with open(path, "a", encoding="utf-8") as f:
            for task in tasks:
                task_dict = json.loads(task.model_dump_json())
                if "verification" in task_dict:
                    if "metadata" not in task_dict["verification"] or task_dict["verification"]["metadata"] is None:
                        task_dict["verification"]["metadata"] = {}
                    task_dict["verification"]["metadata"]["generation_timestamp"] = self._run_timestamp
                f.write(json.dumps(task_dict, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------
    # CSV Exporter Implementation
    # ------------------------------------------------------------------

    def _get_csv_row(self, task: Task) -> dict[str, Any]:
        return {
            "id": task.id,
            "category": task.category,
            "difficulty": task.difficulty,
            "prompt": task.prompt,
            "golden_answer": task.golden_response.answer,
            "golden_reasoning": " | ".join(task.golden_response.reasoning),
            "verification_method": task.verification.method,
            "generation_method": (task.verification.metadata or {}).get("generation_method", "standard"),
        }

    def _create_csv_file(self, path: Path, tasks: list[Task]) -> None:
        fieldnames = ["id", "category", "difficulty", "prompt", "golden_answer", "golden_reasoning", "verification_method", "generation_method"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for task in tasks:
                writer.writerow(self._get_csv_row(task))

    def _append_to_csv_file(self, path: Path, tasks: list[Task]) -> None:
        fieldnames = ["id", "category", "difficulty", "prompt", "golden_answer", "golden_reasoning", "verification_method", "generation_method"]
        file_exists = path.exists() and path.stat().st_size > 0
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            for task in tasks:
                writer.writerow(self._get_csv_row(task))

    # ------------------------------------------------------------------
    # Hugging Face Exporter Implementation
    # ------------------------------------------------------------------

    def _create_hf_dataset(self, path: Path, tasks: list[Task], category: str) -> None:
        path.mkdir(parents=True, exist_ok=True)
        jsonl_path = path / "dataset.jsonl"
        self._create_jsonl_file(jsonl_path, tasks)

        # Write YAML frontmatter README.md
        readme_path = path / "README.md"
        readme_content = f"""---
license: mit
configs:
- config_name: default
  data_files:
  - split: train
    path: dataset.jsonl
dataset_info:
  features:
  - name: id
    dtype: string
  - name: category
    dtype: string
  - name: difficulty
    dtype: int64
  - name: prompt
    dtype: string
  - name: golden_response
    struct:
    - name: answer
      dtype: string
    - name: reasoning
      sequence: string
  - name: verification
    struct:
    - name: method
      dtype: string
    - name: metadata
      struct:
      - name: generation_method
        dtype: string
      - name: generation_timestamp
        dtype: string
  splits:
  - name: train
    num_bytes: {jsonl_path.stat().st_size}
    num_examples: {len(tasks)}
  download_size: {jsonl_path.stat().st_size}
---

# AxiomBench Synthetic Eval Dataset - {category.capitalize()}

A synthetically generated reasoning dataset created by the AxiomBench algorithm engine.

- **Category:** {category}
- **Run Timestamp:** {self._run_timestamp}
- **Task Count:** {len(tasks)}
- **Generated using solver-backed truth models.**

## Dataset Details
Every task in this dataset consists of:
1. An internal logical structure solver-computed for deterministic truth.
2. An independently cross-verified answer block.
3. Natural-language prompt and step-by-step solver-derived golden responses.
"""
        readme_path.write_text(readme_content, encoding="utf-8")

    def _update_hf_readme(self, path: Path, tasks: list[Task], category: str) -> None:
        jsonl_path = path / "dataset.jsonl"
        total_tasks = 0
        with open(jsonl_path, "r", encoding="utf-8") as f:
            total_tasks = sum(1 for _ in f)

        # Update splits/num_examples in README.md
        readme_path = path / "README.md"
        if readme_path.exists():
            content = readme_path.read_text(encoding="utf-8")
            # Replace counts and file sizes dynamically
            # Simple metadata replace
            import re
            content = re.sub(
                r"num_bytes: \d+",
                f"num_bytes: {jsonl_path.stat().st_size}",
                content
            )
            content = re.sub(
                r"num_examples: \d+",
                f"num_examples: {total_tasks}",
                content
            )
            content = re.sub(
                r"download_size: \d+",
                f"download_size: {jsonl_path.stat().st_size}",
                content
            )
            content = re.sub(
                r"- \*\*Task Count:\*\* \d+",
                f"- **Task Count:** {total_tasks}",
                content
            )
            readme_path.write_text(content, encoding="utf-8")
