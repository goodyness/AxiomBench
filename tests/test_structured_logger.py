"""
Unit tests for StructuredLogger (Requirements 12.1–12.4).

All file I/O is performed inside pytest's tmp_path fixture so no real
logs/ directory is created or polluted during the test run.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from axiombench.logging.structured_logger import StructuredLogger
from axiombench.schema import GoldenResponse, Task, Verification


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_task(
    task_id: str = "logic-001",
    category: str = "logic",
    difficulty: int = 7,
    generation_method: str = "standard",
) -> Task:
    """Build a minimal valid Task for testing."""
    return Task(
        id=task_id,
        category=category,
        difficulty=difficulty,
        prompt="Who sits where?",
        golden_response=GoldenResponse(
            answer="Alice, Bob, Carol",
            reasoning=["Step 1: apply constraint A.", "Step 2: apply constraint B."],
        ),
        verification=Verification(
            method="permutation_enumeration",
            metadata={"generation_method": generation_method},
        ),
    )


def _read_lines(log_path: Path) -> list[dict]:
    """Read all JSON Lines from *log_path* and return as a list of dicts."""
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _make_logger(tmp_path: Path, ts: str = "20240101T120000") -> StructuredLogger:
    return StructuredLogger(run_timestamp=ts, log_dir=str(tmp_path / "logs"))


def _log_path(tmp_path: Path, ts: str = "20240101T120000") -> Path:
    return tmp_path / "logs" / f"run_{ts}.log"


# ---------------------------------------------------------------------------
# log_acceptance
# ---------------------------------------------------------------------------


class TestLogAcceptance:
    def test_writes_all_required_fields(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        task = _make_task()
        logger.log_acceptance(task)
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 1
        entry = entries[0]

        assert entry["event"] == "task_accepted"
        assert entry["task_id"] == "logic-001"
        assert entry["category"] == "logic"
        assert entry["difficulty"] == 7
        assert entry["generation_method"] == "standard"
        assert "iso_timestamp" in entry

    def test_generation_method_adversarial(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        task = _make_task(generation_method="adversarial")
        logger.log_acceptance(task)
        logger.close()

        entry = _read_lines(_log_path(tmp_path))[0]
        assert entry["generation_method"] == "adversarial"

    def test_generation_method_defaults_to_standard_when_metadata_missing(
        self, tmp_path: Path
    ) -> None:
        task = Task(
            id="math-001",
            category="math",
            difficulty=5,
            prompt="Solve x^2 - 5x + 6 = 0.",
            golden_response=GoldenResponse(
                answer="2, 3", reasoning=["Factor the polynomial."]
            ),
            verification=Verification(method="substitution", metadata=None),
        )
        logger = _make_logger(tmp_path)
        logger.log_acceptance(task)
        logger.close()

        entry = _read_lines(_log_path(tmp_path))[0]
        assert entry["generation_method"] == "standard"

    def test_generation_method_defaults_when_key_absent_from_metadata(
        self, tmp_path: Path
    ) -> None:
        task = Task(
            id="graph-001",
            category="graph",
            difficulty=3,
            prompt="Find the shortest path.",
            golden_response=GoldenResponse(
                answer="A -> B -> C", reasoning=["BFS traversal."]
            ),
            verification=Verification(
                method="nx_shortest_path", metadata={"node_count": 5}
            ),
        )
        logger = _make_logger(tmp_path)
        logger.log_acceptance(task)
        logger.close()

        entry = _read_lines(_log_path(tmp_path))[0]
        assert entry["generation_method"] == "standard"


# ---------------------------------------------------------------------------
# log_rejection
# ---------------------------------------------------------------------------


class TestLogRejection:
    def test_writes_all_required_fields(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        internal = {"task_type": "polynomial_roots", "expression": "x**2 - 5*x + 6"}
        logger.log_rejection(
            category="math",
            reason="verifier_mismatch",
            internal_structure=internal,
        )
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 1
        entry = entries[0]

        assert entry["event"] == "task_rejected"
        assert entry["category"] == "math"
        assert entry["rejection_reason"] == "verifier_mismatch"
        assert entry["internal_structure"] == internal
        assert "iso_timestamp" in entry

    def test_internal_structure_preserved_exactly(self, tmp_path: Path) -> None:
        internal = {"entities": ["A", "B", "C"], "constraint_count": 3, "nested": {"x": 1}}
        logger = _make_logger(tmp_path)
        logger.log_rejection("logic", "schema_validation_failure", internal)
        logger.close()

        entry = _read_lines(_log_path(tmp_path))[0]
        assert entry["internal_structure"] == internal


# ---------------------------------------------------------------------------
# log_exception
# ---------------------------------------------------------------------------


class TestLogException:
    def test_writes_all_required_fields(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        try:
            raise ValueError("something went wrong")
        except ValueError as exc:
            logger.log_exception(module="graph_generator", exc=exc)
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 1
        entry = entries[0]

        assert entry["event"] == "exception"
        assert entry["module"] == "graph_generator"
        assert entry["exception_type"] == "ValueError"
        assert entry["message"] == "something went wrong"
        assert "stack_trace" in entry
        assert isinstance(entry["stack_trace"], str)
        assert "iso_timestamp" in entry

    def test_exception_type_reflects_actual_class(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        try:
            raise RuntimeError("boom")
        except RuntimeError as exc:
            logger.log_exception("orchestrator", exc)
        logger.close()

        entry = _read_lines(_log_path(tmp_path))[0]
        assert entry["exception_type"] == "RuntimeError"


# ---------------------------------------------------------------------------
# log_substitution
# ---------------------------------------------------------------------------


class TestLogSubstitution:
    def test_writes_all_required_fields(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_substitution(task_id="logic-007", component_name="branching_factor")
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 1
        entry = entries[0]

        assert entry["event"] == "difficulty_component_substituted"
        assert entry["task_id"] == "logic-007"
        assert entry["component_name"] == "branching_factor"
        assert "iso_timestamp" in entry


# ---------------------------------------------------------------------------
# JSON validity
# ---------------------------------------------------------------------------


class TestJsonValidity:
    def test_every_entry_is_valid_json(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_acceptance(_make_task())
        logger.log_rejection("math", "verifier_mismatch", {"expr": "x**2"})
        try:
            raise TypeError("bad type")
        except TypeError as exc:
            logger.log_exception("math_generator", exc)
        logger.log_substitution("math-001", "solver_complexity")
        logger.close()

        raw_lines = _log_path(tmp_path).read_text(encoding="utf-8").strip().splitlines()
        assert len(raw_lines) == 4
        for line in raw_lines:
            # Must not raise
            parsed = json.loads(line)
            assert isinstance(parsed, dict)


# ---------------------------------------------------------------------------
# iso_timestamp validity
# ---------------------------------------------------------------------------


class TestIsoTimestamp:
    def _assert_valid_iso(self, ts: str) -> None:
        # datetime.fromisoformat raises ValueError for invalid strings.
        dt = datetime.fromisoformat(ts)
        # Timestamps should be timezone-aware (UTC).
        assert dt.tzinfo is not None

    def test_acceptance_timestamp_is_valid_iso8601(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_acceptance(_make_task())
        logger.close()
        entry = _read_lines(_log_path(tmp_path))[0]
        self._assert_valid_iso(entry["iso_timestamp"])

    def test_rejection_timestamp_is_valid_iso8601(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_rejection("logic", "reason", {})
        logger.close()
        entry = _read_lines(_log_path(tmp_path))[0]
        self._assert_valid_iso(entry["iso_timestamp"])

    def test_exception_timestamp_is_valid_iso8601(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        try:
            raise Exception("err")
        except Exception as exc:
            logger.log_exception("mod", exc)
        logger.close()
        entry = _read_lines(_log_path(tmp_path))[0]
        self._assert_valid_iso(entry["iso_timestamp"])

    def test_substitution_timestamp_is_valid_iso8601(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_substitution("t-1", "comp")
        logger.close()
        entry = _read_lines(_log_path(tmp_path))[0]
        self._assert_valid_iso(entry["iso_timestamp"])


# ---------------------------------------------------------------------------
# Multiple calls append multiple lines
# ---------------------------------------------------------------------------


class TestAppendBehavior:
    def test_multiple_calls_append_multiple_lines(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_acceptance(_make_task("t-1"))
        logger.log_acceptance(_make_task("t-2"))
        logger.log_acceptance(_make_task("t-3"))
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 3
        assert entries[0]["task_id"] == "t-1"
        assert entries[1]["task_id"] == "t-2"
        assert entries[2]["task_id"] == "t-3"

    def test_mixed_event_types_all_appended(self, tmp_path: Path) -> None:
        logger = _make_logger(tmp_path)
        logger.log_acceptance(_make_task())
        logger.log_rejection("graph", "precondition_violated", {"nodes": 2})
        logger.log_substitution("g-001", "ambiguity_resistance")
        logger.close()

        entries = _read_lines(_log_path(tmp_path))
        assert len(entries) == 3
        events = [e["event"] for e in entries]
        assert events == [
            "task_accepted",
            "task_rejected",
            "difficulty_component_substituted",
        ]

    def test_second_logger_instance_appends_to_same_file(
        self, tmp_path: Path
    ) -> None:
        """Two logger instances with the same timestamp share the same file."""
        ts = "20240101T130000"
        logger1 = _make_logger(tmp_path, ts)
        logger1.log_acceptance(_make_task("t-1"))
        logger1.close()

        logger2 = _make_logger(tmp_path, ts)
        logger2.log_acceptance(_make_task("t-2"))
        logger2.close()

        entries = _read_lines(_log_path(tmp_path, ts))
        assert len(entries) == 2


# ---------------------------------------------------------------------------
# logs/ directory creation
# ---------------------------------------------------------------------------


class TestDirectoryCreation:
    def test_logs_directory_created_if_not_exists(self, tmp_path: Path) -> None:
        log_dir = tmp_path / "new_logs_dir"
        assert not log_dir.exists()

        logger = StructuredLogger(run_timestamp="20240101T140000", log_dir=str(log_dir))
        logger.log_acceptance(_make_task())
        logger.close()

        assert log_dir.is_dir()
        log_file = log_dir / "run_20240101T140000.log"
        assert log_file.exists()

    def test_nested_logs_directory_created(self, tmp_path: Path) -> None:
        log_dir = tmp_path / "a" / "b" / "c"
        assert not log_dir.exists()

        logger = StructuredLogger(run_timestamp="ts", log_dir=str(log_dir))
        logger.log_substitution("x", "y")
        logger.close()

        assert log_dir.is_dir()
