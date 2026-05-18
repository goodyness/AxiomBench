"""
Manifest manager for AxiomBench dataset export.

Handles reading, upserting, and writing the datasets/manifest.json file
as specified in Requirement 9.2.
"""

import json
import os


class ManifestManager:
    """Manages the datasets/manifest.json file.

    The manifest is a JSON object keyed by file path, where each entry
    contains: category, task_count, generation_timestamp, and file_path.
    """

    def __init__(self, datasets_dir: str = "datasets") -> None:
        self._datasets_dir = datasets_dir
        self._manifest_path = os.path.join(datasets_dir, "manifest.json")

    def upsert(
        self,
        file_path: str,
        category: str,
        task_count: int,
        generation_timestamp: str,
    ) -> None:
        """Read the existing manifest (if present), upsert an entry keyed by
        file_path, and write the updated manifest back to disk.

        Args:
            file_path: The dataset file path used as the manifest key.
            category: The task category (e.g. "logic", "math").
            task_count: Number of tasks in the dataset file.
            generation_timestamp: ISO 8601 timestamp of the generation run.
        """
        # Ensure the datasets directory exists
        os.makedirs(self._datasets_dir, exist_ok=True)

        # Read existing manifest or start fresh
        manifest: dict = {}
        if os.path.isfile(self._manifest_path):
            with open(self._manifest_path, encoding="utf-8") as fh:
                manifest = json.load(fh)

        # Upsert the entry
        manifest[file_path] = {
            "category": category,
            "task_count": task_count,
            "generation_timestamp": generation_timestamp,
            "file_path": file_path,
        }

        # Write back with 2-space indentation
        with open(self._manifest_path, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2)
