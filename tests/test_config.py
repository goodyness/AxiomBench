import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from axiombench.config import Config, SandboxConfig, ExportConfig, CLIConfig


def test_default_config_instantiation():
    """Test that Config and its sub-configs instantiate with correct defaults."""
    config = Config()
    assert config.sandbox.image_name == "axiombench-sandbox:latest"
    assert config.sandbox.cpu_limit_seconds == 10
    assert config.sandbox.memory_limit_mb == 128
    assert config.export.default_format == "json"
    assert config.export.output_dir == "datasets"
    assert config.cli.count_max == 10000


def test_sandbox_config_validation():
    """Test that SandboxConfig validates fields correctly according to constraints."""
    # CPU limit must be between 1 and 60
    with pytest.raises(ValidationError):
        SandboxConfig(cpu_limit_seconds=0)
    with pytest.raises(ValidationError):
        SandboxConfig(cpu_limit_seconds=61)

    # Memory limit must be between 16 and 2048
    with pytest.raises(ValidationError):
        SandboxConfig(memory_limit_mb=15)
    with pytest.raises(ValidationError):
        SandboxConfig(memory_limit_mb=2049)


def test_load_from_json(tmp_path, monkeypatch):
    """Test that Config loads values correctly from a JSON file."""
    # Setup temporary directory and mock CWD
    monkeypatch.chdir(tmp_path)

    config_data = {
        "sandbox": {
            "image_name": "custom-sandbox:latest",
            "cpu_limit_seconds": 5,
            "memory_limit_mb": 256,
        },
        "export": {
            "default_format": "jsonl",
            "output_dir": "custom_datasets",
        },
        "cli": {
            "count_max": 500,
        }
    }

    # Write JSON config
    json_file = tmp_path / "axiombench.json"
    json_file.write_text(json.dumps(config_data), encoding="utf-8")

    # Load configuration
    loaded_config = Config.load()
    assert loaded_config.sandbox.image_name == "custom-sandbox:latest"
    assert loaded_config.sandbox.cpu_limit_seconds == 5
    assert loaded_config.sandbox.memory_limit_mb == 256
    assert loaded_config.export.default_format == "jsonl"
    assert loaded_config.export.output_dir == "custom_datasets"
    assert loaded_config.cli.count_max == 500


def test_load_from_toml(tmp_path, monkeypatch):
    """Test that Config loads values correctly from a TOML file."""
    monkeypatch.chdir(tmp_path)

    toml_content = """
[sandbox]
image_name = "toml-sandbox:latest"
cpu_limit_seconds = 8
memory_limit_mb = 512

[export]
default_format = "csv"
output_dir = "toml_datasets"

[cli]
count_max = 100
"""

    # Write TOML config
    toml_file = tmp_path / "axiombench.toml"
    toml_file.write_text(toml_content, encoding="utf-8")

    # Load configuration
    loaded_config = Config.load()
    assert loaded_config.sandbox.image_name == "toml-sandbox:latest"
    assert loaded_config.sandbox.cpu_limit_seconds == 8
    assert loaded_config.sandbox.memory_limit_mb == 512
    assert loaded_config.export.default_format == "csv"
    assert loaded_config.export.output_dir == "toml_datasets"
    assert loaded_config.cli.count_max == 100
