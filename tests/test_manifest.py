"""
Unit tests for ManifestManager (axiombench/export/manifest.py).

Covers Requirement 9.2: the Engine SHALL update datasets/manifest.json by
upserting an entry keyed by file path, containing category, task_count,
generation_timestamp, and file_path.
"""

import json
import os

import pytest

from axiombench.export.manifest import ManifestManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLE_ENTRY = {
    "file_path": "datasets/logic_20240101T120000.json",
    "category": "logic",
    "task_count": 42,
    "generation_timestamp": "2024-01-01T12:00:00",
}


def make_manager(tmp_path) -> ManifestManager:
    """Return a ManifestManager whose datasets_dir lives inside tmp_path."""
    return ManifestManager(datasets_dir=str(tmp_path / "datasets"))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestManifestUpsertCreation:
    """Upserting into a non-existent manifest creates the file."""

    def test_creates_manifest_file(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        assert manifest_path.exists(), "manifest.json should be created"

    def test_creates_datasets_directory(self, tmp_path):
        """datasets/ directory is created if it doesn't exist."""
        datasets_dir = tmp_path / "datasets"
        assert not datasets_dir.exists()

        mgr = ManifestManager(datasets_dir=str(datasets_dir))
        mgr.upsert(**SAMPLE_ENTRY)

        assert datasets_dir.is_dir()

    def test_manifest_is_valid_json(self, tmp_path):
        """Manifest is valid JSON after upsert."""
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        content = manifest_path.read_text(encoding="utf-8")
        # Should not raise
        parsed = json.loads(content)
        assert isinstance(parsed, dict)


class TestManifestStructure:
    """The created manifest has the correct structure."""

    def test_keyed_by_file_path(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        assert SAMPLE_ENTRY["file_path"] in manifest

    def test_entry_contains_all_required_fields(self, tmp_path):
        """Each entry contains all four required fields."""
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = manifest[SAMPLE_ENTRY["file_path"]]

        assert "category" in entry
        assert "task_count" in entry
        assert "generation_timestamp" in entry
        assert "file_path" in entry

    def test_entry_field_values_are_correct(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = manifest[SAMPLE_ENTRY["file_path"]]

        assert entry["category"] == SAMPLE_ENTRY["category"]
        assert entry["task_count"] == SAMPLE_ENTRY["task_count"]
        assert entry["generation_timestamp"] == SAMPLE_ENTRY["generation_timestamp"]
        assert entry["file_path"] == SAMPLE_ENTRY["file_path"]


class TestManifestUpsertUpdate:
    """Upserting the same key updates the existing entry."""

    def test_same_key_updates_task_count(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        # Upsert again with updated task_count
        mgr.upsert(
            file_path=SAMPLE_ENTRY["file_path"],
            category=SAMPLE_ENTRY["category"],
            task_count=100,
            generation_timestamp=SAMPLE_ENTRY["generation_timestamp"],
        )

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = manifest[SAMPLE_ENTRY["file_path"]]

        assert entry["task_count"] == 100

    def test_same_key_does_not_duplicate_entries(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        assert len(manifest) == 1


class TestManifestMultipleEntries:
    """Upserting a different key adds a new entry without removing existing ones."""

    def test_different_key_adds_entry(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        second_entry = {
            "file_path": "datasets/math_20240101T130000.json",
            "category": "math",
            "task_count": 10,
            "generation_timestamp": "2024-01-01T13:00:00",
        }
        mgr.upsert(**second_entry)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        assert len(manifest) == 2
        assert SAMPLE_ENTRY["file_path"] in manifest
        assert second_entry["file_path"] in manifest

    def test_existing_entry_preserved_after_new_upsert(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        second_entry = {
            "file_path": "datasets/math_20240101T130000.json",
            "category": "math",
            "task_count": 10,
            "generation_timestamp": "2024-01-01T13:00:00",
        }
        mgr.upsert(**second_entry)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        original = manifest[SAMPLE_ENTRY["file_path"]]

        assert original["task_count"] == SAMPLE_ENTRY["task_count"]
        assert original["category"] == SAMPLE_ENTRY["category"]


class TestManifestFormatting:
    """Manifest is written with 2-space indentation."""

    def test_two_space_indentation(self, tmp_path):
        mgr = make_manager(tmp_path)
        mgr.upsert(**SAMPLE_ENTRY)

        manifest_path = tmp_path / "datasets" / "manifest.json"
        raw = manifest_path.read_text(encoding="utf-8")

        # Re-serialise with 2-space indent and compare
        parsed = json.loads(raw)
        expected = json.dumps(parsed, indent=2)
        assert raw == expected

    def test_manifest_utf8_encoding(self, tmp_path):
        """Manifest is written with UTF-8 encoding (non-ASCII category survives round-trip)."""
        mgr = make_manager(tmp_path)
        mgr.upsert(
            file_path="datasets/logic_test.json",
            category="lógic",  # non-ASCII to exercise encoding
            task_count=1,
            generation_timestamp="2024-01-01T00:00:00",
        )

        manifest_path = tmp_path / "datasets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["datasets/logic_test.json"]["category"] == "lógic"
