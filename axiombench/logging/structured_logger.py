"""
Structured JSON Lines logger for AxiomBench engine run sessions.

Writes one JSON object per line to logs/run_{timestamp}.log.
Satisfies Requirements 12.1, 12.2, 12.3, 12.4.
"""

import json
import os
import traceback
from datetime import datetime, timezone
from pathlib import Path

from axiombench.schema import Task


class StructuredLogger:
    """
    Writes structured log entries in JSON Lines format to a per-run log file.

    Each entry always includes an ``iso_timestamp`` field with the entry's
    creation time in ISO 8601 format.  The log file is opened in append mode
    so multiple logger instances (or restarts) targeting the same run
    timestamp accumulate entries rather than overwriting them.

    Args:
        run_timestamp: A string that uniquely identifies the current run
            session (e.g. ``"20240101T120000"``).  The log file will be
            written to ``logs/run_{run_timestamp}.log``.
        log_dir: Directory in which to create the log file.  Defaults to
            ``"logs"`` relative to the current working directory.
    """

    def __init__(self, run_timestamp: str, log_dir: str = "logs") -> None:
        self._log_dir = Path(log_dir)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        log_path = self._log_dir / f"run_{run_timestamp}.log"
        # Open in append mode so multiple calls accumulate entries.
        self._file = open(log_path, "a", encoding="utf-8")  # noqa: WPS515

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def log_acceptance(self, task: Task) -> None:
        """Log a ``task_accepted`` event.

        Extracts ``generation_method`` from ``task.verification.metadata``
        (defaults to ``"standard"`` when absent or when the metadata dict
        does not contain the key).

        Args:
            task: The accepted :class:`~axiombench.schema.Task` instance.
        """
        generation_method = "standard"
        if task.verification.metadata:
            generation_method = task.verification.metadata.get(
                "generation_method", "standard"
            )

        entry = {
            "iso_timestamp": self._now(),
            "event": "task_accepted",
            "task_id": task.id,
            "category": task.category,
            "difficulty": task.difficulty,
            "generation_method": generation_method,
        }
        self._write(entry)

    def log_rejection(
        self, category: str, reason: str, internal_structure: dict
    ) -> None:
        """Log a ``task_rejected`` event.

        Args:
            category: The task category (e.g. ``"logic"``).
            reason: A short string describing why the task was rejected
                (e.g. ``"verifier_mismatch"``).
            internal_structure: A dict containing the identifying fields
                from the task schema plus the specific field or constraint
                value that caused the rejection.
        """
        entry = {
            "iso_timestamp": self._now(),
            "event": "task_rejected",
            "category": category,
            "rejection_reason": reason,
            "internal_structure": internal_structure,
        }
        self._write(entry)

    def log_exception(self, module: str, exc: Exception) -> None:
        """Log an ``exception`` event.

        Args:
            module: The name of the module where the exception was raised
                (e.g. ``"graph_generator"``).
            exc: The exception instance.
        """
        entry = {
            "iso_timestamp": self._now(),
            "event": "exception",
            "module": module,
            "exception_type": type(exc).__name__,
            "message": str(exc),
            "stack_trace": traceback.format_exc(),
        }
        self._write(entry)

    def log_substitution(self, task_id: str, component_name: str) -> None:
        """Log a ``difficulty_component_substituted`` event.

        Called when a difficulty scoring component cannot be computed and
        is substituted with ``0.0`` (see Requirement 8.5).

        Args:
            task_id: The id of the task being scored.
            component_name: The name of the component that was substituted.
        """
        entry = {
            "iso_timestamp": self._now(),
            "event": "difficulty_component_substituted",
            "task_id": task_id,
            "component_name": component_name,
        }
        self._write(entry)

    def close(self) -> None:
        """Flush and close the underlying log file."""
        self._file.flush()
        self._file.close()

    # ------------------------------------------------------------------
    # Context-manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "StructuredLogger":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _now() -> str:
        """Return the current UTC time as an ISO 8601 string."""
        return datetime.now(tz=timezone.utc).isoformat()

    def _write(self, entry: dict) -> None:
        """Serialise *entry* as a single JSON line and flush immediately."""
        self._file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._file.flush()
