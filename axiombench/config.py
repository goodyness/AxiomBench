"""Unified configuration manager for AxiomBench using Pydantic."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field

# Support tomllib in python 3.11+
if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib  # type: ignore[import-not-found]
    except ImportError:
        tomllib = None  # type: ignore[assignment]


class SandboxConfig(BaseModel):
    """Docker Sandbox execution limits and options."""
    image_name: str = "axiombench-sandbox:latest"
    cpu_limit_seconds: int = Field(default=10, ge=1, le=60)
    memory_limit_mb: int = Field(default=128, ge=16, le=2048)
    output_truncate_bytes: int = Field(default=512 * 1024, ge=1024)


class ExportConfig(BaseModel):
    """Dataset export configurations."""
    default_format: Literal["json", "jsonl", "csv", "hf"] = "json"
    output_dir: str = "datasets"


class CLIConfig(BaseModel):
    """General CLI boundaries."""
    count_max: int = Field(default=10000, ge=1)
    difficulty_min: int = Field(default=1, ge=1)
    difficulty_max: int = Field(default=10, ge=1)


class Config(BaseModel):
    """Global configuration settings for AxiomBench."""
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)
    cli: CLIConfig = Field(default_factory=CLIConfig)

    @classmethod
    def load(cls) -> Config:
        """Load configuration from axiombench.toml or axiombench.json.

        Falls back to default settings if no configuration file is found.
        """
        # Look in current working directory
        cwd = Path.cwd()
        toml_path = cwd / "axiombench.toml"
        json_path = cwd / "axiombench.json"

        if toml_path.exists():
            if tomllib is None:
                # If tomllib/tomli is not available (e.g. running on <3.11 and tomli not installed),
                # print warning and fallback
                print("Warning: TOML config found but 'tomllib'/'tomli' is unavailable. Using defaults.", file=sys.stderr)
                return cls()
            try:
                with open(toml_path, "rb") as f:
                    data = tomllib.load(f)
                return cls.model_validate(data)
            except Exception as exc:
                print(f"Warning: Failed to parse configuration from {toml_path} ({exc}). Using defaults.", file=sys.stderr)

        elif json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return cls.model_validate(data)
            except Exception as exc:
                print(f"Warning: Failed to parse configuration from {json_path} ({exc}). Using defaults.", file=sys.stderr)

        return cls()


# Global settings instance
settings = Config.load()
