"""Unit tests for DatasetExporter.

Covers: Requirements 9.1, 9.5
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from axiombench.export.dataset_exporter import DatasetExporter
from axiombench.schema import GoldenResponse, Task, Verification


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

TIMESTAMP = "20240101T120000"


def make_task(task_id: str = "task-001", category: str = "logic") -> Task:
    """Return a minimal valid Task."""
    return Task(
        id=task_id,
        category=category,
        difficulty=5,
        prompt="What is the correct seating arrangement?",
        golden_response=GoldenResponse(
            answer="Alice, Bob, Carol",
            reasoning=["Step 1: Apply constraint A.", "Step 2: Apply constraint B."],
        ),
        verification=Verification(method="permutation_enumeration"),
    )


def make_tasks(n: int, category: str = "logic") -> list[Task]:
    return [make_task(task_id=f"task-{i:03d}", category=category) for i in range(1, n + 1)]


def read_dataset(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# File creation
# ---------------------------------------------------------------------------

class TestFileCreation:
    def test_write_creates_file_at_expected_path(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path / "datasets"))
        tasks = make_tasks(3)
        result_path = exporter.write(tasks, "logic")
        expected = tmp_path / "datasets" / f"logic_{TIMESTAMP}.json"
        assert result_path == expected
        assert result_path.exists()

    def test_export_creates_file_at_expected_path(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path / "datasets"))
        tasks = make_tasks(3)
        result_str = exporter.export(tasks, "logic")
        expected = tmp_path / "datasets" / f"logic_{TIMESTAMP}.json"
        assert Path(result_str) == expected
        assert expected.exists()

    def test_datasets_directory_created_if_absent(self, tmp_path: Path) -> None:
        datasets_dir = tmp_path / "new_datasets"
        assert not datasets_dir.exists()
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(datasets_dir))
        exporter.write(make_tasks(1), "logic")
        assert datasets_dir.exists()

    def test_datasets_directory_created_if_absent_via_export(self, tmp_path: Path) -> None:
        datasets_dir = tmp_path / "export_datasets"
        assert not datasets_dir.exists()
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(datasets_dir))
        exporter.export(make_tasks(1), "logic")
        assert datasets_dir.exists()

    def test_write_returns_path_object(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        result = exporter.write(make_tasks(1), "logic")
        assert isinstance(result, Path)

    def test_export_returns_string_path(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        result = exporter.export(make_tasks(1), "logic")
        assert isinstance(result, str)
        assert result.endswith(f"logic_{TIMESTAMP}.json")


# ---------------------------------------------------------------------------
# JSON structure
# ---------------------------------------------------------------------------

class TestJsonStructure:
    def test_written_file_has_metadata_and_tasks_keys(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(2), "logic")
        data = read_dataset(path)
        assert "metadata" in data
        assert "tasks" in data

    def test_metadata_category_matches_argument(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1), "math")
        data = read_dataset(path)
        assert data["metadata"]["category"] == "math"

    def test_metadata_generation_timestamp_matches_run_timestamp(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1), "logic")
        data = read_dataset(path)
        assert data["metadata"]["generation_timestamp"] == TIMESTAMP

    def test_metadata_task_count_equals_number_of_tasks_written(self, tmp_path: Path) -> None:
        tasks = make_tasks(5)
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(tasks, "logic")
        data = read_dataset(path)
        assert data["metadata"]["task_count"] == 5

    def test_tasks_array_length_matches_input(self, tmp_path: Path) -> None:
        tasks = make_tasks(4)
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(tasks, "logic")
        data = read_dataset(path)
        assert len(data["tasks"]) == 4


# ---------------------------------------------------------------------------
# Encoding and indentation
# ---------------------------------------------------------------------------

class TestEncodingAndIndentation:
    def test_file_uses_utf8_encoding(self, tmp_path: Path) -> None:
        task = Task(
            id="task-unicode",
            category="logic",
            difficulty=3,
            prompt="Ünïcödé prompt — αβγ",
            golden_response=GoldenResponse(answer="αβγ", reasoning=["Step αβγ."]),
            verification=Verification(method="test"),
        )
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write([task], "logic")
        raw_bytes = path.read_bytes()
        # Should decode cleanly as UTF-8
        text = raw_bytes.decode("utf-8")
        assert "αβγ" in text

    def test_file_uses_2_space_indentation(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1), "logic")
        text = path.read_text(encoding="utf-8")
        # 2-space indent means lines inside the top-level object start with "  "
        lines = text.splitlines()
        indented = [ln for ln in lines if ln.startswith("  ") and not ln.startswith("   ")]
        assert len(indented) > 0, "Expected lines with exactly 2-space indentation"


# ---------------------------------------------------------------------------
# Append behaviour (same Run Session)
# ---------------------------------------------------------------------------

class TestAppendBehaviour:
    def test_append_increases_task_count(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        exporter.write(make_tasks(3), "logic")
        path = exporter.write(make_tasks(2, category="logic"), "logic")
        data = read_dataset(path)
        assert data["metadata"]["task_count"] == 5

    def test_append_does_not_create_new_file(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path1 = exporter.write(make_tasks(2), "logic")
        path2 = exporter.write(make_tasks(2, category="logic"), "logic")
        assert path1 == path2

    def test_append_preserves_original_tasks(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        first_tasks = make_tasks(2)
        exporter.write(first_tasks, "logic")
        second_tasks = [make_task("task-extra", "logic")]
        path = exporter.write(second_tasks, "logic")
        data = read_dataset(path)
        ids = [t["id"] for t in data["tasks"]]
        assert "task-001" in ids
        assert "task-002" in ids
        assert "task-extra" in ids

    def test_append_updates_task_count_in_metadata(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        exporter.write(make_tasks(1), "logic")
        exporter.write(make_tasks(1, category="logic"), "logic")
        path = exporter.write(make_tasks(1, category="logic"), "logic")
        data = read_dataset(path)
        assert data["metadata"]["task_count"] == 3

    def test_different_categories_get_separate_files(self, tmp_path: Path) -> None:
        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path_logic = exporter.write(make_tasks(2, category="logic"), "logic")
        path_math = exporter.write(make_tasks(3, category="math"), "math")
        assert path_logic != path_math
        assert read_dataset(path_logic)["metadata"]["task_count"] == 2
        assert read_dataset(path_math)["metadata"]["task_count"] == 3


# ---------------------------------------------------------------------------
# Collision avoidance
# ---------------------------------------------------------------------------

class TestCollisionAvoidance:
    def test_collision_with_different_run_gets_suffix_2(self, tmp_path: Path) -> None:
        # Simulate a file from a DIFFERENT run with the same canonical name.
        existing = tmp_path / f"logic_{TIMESTAMP}.json"
        other_timestamp = "20230101T000000"
        existing.write_text(
            json.dumps({
                "metadata": {
                    "category": "logic",
                    "generation_timestamp": other_timestamp,
                    "task_count": 1,
                },
                "tasks": [],
            }, indent=2),
            encoding="utf-8",
        )

        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1), "logic")
        assert path.name == f"logic_{TIMESTAMP}_2.json"

    def test_collision_suffix_increments_when_2_also_exists(self, tmp_path: Path) -> None:
        other_timestamp = "20230101T000000"

        for name in (f"logic_{TIMESTAMP}.json", f"logic_{TIMESTAMP}_2.json"):
            (tmp_path / name).write_text(
                json.dumps({
                    "metadata": {
                        "category": "logic",
                        "generation_timestamp": other_timestamp,
                        "task_count": 0,
                    },
                    "tasks": [],
                }, indent=2),
                encoding="utf-8",
            )

        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1), "logic")
        assert path.name == f"logic_{TIMESTAMP}_3.json"

    def test_same_run_timestamp_reuses_existing_file(self, tmp_path: Path) -> None:
        """A file from the SAME run should be reused, not given a suffix."""
        existing = tmp_path / f"logic_{TIMESTAMP}.json"
        existing.write_text(
            json.dumps({
                "metadata": {
                    "category": "logic",
                    "generation_timestamp": TIMESTAMP,
                    "task_count": 2,
                },
                "tasks": [
                    json.loads(make_task("task-001").model_dump_json()),
                    json.loads(make_task("task-002").model_dump_json()),
                ],
            }, indent=2),
            encoding="utf-8",
        )

        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(make_tasks(1, category="logic"), "logic")
        assert path.name == f"logic_{TIMESTAMP}.json"
        data = read_dataset(path)
        assert data["metadata"]["task_count"] == 3


# ---------------------------------------------------------------------------
# Round-trip fidelity
# ---------------------------------------------------------------------------

class TestRoundTrip:
    def test_round_trip_field_equality(self, tmp_path: Path) -> None:
        original_tasks = [
            Task(
                id="rt-001",
                category="math",
                difficulty=7,
                prompt="Solve x^2 - 5x + 6 = 0.",
                golden_response=GoldenResponse(
                    answer="2, 3",
                    reasoning=["Factor: (x-2)(x-3)=0.", "Roots are x=2 and x=3."],
                ),
                verification=Verification(
                    method="substitution",
                    metadata={"degree": 2, "root_count": 2},
                ),
            ),
            Task(
                id="rt-002",
                category="math",
                difficulty=3,
                prompt="Is 17 prime?",
                golden_response=GoldenResponse(
                    answer="yes",
                    reasoning=["17 has no divisors other than 1 and itself."],
                ),
                verification=Verification(method="primality_check"),
            ),
        ]

        exporter = DatasetExporter(TIMESTAMP, datasets_dir=str(tmp_path))
        path = exporter.write(original_tasks, "math")

        data = read_dataset(path)
        restored_tasks = [Task(**t) for t in data["tasks"]]

        assert len(restored_tasks) == len(original_tasks)
        for original, restored in zip(original_tasks, restored_tasks):
            assert original.id == restored.id
            assert original.category == restored.category
            assert original.difficulty == restored.difficulty
            assert original.prompt == restored.prompt
            assert original.golden_response.answer == restored.golden_response.answer
            assert original.golden_response.reasoning == restored.golden_response.reasoning
            assert original.verification.method == restored.verification.method
            assert original.verification.metadata == restored.verification.metadata
