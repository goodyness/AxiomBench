"""AxiomBench CLI entry point.

Usage:
    python -m axiombench.main --category logic --count 10
    python -m axiombench.main --category all --count 50 --difficulty 3 7 --verbose

Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 9.4, 11.5, 12.5, 12.6
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constants & Settings
# ---------------------------------------------------------------------------
from axiombench.config import settings

VALID_CATEGORIES = (
    "logic",
    "math",
    "coding",
    "constraint",
    "graph",
    "chemistry",
    "polymorph",
    "computer_science",
    "engineering",
)
ALL_CATEGORIES = "all"
COUNT_MIN = 1
COUNT_MAX = settings.cli.count_max
DIFFICULTY_MIN = settings.cli.difficulty_min
DIFFICULTY_MAX = settings.cli.difficulty_max


# ---------------------------------------------------------------------------
# Distribution helper (testable standalone)
# ---------------------------------------------------------------------------

def distribute_count(total: int, num_generators: int = 5) -> list[int]:
    """Distribute *total* tasks evenly across *num_generators* generators.

    The first ``total % num_generators`` generators receive one extra task
    (round-up) when *total* is not evenly divisible.

    Args:
        total: Total number of tasks to distribute.
        num_generators: Number of generators to distribute across.

    Returns:
        List of per-generator task counts summing to *total*.

    Examples:
        >>> distribute_count(10, 5)
        [2, 2, 2, 2, 2]
        >>> distribute_count(11, 5)
        [3, 2, 2, 2, 2]
        >>> distribute_count(13, 5)
        [3, 3, 3, 2, 2]
    """
    base = total // num_generators
    remainder = total % num_generators
    return [base + (1 if i < remainder else 0) for i in range(num_generators)]


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="axiombench",
        description="AxiomBench — synthetic benchmark and reasoning-task generation engine.",
    )
    parser.add_argument(
        "--category",
        required=True,
        choices=list(VALID_CATEGORIES) + [ALL_CATEGORIES],
        help="Task category to generate, or 'all' for all five categories.",
    )
    parser.add_argument(
        "--count",
        required=True,
        type=int,
        help=f"Number of tasks to generate ({COUNT_MIN}–{COUNT_MAX}).",
    )
    parser.add_argument(
        "--difficulty",
        nargs=2,
        type=int,
        metavar=("MIN", "MAX"),
        default=None,
        help="Optional difficulty filter: two integers min max, both in [1, 10].",
    )
    parser.add_argument(
        "--format",
        choices=["json", "jsonl", "csv", "hf"],
        default=None,
        help="Export format (json, jsonl, csv, or hf). Defaults to value in settings.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        default=False,
        help="Enable DEBUG-level logging.",
    )
    return parser


def validate_args(args: argparse.Namespace) -> Optional[str]:
    """Return an error message string if args are invalid, else None."""
    if not (COUNT_MIN <= args.count <= COUNT_MAX):
        return (
            f"--count must be between {COUNT_MIN} and {COUNT_MAX}, "
            f"got {args.count}."
        )
    if args.difficulty is not None:
        d_min, d_max = args.difficulty
        if not (DIFFICULTY_MIN <= d_min <= DIFFICULTY_MAX):
            return (
                f"--difficulty min must be between {DIFFICULTY_MIN} and "
                f"{DIFFICULTY_MAX}, got {d_min}."
            )
        if not (DIFFICULTY_MIN <= d_max <= DIFFICULTY_MAX):
            return (
                f"--difficulty max must be between {DIFFICULTY_MIN} and "
                f"{DIFFICULTY_MAX}, got {d_max}."
            )
        if d_min > d_max:
            return (
                f"--difficulty min ({d_min}) must not exceed max ({d_max})."
            )
    return None


# ---------------------------------------------------------------------------
# Domain registry
# ---------------------------------------------------------------------------

def _build_domain_registry(sandbox=None):
    """Build and return a dict mapping category name → (generator, solver, verifier)."""
    from axiombench.generators.logic_generator import LogicGenerator
    from axiombench.generators.math_generator import MathGenerator
    from axiombench.generators.coding_generator import CodingGenerator
    from axiombench.generators.constraint_generator import ConstraintGenerator
    from axiombench.generators.graph_generator import GraphGenerator
    from axiombench.generators.deep_engineering_generator import DeepEngineeringGenerator

    from axiombench.solvers.logic_solver import LogicSolver
    from axiombench.solvers.math_solver import MathSolver
    from axiombench.solvers.coding_solver import CodingSolver
    from axiombench.solvers.constraint_solver import ConstraintSolver
    from axiombench.solvers.graph_solver import GraphSolver
    from axiombench.solvers.deep_engineering_solver import DeepEngineeringSolver

    from axiombench.verifiers.logic_verifier import LogicVerifier
    from axiombench.verifiers.math_verifier import MathVerifier
    from axiombench.verifiers.coding_verifier import CodingVerifier
    from axiombench.verifiers.constraint_verifier import ConstraintVerifier
    from axiombench.verifiers.graph_verifier import GraphVerifier
    from axiombench.verifiers.deep_engineering_verifier import DeepEngineeringVerifier

    registry = {
        "logic": (LogicGenerator(), LogicSolver(), LogicVerifier()),
        "math": (MathGenerator(), MathSolver(), MathVerifier()),
        "constraint": (ConstraintGenerator(), ConstraintSolver(), ConstraintVerifier()),
        "graph": (GraphGenerator(), GraphSolver(), GraphVerifier()),
        "chemistry": (DeepEngineeringGenerator("chemistry"), DeepEngineeringSolver(), DeepEngineeringVerifier()),
        "polymorph": (DeepEngineeringGenerator("polymorph"), DeepEngineeringSolver(), DeepEngineeringVerifier()),
        "computer_science": (DeepEngineeringGenerator("computer_science"), DeepEngineeringSolver(), DeepEngineeringVerifier()),
        "engineering": (DeepEngineeringGenerator("engineering"), DeepEngineeringSolver(), DeepEngineeringVerifier()),
    }

    if sandbox is not None:
        registry["coding"] = (
            CodingGenerator(),
            CodingSolver(sandbox),
            CodingVerifier(sandbox),
        )

    return registry


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    """Run the AxiomBench generation pipeline.

    Returns:
        Exit code (0, 1, 2, or 3).
    """
    parser = build_parser()

    # Parse — argparse exits with code 2 on parse errors; we want code 1.
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 1

    # Validate
    error = validate_args(args)
    if error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    export_format = args.format or settings.export.default_format

    # ------------------------------------------------------------------
    # Startup: create directories
    # ------------------------------------------------------------------
    datasets_dir = Path("datasets")
    logs_dir = Path("logs")
    try:
        datasets_dir.mkdir(parents=True, exist_ok=True)
        logs_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"Fatal: could not create output directories: {exc}", file=sys.stderr)
        return 3

    # ------------------------------------------------------------------
    # Run timestamp
    # ------------------------------------------------------------------
    run_ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%S")

    # ------------------------------------------------------------------
    # Logger
    # ------------------------------------------------------------------
    from axiombench.logging.structured_logger import StructuredLogger

    logger = StructuredLogger(run_timestamp=run_ts, log_dir=str(logs_dir))

    # ------------------------------------------------------------------
    # Docker / sandbox availability
    # ------------------------------------------------------------------
    sandbox = None
    coding_enabled = True

    try:
        from axiombench.sandbox.docker_sandbox import DockerSandbox

        sandbox = DockerSandbox()
        if not sandbox.is_available():
            print(
                "Warning: Docker is not available. Coding_Generator disabled for this run.",
                file=sys.stderr,
            )
            logger.log_exception(
                module="main",
                exc=RuntimeError("Docker not available at startup"),
            )
            coding_enabled = False
            sandbox = None
    except Exception as exc:
        print(
            f"Warning: Could not initialise Docker sandbox ({exc}). "
            "Coding_Generator disabled.",
            file=sys.stderr,
        )
        coding_enabled = False
        sandbox = None

    # ------------------------------------------------------------------
    # Build domain registry
    # ------------------------------------------------------------------
    registry = _build_domain_registry(sandbox=sandbox if coding_enabled else None)

    # ------------------------------------------------------------------
    # Determine categories and per-category counts
    # ------------------------------------------------------------------
    if args.category == ALL_CATEGORIES:
        active_categories = list(VALID_CATEGORIES)
        if not coding_enabled and "coding" in active_categories:
            active_categories.remove("coding")
        counts = distribute_count(args.count, len(active_categories))
        category_counts = dict(zip(active_categories, counts))
    else:
        if args.category == "coding" and not coding_enabled:
            print(
                "Error: --category coding requested but Docker is unavailable.",
                file=sys.stderr,
            )
            logger.close()
            return 3
        category_counts = {args.category: args.count}

    # ------------------------------------------------------------------
    # Scorer and exporter
    # ------------------------------------------------------------------
    from axiombench.scoring.difficulty_scorer import DifficultyScorer
    from axiombench.export.dataset_exporter import DatasetExporter
    from axiombench.export.manifest import ManifestManager
    from axiombench.orchestrator import run_pipeline
    from axiombench.sandbox.docker_sandbox import SandboxUnavailableError

    scorer = DifficultyScorer()
    exporter = DatasetExporter(run_timestamp=run_ts, datasets_dir=str(datasets_dir))
    manifest = ManifestManager(datasets_dir=str(datasets_dir))

    # ------------------------------------------------------------------
    # Generation loop
    # ------------------------------------------------------------------
    accepted_tasks: list = []
    rejection_reasons: dict[str, int] = {}
    output_paths: list[str] = []

    difficulty_filter = args.difficulty  # None or [min, max]

    for category, count in category_counts.items():
        if category not in registry:
            print(
                f"Warning: no registry entry for category '{category}', skipping.",
                file=sys.stderr,
            )
            continue

        gen, sol, ver = registry[category]
        generated_for_category = []

        accepted_count = 0
        attempts = 0
        max_attempts = count * 50
        while accepted_count < count and attempts < max_attempts:
            attempts += 1
            try:
                task = run_pipeline(
                    generator=gen,
                    solver=sol,
                    verifier=ver,
                    scorer=scorer,
                    logger=logger,
                    params={},
                    generation_method="standard",
                )
            except SandboxUnavailableError as exc:
                print(
                    f"Warning: Docker became unavailable mid-run ({exc}). "
                    "Coding_Generator disabled.",
                    file=sys.stderr,
                )
                logger.log_exception(module="main", exc=exc)
                # Disable coding for remainder of run
                if "coding" in registry:
                    del registry["coding"]
                break
            except Exception as exc:
                logger.log_exception(module="main", exc=exc)
                rejection_reasons["unhandled_exception"] = (
                    rejection_reasons.get("unhandled_exception", 0) + 1
                )
                continue

            if task is None:
                rejection_reasons["pipeline_failure"] = (
                    rejection_reasons.get("pipeline_failure", 0) + 1
                )
                continue

            # Apply difficulty filter
            if difficulty_filter is not None:
                d_min, d_max = difficulty_filter
                if not (d_min <= task.difficulty <= d_max):
                    rejection_reasons["difficulty_filter"] = (
                        rejection_reasons.get("difficulty_filter", 0) + 1
                    )
                    continue

            accepted_tasks.append(task)
            generated_for_category.append(task)
            accepted_count += 1

            # Progress line
            gen_method = (task.verification.metadata or {}).get(
                "generation_method", "standard"
            )
            print(
                f"[ACCEPTED] id={task.id} category={task.category} "
                f"difficulty={task.difficulty} method={gen_method}"
            )

        # Export accepted tasks for this category
        if generated_for_category:
            try:
                file_path = exporter.export(generated_for_category, category, fmt=export_format)
                output_paths.append(file_path)
                manifest.upsert(
                    file_path=file_path,
                    category=category,
                    task_count=len(generated_for_category),
                    generation_timestamp=run_ts,
                )
            except Exception as exc:
                logger.log_exception(module="main", exc=exc)

            # Also export each task to its own folder (Terminal Bench format)
            try:
                from axiombench.export.task_folder_exporter import TaskFolderExporter
                folder_exporter = TaskFolderExporter(
                    datasets_dir=str(datasets_dir),
                    author_name="AxiomBench Engine",
                    author_email="axiombench@local",
                )
                for task in generated_for_category:
                    folder_exporter.export(task)
            except Exception as exc:
                logger.log_exception(module="main_folder_export", exc=exc)

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    total_accepted = len(accepted_tasks)
    total_rejected = sum(rejection_reasons.values())

    print("\nGeneration complete.")
    print(f"  Accepted: {total_accepted}")
    if rejection_reasons:
        reasons_str = ", ".join(
            f"{r}: {n}" for r, n in sorted(rejection_reasons.items())
        )
        print(f"  Rejected: {total_rejected} ({reasons_str})")
    else:
        print(f"  Rejected: {total_rejected}")

    if output_paths:
        print(f"  Output: {', '.join(output_paths)}")

    logger.close()

    if total_accepted == 0:
        print("Warning: no tasks were accepted.", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
