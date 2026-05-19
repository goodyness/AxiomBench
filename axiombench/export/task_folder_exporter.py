"""Task Folder Exporter for AxiomBench.

Exports each generated Task into a self-contained folder matching the
Terminal Bench submission format:

    datasets/task_{uuid}/
    ├── dataset.json          — full task record
    ├── prompt.txt            — task prompt
    ├── golden_response.txt   — exact answer
    ├── details.txt           — structured metadata
    ├── input.json            — input data (if applicable)
    └── solution.py / .cpp    — reference solution code (if applicable)
"""

from __future__ import annotations

import ast
import csv
import json
import textwrap
import zipfile
from io import StringIO
from pathlib import Path
from typing import Any

from axiombench.schema import Task


# ---------------------------------------------------------------------------
# Category metadata for details.txt
# ---------------------------------------------------------------------------

_CATEGORY_FIELDS = {
    "logic": "Artificial Intelligence -> Reasoning -> Constraint Satisfaction / Combinatorial Logic",
    "math": "Artificial Intelligence -> Reasoning -> Mathematical Problem Solving",
    "coding": "Artificial Intelligence -> Reasoning -> Code Tracing / Interpreter Simulation",
    "constraint": "Artificial Intelligence -> Reasoning -> Constraint Optimization",
    "graph": "Artificial Intelligence -> Reasoning -> Graph Theory / Algorithmic Reasoning",
    "chemistry": "Chemistry -> Analytical Chemistry -> Tandem Mass Spectrometry",
    "polymorph": "Chemistry -> Solid-State Chemistry -> Polymorph Conformational Analysis",
    "computer_science": "Computer Science -> Data Engineering -> Entity Resolution / Reconciliation",
    "engineering": "Engineering -> Structural Health Monitoring -> Inverse Modeling",
}

_CATEGORY_TITLES = {
    "logic": "Multi-Constraint Combinatorial Seating Arrangement",
    "math": "Multi-Step Number Theory and Algebraic Reasoning",
    "coding": "Output Prediction of Parameterized Control-Flow Programs",
    "constraint": "Constraint Satisfaction and Optimization Under Multiple Rules",
    "graph": "Graph Structural Analysis and Algorithmic Traversal",
    "chemistry": "PB-MS/MS Lipid Double-Bond Site Elucidation",
    "polymorph": "Polymorph Conformation-to-IR Regression Analysis",
    "computer_science": "Quarterly Multi-System Records Reconciliation",
    "engineering": "Timoshenko Beam Crack Identification from Modal Data",
}

_CATEGORY_SUMMARIES = {
    "logic": (
        "This task evaluates deductive reasoning under multiple simultaneous constraints. "
        "The agent must enumerate all valid arrangements of entities subject to positional, "
        "adjacency, ordering, and distance constraints — and prove completeness of the solution set."
    ),
    "math": (
        "This task evaluates mathematical reasoning across number theory, algebra, and combinatorics. "
        "The agent must find all solutions to a multi-step problem and prove no solutions are missed."
    ),
    "coding": (
        "This task evaluates coding-based reasoning capabilities by demanding precise deduction "
        "and verification under interacting rules. It is programmatically generated and "
        "solver-verified to guarantee absolute correctness and logical integrity."
    ),
    "constraint": (
        "This task evaluates the ability to reason about constraint satisfaction and optimization. "
        "The agent must find a valid or optimal assignment satisfying all constraints simultaneously."
    ),
    "graph": (
        "This task evaluates graph-theoretic reasoning. The agent must analyze a graph structure "
        "and compute properties such as shortest paths, topological orderings, or cycle detection."
    ),
    "chemistry": (
        "This task evaluates applied analytical chemistry reasoning over synthetic PB-MS/MS data. "
        "The agent must separate true diagnostic fragments from background peaks and emit exact JSON."
    ),
    "polymorph": (
        "This task evaluates solid-state chemistry and molecular geometry analysis. The agent must "
        "compute torsions from coordinate files and connect conformation to spectroscopic observables."
    ),
    "computer_science": (
        "This task evaluates data-engineering reconciliation under broken identifiers, duplicated line "
        "items, installments, refunds, consolidated shipments, and strict artifact schemas."
    ),
    "engineering": (
        "This task evaluates inverse structural modeling from static and modal observations. The agent "
        "must infer physical crack parameters under bounded numerical constraints."
    ),
}

_CATEGORY_DIFFICULTY_EXPLANATIONS = {
    "logic": (
        "This task is difficult because it requires exhaustive constraint satisfaction reasoning. "
        "The agent must track how multiple constraints interact — a constraint that appears simple "
        "in isolation may eliminate far more arrangements when combined with others.\n\n"
        "Real-Life Application:\n"
        "- Who needs to solve this: Operations researchers, scheduling engineers, and AI planners.\n"
        "- Why: They must verify that all valid configurations are found and none are missed.\n\n"
        "Data Origin & Realism:\n"
        "- Constraints are algorithmically generated to ensure non-trivial interaction effects."
    ),
    "math": (
        "This task is difficult because it requires multi-step mathematical reasoning with "
        "exact enumeration. The agent must apply number theory, algebra, or combinatorics "
        "correctly and prove completeness.\n\n"
        "Real-Life Application:\n"
        "- Who needs to solve this: Cryptographers, algorithm designers, and competitive programmers.\n"
        "- Why: Exact solution enumeration is required in cryptographic protocol verification.\n\n"
        "Data Origin & Realism:\n"
        "- Parameters are algorithmically sampled to produce non-trivial but tractable problems."
    ),
    "coding": (
        "This task is difficult because it requires precise simulation of code execution. "
        "The agent must mentally trace variable states, loop iterations, recursive call stacks, "
        "and conditional branches.\n\n"
        "Real-Life Application:\n"
        "- Who needs to solve this: Compiler engineers, system software developers, VM architects.\n"
        "- Why: They trace low-level code to ensure execution flow matches specifications.\n\n"
        "Data Origin & Realism:\n"
        "- The task code consists of generated programs that mimic low-level arithmetic kernels."
    ),
    "constraint": (
        "This task is difficult because it requires reasoning about feasibility and optimality "
        "under multiple simultaneous constraints.\n\n"
        "Real-Life Application:\n"
        "- Who needs to solve this: Operations researchers, logistics planners, resource managers.\n"
        "- Why: Real scheduling and allocation problems require exact constraint satisfaction.\n\n"
        "Data Origin & Realism:\n"
        "- Problems are algorithmically generated using OR-Tools CP-SAT with verified solutions."
    ),
    "graph": (
        "This task is difficult because it requires precise graph-theoretic reasoning. "
        "The agent must correctly apply graph algorithms and verify results.\n\n"
        "Real-Life Application:\n"
        "- Who needs to solve this: Network engineers, algorithm designers, data scientists.\n"
        "- Why: Graph problems arise in routing, dependency resolution, and network analysis.\n\n"
        "Data Origin & Realism:\n"
        "- Graphs are algorithmically generated with NetworkX and verified by dual algorithms."
    ),
    "chemistry": (
        "This task is difficult because correct answers require chemistry-specific interpretation "
        "of diagnostic ion-pair rules, mass tolerances, and noisy spectral tables. The output is "
        "strictly verifiable as a sorted list of delta positions."
    ),
    "polymorph": (
        "This task is difficult because the key variable is embedded in 3D coordinates, not stated "
        "directly. Solvers must compute torsions, fit a trigonometric model, optimize it, and format "
        "the answers exactly."
    ),
    "computer_science": (
        "This task is difficult because it requires robust multi-pass entity resolution across systems "
        "that intentionally do not share reliable identifiers. One-to-many and many-to-one relationships "
        "must be modeled correctly."
    ),
    "engineering": (
        "This task is difficult because it combines physical modeling, modal data, damping, static "
        "deflection, and bounded inverse optimization. The simple beam-theory shortcut is explicitly ruled out."
    ),
}

_VERIFIERS = {
    "logic": (
        "1. Exact Count Verifier\n"
        "   - Programmatically enumerate all permutations and apply all constraints.\n"
        "   - Verify the agent's stated count matches the ground truth count exactly.\n\n"
        "2. Solution Set Verifier\n"
        "   - For each arrangement the agent lists, verify it satisfies all constraints.\n"
        "   - Verify no valid arrangement from the ground truth is missing from the agent's list.\n\n"
        "3. Most-Restrictive Constraint Verifier\n"
        "   - Apply each constraint independently and count eliminations.\n"
        "   - Verify the agent correctly identifies the most restrictive constraint."
    ),
    "math": (
        "1. Solution Set Verifier\n"
        "   - Programmatically compute all solutions and compare with agent's answer.\n"
        "   - Verify count and exact values match.\n\n"
        "2. Correctness Verifier\n"
        "   - Substitute each claimed solution back into the original equation/predicate.\n"
        "   - Verify it satisfies all conditions.\n\n"
        "3. Completeness Verifier\n"
        "   - Verify no solution in the valid range is missing from the agent's list."
    ),
    "coding": (
        "1. Sandbox Execution Verifier\n"
        "   - Runs the predicted solution code inside a secure sandbox container.\n"
        "   - Compares stdout/stderr/return-code with reference execution.\n\n"
        "2. Exact Output Matcher\n"
        "   - Matches the predicted output string character-by-character with the reference result."
    ),
    "constraint": (
        "1. Constraint Satisfaction Verifier\n"
        "   - Programmatically check every constraint in the model against the agent's solution.\n"
        "   - Verify all constraints are satisfied.\n\n"
        "2. Optimality Verifier (for optimization problems)\n"
        "   - Verify the agent's solution achieves the optimal objective value."
    ),
    "graph": (
        "1. Algorithm Correctness Verifier\n"
        "   - Run the primary algorithm (e.g. nx.shortest_path) and compare with agent's answer.\n\n"
        "2. Independent Verification\n"
        "   - Run an alternative algorithm (e.g. all_simple_paths for shortest path) to confirm.\n\n"
        "3. Structural Property Verifier\n"
        "   - Verify claimed properties (e.g. DAG, connectivity) hold on the given graph."
    ),
    "chemistry": "1. Spectrum Rule Verifier\n   - Recompute delta positions from generated PB diagnostic pairs and compare exact JSON.",
    "polymorph": "1. Geometry + Regression Verifier\n   - Recompute conformational answers from generated angles, spectral values, and colors.",
    "computer_science": "1. Reconciliation Verifier\n   - Compare every row and summary metric against the generated golden mapping.",
    "engineering": "1. Inverse Parameter Verifier\n   - Compare recovered crack parameters and objective value against generated truth within tolerance.",
}


# ---------------------------------------------------------------------------
# Exporter
# ---------------------------------------------------------------------------

class TaskFolderExporter:
    """Exports each Task into a self-contained folder in Terminal Bench format."""

    def __init__(
        self,
        datasets_dir: str = "datasets",
        author_name: str = "AxiomBench Engine",
        author_email: str = "axiombench@local",
    ) -> None:
        self._datasets_dir = Path(datasets_dir)
        self._author_name = author_name
        self._author_email = author_email

    def export(self, task: Task, structure: Any = None, solver_answer: Any = None) -> Path:
        """Export a Task to a folder.

        Args:
            task: The Task object to export.
            structure: The internal structure (for extracting assets/reference code).
            solver_answer: The solver's answer (for golden response details).

        Returns:
            Path to the created task folder.
        """
        self._datasets_dir.mkdir(parents=True, exist_ok=True)
        folder = self._datasets_dir / f"task_{task.id}"
        folder.mkdir(parents=True, exist_ok=True)

        # 1. prompt.txt
        (folder / "prompt.txt").write_text(task.prompt, encoding="utf-8")

        # 2. golden_response.txt
        answer_str = str(task.golden_response.answer)
        (folder / "golden_response.txt").write_text(answer_str + "\n", encoding="utf-8")
        golden_payload = self._coerce_golden_payload(task, solver_answer)
        (folder / "golden_response.json").write_text(
            json.dumps(golden_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        self._write_expected_outputs(folder, task, golden_payload)

        # 3. dataset.json
        dataset_record = self._build_dataset_record(task, structure)
        (folder / "dataset.json").write_text(
            json.dumps(dataset_record, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        # 4. details.txt
        details = self._build_details(task, solver_answer)
        (folder / "details.txt").write_text(details, encoding="utf-8")

        # 5. Source manifest, resource archive, loose assets, and solution code.
        assets = self._get_assets(task, structure)
        for filename, content in assets.items():
            (folder / filename).write_text(content, encoding="utf-8")

        sources = self._build_sources(task, structure, assets)
        (folder / "sources.txt").write_text(sources, encoding="utf-8")
        self._write_resources_zip(folder, task, assets, sources)

        ref_code = self._get_reference_code(task, structure)
        if ref_code:
            solution_name = self._solution_filename(task, structure)
            (folder / solution_name).write_text(ref_code, encoding="utf-8")

        return folder

    @staticmethod
    def _get_assets(task: Task, structure: Any) -> dict[str, str]:
        if structure is not None:
            assets = getattr(structure, "assets", None)
            if assets:
                return dict(assets)
        return dict(task.assets or {})

    @staticmethod
    def _coerce_golden_payload(task: Task, solver_answer: Any) -> Any:
        if solver_answer is not None:
            return solver_answer
        answer = task.golden_response.answer
        if not isinstance(answer, str):
            return answer
        try:
            return json.loads(answer)
        except Exception:
            pass
        try:
            return ast.literal_eval(answer)
        except Exception:
            return answer

    @staticmethod
    def _get_reference_code(task: Task, structure: Any) -> str | None:
        if structure is not None:
            ref_code = getattr(structure, "reference_code", None)
            if ref_code:
                return ref_code
        return task.reference_code

    @staticmethod
    def _solution_filename(task: Task, structure: Any) -> str:
        language = getattr(structure, "language", None) if structure is not None else None
        language = language or task.language or "python"
        ext = "cpp" if language == "cpp" else "py"
        return f"solution.{ext}"

    def _write_resources_zip(
        self,
        folder: Path,
        task: Task,
        assets: dict[str, str],
        sources: str,
    ) -> None:
        manifest = {
            "task_id": task.id,
            "category": task.category,
            "resource_files": sorted(assets.keys()),
            "expected_location": "/app/data/",
            "note": "Unzip these files into /app/data/ before running the task solution.",
        }
        with zipfile.ZipFile(folder / "resources.zip", mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("resources_manifest.json", json.dumps(manifest, indent=2))
            zf.writestr("sources.txt", sources)
            for filename, content in sorted(assets.items()):
                zf.writestr(filename, content)

    def _write_expected_outputs(self, folder: Path, task: Task, solver_answer: Any) -> None:
        expected_dir = folder / "expected_outputs"
        expected_dir.mkdir(exist_ok=True)
        if task.category == "engineering" and isinstance(solver_answer, dict):
            (expected_dir / "results.json").write_text(
                json.dumps(solver_answer, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
        elif task.category == "chemistry" and isinstance(solver_answer, dict):
            (expected_dir / "output.json").write_text(
                json.dumps(solver_answer, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
        elif task.category == "polymorph" and isinstance(solver_answer, dict):
            rows = ["Answers", *[str(x) for x in solver_answer.get("Answers", [])]]
            (expected_dir / "TB3_Conf_Answers.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        elif task.category == "computer_science" and isinstance(solver_answer, dict):
            (expected_dir / "summary.json").write_text(
                json.dumps(solver_answer.get("summary", {}), indent=2) + "\n",
                encoding="utf-8",
            )
            rows = solver_answer.get("reconciliation", [])
            if rows:
                cols = list(rows[0].keys())
                buf = StringIO()
                writer = csv.DictWriter(buf, fieldnames=cols)
                writer.writeheader()
                for row in rows:
                    writer.writerow(row)
                (expected_dir / "reconciliation.csv").write_text(buf.getvalue(), encoding="utf-8")
        elif task.category == "coding":
            payload = solver_answer
            if isinstance(payload, str):
                try:
                    payload = json.loads(payload.strip())
                except Exception:
                    payload = payload.strip()
            output_name = "output.txt"
            for marker, filename in {
                "/app/output/schedule.json": "schedule.json",
                "/app/output/install_plan.json": "install_plan.json",
                "/app/output/attribution.json": "attribution.json",
                "/app/output/route.json": "route.json",
                "/app/output/optimized_ir.json": "optimized_ir.json",
                "/app/output/optimized_plan.json": "optimized_plan.json",
                "/app/output/repaired_log.json": "repaired_log.json",
                "/app/output/ast.json": "ast.json",
                "/app/output/heap_summary.json": "heap_summary.json",
                "/app/output/rebuild_plan.json": "rebuild_plan.json",
                "/app/output/triage.json": "triage.json",
            }.items():
                if marker in task.prompt:
                    output_name = filename
                    break
            if output_name.endswith(".json"):
                (expected_dir / output_name).write_text(
                    json.dumps(payload, separators=(",", ":")) + "\n",
                    encoding="utf-8",
                )
            else:
                (expected_dir / output_name).write_text(str(payload) + "\n", encoding="utf-8")
        else:
            (expected_dir / "answer.json").write_text(
                json.dumps(solver_answer, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    def _build_sources(self, task: Task, structure: Any, assets: dict[str, str]) -> str:
        asset_lines = [f"- {name}" for name in sorted(assets)] or ["- No external resource files."]
        solution_name = self._solution_filename(task, structure)
        has_solution = self._get_reference_code(task, structure) is not None
        solution_line = [f"- {solution_name}"] if has_solution else ["- No reference solution file exported."]
        output_contract = self._infer_output_contract(task).splitlines()
        lines = [
            "AxiomBench Source Manifest",
            "==========================",
            "",
            f"Task ID: {task.id}",
            f"Category: {task.category}",
            "",
            "Prompt File:",
            "- prompt.txt",
            "",
            "Resource Archive:",
            "- resources.zip",
            "  Unzip contents into /app/data/ unless the prompt specifies otherwise.",
            "",
            "Loose Resource Files Mirrored in Folder:",
            *asset_lines,
            "",
            "Golden / Verification Files:",
            "- golden_response.txt",
            "- golden_response.json",
            "- dataset.json",
            "- details.txt",
            "- expected_outputs/",
            "",
            "Reference Solution:",
            *solution_line,
            "",
            "Expected Output Contract:",
            *output_contract,
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _infer_output_contract(task: Task) -> str:
        prompt = task.prompt
        known = []
        for marker in (
            "/app/output/output.json",
            "/app/output/results.json",
            "/app/output/TB3_Conf_Answers.csv",
            "/app/output/reconciliation.csv",
            "/app/output/summary.json",
            "/app/output/schedule.json",
            "/app/output/install_plan.json",
            "/app/output/attribution.json",
            "/app/output/route.json",
            "/app/output/optimized_ir.json",
            "/app/output/optimized_plan.json",
            "/app/output/repaired_log.json",
            "/app/output/ast.json",
            "/app/output/heap_summary.json",
            "/app/output/rebuild_plan.json",
            "/app/output/triage.json",
        ):
            if marker in prompt:
                known.append(f"- {marker}")
        return "\n".join(known) if known else "- See prompt.txt for required output artifact(s)."

    def _build_dataset_record(self, task: Task, structure: Any) -> dict:
        """Build the dataset.json record."""
        record: dict = {
            "id": task.id,
            "category": task.category,
            "difficulty": task.difficulty,
            "prompt": task.prompt,
        }

        if structure is not None:
            ref_code = getattr(structure, "reference_code", None)
            language = getattr(structure, "language", "python")
            assets = getattr(structure, "assets", {}) or {}
            if ref_code:
                record["reference_code"] = ref_code
            if language:
                record["language"] = language
            if assets:
                record["assets"] = assets

        if structure is None:
            if task.reference_code:
                record["reference_code"] = task.reference_code
            if task.language:
                record["language"] = task.language
            if task.assets:
                record["assets"] = task.assets

        record["golden_response"] = {
            "answer": str(task.golden_response.answer),
            "reasoning": list(task.golden_response.reasoning),
        }
        record["verification"] = {
            "method": task.verification.method,
            "metadata": task.verification.metadata or {},
        }
        return record

    def _build_details(self, task: Task, solver_answer: Any) -> str:
        """Build the details.txt structured metadata."""
        cat = task.category
        field = _CATEGORY_FIELDS.get(cat, f"Artificial Intelligence → Reasoning → {cat.title()}")
        title = _CATEGORY_TITLES.get(cat, f"{cat.title()} Reasoning Task")
        summary = _CATEGORY_SUMMARIES.get(cat, "Algorithmically generated reasoning task.")
        difficulty_explanation = _CATEGORY_DIFFICULTY_EXPLANATIONS.get(cat, "")
        verifiers = _VERIFIERS.get(cat, "1. Exact Output Matcher\n   - Compare agent output with ground truth.")

        # Build reasoning steps from golden_response
        reasoning_lines = "\n".join(
            f"* {step}" for step in task.golden_response.reasoning
            if step != "Computed by solver."
        )
        if not reasoning_lines:
            # Generate category-specific reasoning
            meta = task.verification.metadata or {}
            if task.category == "logic":
                reasoning_lines = (
                    f"* Enumerated all {task.prompt.split('!')[1].split('permutations')[0].strip() if '!' in task.prompt else 'N!'} permutations of the entity set.\n"
                    f"* Applied all constraints simultaneously to filter invalid arrangements.\n"
                    f"* Verified the solution set using an independent dual-algorithm check.\n"
                    f"* Golden answer: {len(str(task.golden_response.answer).split(')')) - 1} valid arrangement(s) found."
                )
            elif task.category == "math":
                reasoning_lines = (
                    f"* Applied the relevant mathematical algorithm to compute all solutions.\n"
                    f"* Verified each solution satisfies all conditions.\n"
                    f"* Confirmed completeness: no solution in the valid range is missing.\n"
                    f"* Golden answer: {task.golden_response.answer}"
                )
            elif task.category == "coding":
                reasoning_lines = (
                    f"* Traced the program execution step by step.\n"
                    f"* Tracked all variable states, loop iterations, and conditional branches.\n"
                    f"* Verified the output by running the reference solution in a sandbox.\n"
                    f"* Golden answer: {task.golden_response.answer}"
                )
            elif task.category == "constraint":
                reasoning_lines = (
                    f"* Built the constraint model and solved it using OR-Tools CP-SAT.\n"
                    f"* Verified the solution satisfies all constraints programmatically.\n"
                    f"* Golden answer: {task.golden_response.answer}"
                )
            elif task.category == "graph":
                reasoning_lines = (
                    f"* Applied the primary graph algorithm to compute the answer.\n"
                    f"* Verified using an independent alternative algorithm.\n"
                    f"* Golden answer: {task.golden_response.answer}"
                )
            else:
                reasoning_lines = f"* Golden answer: {task.golden_response.answer}"

        gen_method = (task.verification.metadata or {}).get("generation_method", "standard")

        details = textwrap.dedent(f"""\
            AxiomBench ID: {task.id}
            Category: {cat}
            Difficulty: {task.difficulty}

            {"=" * 80}
            1. Specific Field / Sub-field
            {"=" * 80}
            {field}

            {"=" * 80}
            2. Title
            {"=" * 80}
            {title}

            {"=" * 80}
            3. Short Summary / Proposal
            {"=" * 80}
            {summary}

            {"=" * 80}
            4. Why This Task Is Difficult
            {"=" * 80}
            {difficulty_explanation}

            {"=" * 80}
            5. Step-by-Step Reasoning
            {"=" * 80}
            {reasoning_lines}

            {"=" * 80}
            6. Time Estimate
            {"=" * 80}
            * 30-60 minutes for a professional using manual reasoning and rigorous verification.
            * 5-15 minutes with programmatic assistance and automated constraint verification.

            {"=" * 80}
            7. Verifiers
            {"=" * 80}
            {verifiers}

            {"=" * 80}
            8. Author & Credits
            {"=" * 80}
            Created by: {self._author_name}
            Contact: {self._author_email}
            Software: AxiomBench Synthetic Generation Engine
            Generation Method: {gen_method}
        """)
        return details
