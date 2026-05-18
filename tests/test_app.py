"""Tests for the AxiomBench FastAPI dashboard (app.py).

Uses FastAPI's TestClient — no real server needed.
All file I/O uses tmp_path via monkeypatching.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from axiombench.app import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# /api/status
# ---------------------------------------------------------------------------

class TestStatus:
    def test_returns_200(self):
        resp = client.get("/api/status")
        assert resp.status_code == 200

    def test_has_sandbox_available_key(self):
        resp = client.get("/api/status")
        data = resp.json()
        assert "sandbox_available" in data
        assert isinstance(data["sandbox_available"], bool)

    def test_has_config_key(self):
        resp = client.get("/api/status")
        data = resp.json()
        assert "config" in data
        assert "sandbox" in data["config"]
        assert "export" in data["config"]
        assert "cli" in data["config"]

    def test_has_cwd_key(self):
        resp = client.get("/api/status")
        data = resp.json()
        assert "cwd" in data
        assert isinstance(data["cwd"], str)


# ---------------------------------------------------------------------------
# /api/stats
# ---------------------------------------------------------------------------

class TestStats:
    def test_returns_200(self):
        resp = client.get("/api/stats")
        assert resp.status_code == 200

    def test_has_required_keys(self):
        resp = client.get("/api/stats")
        data = resp.json()
        assert "total_datasets" in data
        assert "total_tasks" in data
        assert "category_distribution" in data
        assert "difficulty_distribution" in data

    def test_category_distribution_has_all_domains(self):
        resp = client.get("/api/stats")
        data = resp.json()
        for cat in ("logic", "math", "coding", "constraint", "graph"):
            assert cat in data["category_distribution"]

    def test_counts_are_non_negative(self):
        resp = client.get("/api/stats")
        data = resp.json()
        assert data["total_datasets"] >= 0
        assert data["total_tasks"] >= 0


# ---------------------------------------------------------------------------
# /api/datasets
# ---------------------------------------------------------------------------

class TestDatasets:
    def test_returns_200(self):
        resp = client.get("/api/datasets")
        assert resp.status_code == 200

    def test_returns_list(self):
        resp = client.get("/api/datasets")
        assert isinstance(resp.json(), list)


# ---------------------------------------------------------------------------
# /api/dataset/{filename}/tasks
# ---------------------------------------------------------------------------

class TestDatasetTasks:
    def test_404_for_nonexistent_file(self):
        resp = client.get("/api/dataset/nonexistent_file.json/tasks")
        assert resp.status_code == 404

    def test_pagination_params_accepted(self):
        # Even for a missing file we get 404, not 422 (params are valid)
        resp = client.get("/api/dataset/missing.json/tasks?page=1&limit=10")
        assert resp.status_code == 404

    def test_invalid_page_returns_422(self):
        resp = client.get("/api/dataset/any.json/tasks?page=0")
        assert resp.status_code == 422

    def test_invalid_limit_returns_422(self):
        resp = client.get("/api/dataset/any.json/tasks?limit=0")
        assert resp.status_code == 422

    def test_reads_json_dataset(self, tmp_path, monkeypatch):
        """Create a real JSON dataset file and verify the endpoint reads it."""
        datasets_dir = tmp_path / "datasets"
        datasets_dir.mkdir()

        task_data = {
            "metadata": {"category": "logic", "generation_timestamp": "20240101T120000", "task_count": 1},
            "tasks": [{
                "id": "test-001",
                "category": "logic",
                "difficulty": 5,
                "prompt": "Test prompt",
                "golden_response": {"answer": "A", "reasoning": ["Step 1."]},
                "verification": {"method": "test", "metadata": {"generation_method": "standard"}},
            }]
        }
        (datasets_dir / "logic_20240101T120000.json").write_text(
            json.dumps(task_data), encoding="utf-8"
        )

        # Monkeypatch settings to point to tmp datasets dir
        from axiombench import app as app_module
        from axiombench.config import ExportConfig
        original_dir = app_module.settings.export.output_dir
        app_module.settings.export.output_dir = str(datasets_dir)

        try:
            resp = client.get("/api/dataset/logic_20240101T120000.json/tasks")
            assert resp.status_code == 200
            data = resp.json()
            assert "tasks" in data
            assert data["total_count"] == 1
            assert data["tasks"][0]["id"] == "test-001"
        finally:
            app_module.settings.export.output_dir = original_dir


# ---------------------------------------------------------------------------
# /api/logs
# ---------------------------------------------------------------------------

class TestLogs:
    def test_returns_200(self):
        resp = client.get("/api/logs")
        assert resp.status_code == 200

    def test_returns_list(self):
        resp = client.get("/api/logs")
        assert isinstance(resp.json(), list)

    def test_limit_param_accepted(self):
        resp = client.get("/api/logs?limit=10")
        assert resp.status_code == 200

    def test_invalid_limit_returns_422(self):
        resp = client.get("/api/logs?limit=0")
        assert resp.status_code == 422

    def test_reads_log_entries(self, tmp_path, monkeypatch):
        """Create a real log file and verify the endpoint reads it."""
        logs_dir = tmp_path / "logs"
        logs_dir.mkdir()
        log_file = logs_dir / "run_20240101T120000.log"
        entries = [
            {"iso_timestamp": "2024-01-01T12:00:01+00:00", "event": "task_accepted",
             "task_id": "t-001", "category": "logic", "difficulty": 5, "generation_method": "standard"},
            {"iso_timestamp": "2024-01-01T12:00:02+00:00", "event": "task_rejected",
             "category": "math", "rejection_reason": "verifier_mismatch", "internal_structure": {}},
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")

        monkeypatch.chdir(tmp_path)
        resp = client.get("/api/logs")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        events = {e["event"] for e in data}
        assert "task_accepted" in events
        assert "task_rejected" in events


class TestLogFiles:
    def test_returns_200(self):
        resp = client.get("/api/log_files")
        assert resp.status_code == 200

    def test_returns_list(self):
        resp = client.get("/api/log_files")
        assert isinstance(resp.json(), list)

    def test_lists_log_files(self, tmp_path, monkeypatch):
        logs_dir = tmp_path / "logs"
        logs_dir.mkdir()
        (logs_dir / "run_20240101T120000.log").write_text(
            '{"iso_timestamp": "2024-01-01T12:00:00+00:00", "event": "task_accepted", '
            '"task_id": "t-1", "category": "logic", "difficulty": 5, "generation_method": "standard"}\n',
            encoding="utf-8",
        )
        monkeypatch.chdir(tmp_path)
        resp = client.get("/api/log_files")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["filename"] == "run_20240101T120000.log"
        assert data[0]["entry_count"] == 1


class TestGetLogFile:
    def test_404_for_nonexistent_file(self):
        resp = client.get("/api/logs/nonexistent_run.log")
        assert resp.status_code == 404

    def test_reads_specific_log_file(self, tmp_path, monkeypatch):
        logs_dir = tmp_path / "logs"
        logs_dir.mkdir()
        entry = {"iso_timestamp": "2024-01-01T12:00:00+00:00", "event": "task_accepted",
                 "task_id": "t-1", "category": "logic", "difficulty": 5, "generation_method": "standard"}
        (logs_dir / "run_20240101T120000.log").write_text(
            json.dumps(entry) + "\n", encoding="utf-8"
        )
        monkeypatch.chdir(tmp_path)
        resp = client.get("/api/logs/run_20240101T120000.log")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["event"] == "task_accepted"


# ---------------------------------------------------------------------------
# /api/dataset/{filename}/download
# ---------------------------------------------------------------------------

class TestDownload:
    def test_404_for_nonexistent_file(self):
        resp = client.get("/api/dataset/nonexistent.json/download")
        assert resp.status_code == 404

    def test_downloads_json_file(self, tmp_path, monkeypatch):
        datasets_dir = tmp_path / "datasets"
        datasets_dir.mkdir()
        content = json.dumps({"metadata": {}, "tasks": []})
        (datasets_dir / "logic_test.json").write_text(content, encoding="utf-8")

        from axiombench import app as app_module
        original_dir = app_module.settings.export.output_dir
        app_module.settings.export.output_dir = str(datasets_dir)

        try:
            resp = client.get("/api/dataset/logic_test.json/download")
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("application/json")
        finally:
            app_module.settings.export.output_dir = original_dir

    def test_downloads_csv_file(self, tmp_path, monkeypatch):
        datasets_dir = tmp_path / "datasets"
        datasets_dir.mkdir()
        (datasets_dir / "logic_test.csv").write_text(
            "id,category,difficulty\nt-1,logic,5\n", encoding="utf-8"
        )

        from axiombench import app as app_module
        original_dir = app_module.settings.export.output_dir
        app_module.settings.export.output_dir = str(datasets_dir)

        try:
            resp = client.get("/api/dataset/logic_test.csv/download")
            assert resp.status_code == 200
            assert "text/csv" in resp.headers["content-type"]
        finally:
            app_module.settings.export.output_dir = original_dir

    def test_downloads_jsonl_file(self, tmp_path, monkeypatch):
        datasets_dir = tmp_path / "datasets"
        datasets_dir.mkdir()
        (datasets_dir / "logic_test.jsonl").write_text(
            '{"id": "t-1"}\n', encoding="utf-8"
        )

        from axiombench import app as app_module
        original_dir = app_module.settings.export.output_dir
        app_module.settings.export.output_dir = str(datasets_dir)

        try:
            resp = client.get("/api/dataset/logic_test.jsonl/download")
            assert resp.status_code == 200
        finally:
            app_module.settings.export.output_dir = original_dir


# ---------------------------------------------------------------------------
# CORS headers
# ---------------------------------------------------------------------------

class TestCORS:
    def test_cors_headers_present_on_api_response(self):
        resp = client.get("/api/status", headers={"Origin": "http://localhost:3000"})
        assert resp.status_code == 200
        assert "access-control-allow-origin" in resp.headers

    def test_cors_preflight(self):
        resp = client.options(
            "/api/status",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        # FastAPI returns 200 for OPTIONS with CORS middleware
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Dashboard HTML
# ---------------------------------------------------------------------------

class TestDashboardUI:
    def test_root_returns_html(self):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]

    def test_html_contains_axiombench(self):
        resp = client.get("/")
        assert "AxiomBench" in resp.text

    def test_html_contains_chart_js(self):
        resp = client.get("/")
        assert "chart.js" in resp.text.lower() or "Chart.js" in resp.text
