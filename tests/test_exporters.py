import csv
import json
from pathlib import Path
from typing import Any
import pytest
from axiombench.schema import Task, GoldenResponse, Verification
from axiombench.export.dataset_exporter import DatasetExporter


@pytest.fixture
def sample_tasks() -> list[Task]:
    return [
        Task(
            id="test-task-1",
            category="logic",
            difficulty=5,
            prompt="Simple logical seating puzzle with 3 seats.",
            golden_response=GoldenResponse(
                answer="3",
                reasoning=["Seating logic enumerates correct seating combinations."]
            ),
            verification=Verification(
                method="logic_verifier",
                metadata={"generation_method": "standard"}
            )
        ),
        Task(
            id="test-task-2",
            category="logic",
            difficulty=6,
            prompt="Simple logical seating puzzle with 4 seats.",
            golden_response=GoldenResponse(
                answer="4",
                reasoning=["Seating logic enumerates correct seating combinations."]
            ),
            verification=Verification(
                method="logic_verifier",
                metadata={"generation_method": "standard"}
            )
        )
    ]


def test_export_json(tmp_path, sample_tasks):
    """Test standard JSON export format."""
    exporter = DatasetExporter(run_timestamp="20260518T200000", datasets_dir=str(tmp_path))
    file_path = exporter.write(sample_tasks, "logic", fmt="json")
    
    assert file_path.exists()
    assert file_path.suffix == ".json"
    
    # Verify content
    data = json.loads(file_path.read_text(encoding="utf-8"))
    assert data["metadata"]["category"] == "logic"
    assert data["metadata"]["task_count"] == 2
    assert len(data["tasks"]) == 2
    assert data["tasks"][0]["id"] == "test-task-1"


def test_export_jsonl(tmp_path, sample_tasks):
    """Test JSON Lines (JSONL) export format."""
    exporter = DatasetExporter(run_timestamp="20260518T200000", datasets_dir=str(tmp_path))
    file_path = exporter.write(sample_tasks, "logic", fmt="jsonl")
    
    assert file_path.exists()
    assert file_path.suffix == ".jsonl"
    
    # Read lines
    lines = file_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    
    task_1 = json.loads(lines[0])
    assert task_1["id"] == "test-task-1"
    assert task_1["verification"]["metadata"]["generation_timestamp"] == "20260518T200000"


def test_export_csv(tmp_path, sample_tasks):
    """Test CSV export format."""
    exporter = DatasetExporter(run_timestamp="20260518T200000", datasets_dir=str(tmp_path))
    file_path = exporter.write(sample_tasks, "logic", fmt="csv")
    
    assert file_path.exists()
    assert file_path.suffix == ".csv"
    
    # Read CSV
    with open(file_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        
    assert len(rows) == 2
    assert rows[0]["id"] == "test-task-1"
    assert rows[0]["difficulty"] == "5"
    assert rows[0]["golden_answer"] == "3"
    assert rows[0]["golden_reasoning"] == "Seating logic enumerates correct seating combinations."


def test_export_hf(tmp_path, sample_tasks):
    """Test Hugging Face compatible exporter (JSONL + metadata README.md)."""
    exporter = DatasetExporter(run_timestamp="20260518T200000", datasets_dir=str(tmp_path))
    dir_path = exporter.write(sample_tasks, "logic", fmt="hf")
    
    assert dir_path.exists()
    assert dir_path.is_dir()
    assert "hf_logic_20260518T200000" in dir_path.name
    
    jsonl_path = dir_path / "dataset.jsonl"
    readme_path = dir_path / "README.md"
    
    assert jsonl_path.exists()
    assert readme_path.exists()
    
    # Check README content has task metadata
    readme_content = readme_path.read_text(encoding="utf-8")
    assert "splits:" in readme_content
    assert "num_examples: 2" in readme_content
    assert "AxiomBench Synthetic Eval Dataset - Logic" in readme_content
