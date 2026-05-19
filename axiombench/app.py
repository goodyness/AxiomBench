"""FastAPI dashboard for AxiomBench.

The Python module exposes data/generation APIs and serves a static single-page
dashboard from ``axiombench/static``. The UI is intentionally decoupled from the
backend so it can evolve without turning this file into a large HTML string.
"""

from __future__ import annotations

import asyncio
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from axiombench.config import settings


PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
VALID_CATEGORIES = (
    "logic", "math", "coding", "constraint", "graph",
    "chemistry", "polymorph", "computer_science", "engineering",
)

app = FastAPI(
    title="AxiomBench Dashboard",
    description="Local dashboard for generating, browsing, and inspecting AxiomBench tasks.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _datasets_dir() -> Path:
    return Path(settings.export.output_dir)


def _safe_child(base: Path, *parts: str) -> Path:
    path = base.joinpath(*parts).resolve()
    try:
        path.relative_to(base.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid path") from exc
    return path


def _media_type(path: Path) -> str:
    return {
        ".json": "application/json", ".jsonl": "application/x-ndjson",
        ".csv": "text/csv", ".txt": "text/plain", ".py": "text/x-python",
        ".cpp": "text/x-c++src", ".zip": "application/zip",
        ".html": "text/html", ".css": "text/css", ".js": "application/javascript",
    }.get(path.suffix.lower(), "application/octet-stream")


def _load_dataset_tasks(file_path: Path) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    if file_path.suffix == ".json":
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return data.get("tasks", [])
    if file_path.suffix == ".jsonl":
        for line in file_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                tasks.append(json.loads(line))
        return tasks
    if file_path.suffix == ".csv":
        with file_path.open("r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                tasks.append({
                    "id": row.get("id"),
                    "category": row.get("category"),
                    "difficulty": int(row.get("difficulty", 5)),
                    "prompt": row.get("prompt"),
                    "golden_response": {
                        "answer": row.get("golden_answer"),
                        "reasoning": row.get("golden_reasoning", "").split(" | "),
                    },
                    "verification": {
                        "method": row.get("verification_method"),
                        "metadata": {"generation_method": row.get("generation_method")},
                    },
                })
        return tasks
    return tasks


def _dataset_summary(path: Path) -> dict[str, Any] | None:
    try:
        if path.is_file() and path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            if "tasks" not in data:
                return None
            meta = data.get("metadata", {})
            return {
                "name": path.name, "format": "json",
                "category": meta.get("category", "unknown"),
                "task_count": meta.get("task_count", len(data.get("tasks", []))),
                "timestamp": meta.get("generation_timestamp", ""),
                "size_bytes": path.stat().st_size, "modified": path.stat().st_mtime,
            }
        if path.is_file() and path.suffix in {".jsonl", ".csv"}:
            tasks = _load_dataset_tasks(path)
            return {
                "name": path.name, "format": path.suffix.lstrip("."),
                "category": tasks[0].get("category", "unknown") if tasks else "unknown",
                "task_count": len(tasks),
                "timestamp": path.stem.split("_")[-1] if "_" in path.stem else "",
                "size_bytes": path.stat().st_size, "modified": path.stat().st_mtime,
            }
        if path.is_dir() and path.name.startswith("hf_"):
            jsonl_path = path / "dataset.jsonl"
            if jsonl_path.exists():
                tasks = _load_dataset_tasks(jsonl_path)
                return {
                    "name": path.name, "format": "hf",
                    "category": path.name.split("_")[1] if len(path.name.split("_")) > 1 else "unknown",
                    "task_count": len(tasks),
                    "timestamp": path.name.split("_")[-1] if "_" in path.name else "",
                    "size_bytes": jsonl_path.stat().st_size, "modified": path.stat().st_mtime,
                }
    except Exception:
        return None
    return None


@app.get("/", response_class=FileResponse)
def get_dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    sandbox_available = False
    try:
        from axiombench.sandbox.docker_sandbox import DockerSandbox
        sandbox_available = DockerSandbox().is_available()
    except Exception:
        pass
    return {
        "sandbox_available": sandbox_available,
        "categories": [*VALID_CATEGORIES, "all"],
        "config": {
            "sandbox": settings.sandbox.model_dump(),
            "export": settings.export.model_dump(),
            "cli": settings.cli.model_dump(),
        },
        "cwd": str(Path.cwd()),
    }


@app.get("/api/datasets")
def list_datasets() -> list[dict[str, Any]]:
    base = _datasets_dir()
    if not base.exists():
        return []
    rows = [_dataset_summary(p) for p in base.iterdir() if not p.name.startswith("task_")]
    return sorted([r for r in rows if r], key=lambda x: x.get("modified", 0), reverse=True)


@app.get("/api/dataset/{filename}/tasks")
def get_dataset_tasks(
    filename: str,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    search: str | None = None,
    category: str | None = None,
    min_difficulty: int | None = None,
    max_difficulty: int | None = None,
) -> dict[str, Any]:
    base = _datasets_dir()
    file_path = _safe_child(base, filename)
    if filename.startswith("hf_") and file_path.is_dir():
        file_path = _safe_child(file_path, "dataset.jsonl")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")
    try:
        tasks = _load_dataset_tasks(file_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to parse dataset: {exc}") from exc
    filtered = []
    for task in tasks:
        if category and task.get("category") != category:
            continue
        diff = int(task.get("difficulty", 5))
        if min_difficulty is not None and diff < min_difficulty:
            continue
        if max_difficulty is not None and diff > max_difficulty:
            continue
        if search:
            haystack = " ".join([
                str(task.get("id", "")), str(task.get("prompt", "")),
                str(task.get("golden_response", {}).get("answer", "")),
            ]).lower()
            if search.lower() not in haystack:
                continue
        filtered.append(task)
    total = len(filtered)
    start = (page - 1) * limit
    return {"tasks": filtered[start:start + limit], "total_count": total, "page": page,
            "limit": limit, "total_pages": (total + limit - 1) // limit}


@app.get("/api/stats")
def get_stats() -> dict[str, Any]:
    category_counts = {cat: 0 for cat in VALID_CATEGORIES}
    difficulty_counts = {str(i): 0 for i in range(1, 11)}
    total_datasets = 0
    total_tasks = 0
    for row in list_datasets():
        try:
            path = _datasets_dir() / row["name"]
            if row["format"] == "hf":
                path = path / "dataset.jsonl"
            tasks = _load_dataset_tasks(path)
        except Exception:
            tasks = []
        total_datasets += 1
        total_tasks += len(tasks)
        for task in tasks:
            cat = task.get("category")
            if cat in category_counts:
                category_counts[cat] += 1
            diff = str(task.get("difficulty", 5))
            if diff in difficulty_counts:
                difficulty_counts[diff] += 1
    return {
        "total_datasets": total_datasets,
        "total_tasks": total_tasks,
        "task_folders": len(_list_task_folders()),
        "category_distribution": category_counts,
        "difficulty_distribution": difficulty_counts,
    }


def _list_task_folders() -> list[dict[str, Any]]:
    base = _datasets_dir()
    if not base.exists():
        return []
    folders = []
    for folder in base.iterdir():
        if not folder.is_dir() or not folder.name.startswith("task_"):
            continue
        record: dict[str, Any] = {"name": folder.name, "path": str(folder), "modified": folder.stat().st_mtime}
        dataset_json = folder / "dataset.json"
        if dataset_json.exists():
            try:
                data = json.loads(dataset_json.read_text(encoding="utf-8"))
                record.update({
                    "id": data.get("id", folder.name.removeprefix("task_")),
                    "category": data.get("category", "unknown"),
                    "difficulty": data.get("difficulty"),
                    "prompt_preview": str(data.get("prompt", ""))[:240],
                })
            except Exception:
                pass
        record.setdefault("id", folder.name.removeprefix("task_"))
        record.setdefault("category", "unknown")
        record.setdefault("difficulty", None)
        record["files"] = sorted(str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*") if p.is_file())
        folders.append(record)
    return sorted(folders, key=lambda x: x["modified"], reverse=True)


@app.get("/api/task-folders")
def list_task_folders(
    category: str | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
) -> list[dict[str, Any]]:
    folders = _list_task_folders()
    if category:
        folders = [f for f in folders if f.get("category") == category]
    if search:
        needle = search.lower()
        folders = [f for f in folders if needle in json.dumps(f, default=str).lower()]
    return folders[:limit]


@app.get("/api/task-folders/{folder_name}")
def get_task_folder(folder_name: str) -> dict[str, Any]:
    base = _safe_child(_datasets_dir(), folder_name)
    if not base.is_dir() or not folder_name.startswith("task_"):
        raise HTTPException(status_code=404, detail="Task folder not found")
    files = sorted(str(p.relative_to(base)).replace("\\", "/") for p in base.rglob("*") if p.is_file())
    payload: dict[str, Any] = {"name": folder_name, "files": files}
    for name in ("prompt.txt", "golden_response.txt", "golden_response.json", "details.txt", "sources.txt", "dataset.json"):
        path = base / name
        if path.exists():
            text = path.read_text(encoding="utf-8")
            payload[name.replace(".", "_")] = json.loads(text) if name.endswith(".json") else text
    expected_dir = base / "expected_outputs"
    if expected_dir.exists():
        payload["expected_outputs"] = sorted(str(p.relative_to(expected_dir)).replace("\\", "/") for p in expected_dir.rglob("*") if p.is_file())
    return payload


@app.get("/api/task-folders/{folder_name}/file/{file_path:path}")
def get_task_folder_file(folder_name: str, file_path: str) -> FileResponse:
    folder = _safe_child(_datasets_dir(), folder_name)
    if not folder.is_dir() or not folder_name.startswith("task_"):
        raise HTTPException(status_code=404, detail="Task folder not found")
    path = _safe_child(folder, file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path=str(path), media_type=_media_type(path), filename=path.name)


@app.get("/api/dataset/{filename}/download")
def download_dataset(filename: str) -> FileResponse:
    path = _safe_child(_datasets_dir(), filename)
    if filename.startswith("hf_") and path.is_dir():
        path = _safe_child(path, "dataset.jsonl")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Dataset file not found")
    return FileResponse(path=str(path), media_type=_media_type(path), filename=path.name)


@app.get("/api/logs")
def list_logs(limit: int = Query(50, ge=1, le=500)) -> list[dict[str, Any]]:
    logs_dir = Path("logs")
    if not logs_dir.exists():
        return []
    entries: list[dict[str, Any]] = []
    for log_file in sorted(logs_dir.glob("run_*.log"), reverse=True)[:10]:
        for line in log_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    entries.sort(key=lambda e: e.get("iso_timestamp", ""), reverse=True)
    return entries[:limit]


@app.get("/api/log_files")
def list_log_files() -> list[dict[str, Any]]:
    logs_dir = Path("logs")
    if not logs_dir.exists():
        return []
    rows = []
    for path in sorted(logs_dir.glob("run_*.log"), reverse=True):
        rows.append({
            "filename": path.name,
            "size_bytes": path.stat().st_size,
            "entry_count": sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()),
        })
    return rows


@app.get("/api/logs/{filename}")
def get_log_file(filename: str, limit: int = Query(100, ge=1, le=1000)) -> list[dict[str, Any]]:
    path = _safe_child(Path("logs"), filename)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Log file not found")
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return entries[-limit:]


@app.get("/api/generate")
def generate_tasks(
    category: str = Query("logic"),
    count: int = Query(5, ge=1, le=settings.cli.count_max),
    min_diff: int = Query(1, ge=1, le=10),
    max_diff: int = Query(10, ge=1, le=10),
    fmt: str = Query("json", pattern="^(json|jsonl|csv|hf)$"),
) -> StreamingResponse:
    if category not in (*VALID_CATEGORIES, "all"):
        raise HTTPException(status_code=422, detail="Invalid category")
    if min_diff > max_diff:
        raise HTTPException(status_code=422, detail="min_diff cannot exceed max_diff")

    async def stream_generation():
        run_ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%S")
        yield json.dumps({"status": "starting", "message": f"Starting {category} generation", "timestamp": run_ts}) + "\n"
        await asyncio.sleep(0.01)
        from axiombench.export.dataset_exporter import DatasetExporter
        from axiombench.export.manifest import ManifestManager
        from axiombench.export.task_folder_exporter import TaskFolderExporter
        from axiombench.logging.structured_logger import StructuredLogger
        from axiombench.main import _build_domain_registry, distribute_count
        from axiombench.orchestrator import run_pipeline
        from axiombench.sandbox.docker_sandbox import SandboxUnavailableError
        from axiombench.scoring.difficulty_scorer import DifficultyScorer

        sandbox = None
        coding_enabled = True
        try:
            from axiombench.sandbox.docker_sandbox import DockerSandbox
            sandbox = DockerSandbox()
            coding_enabled = sandbox.is_available()
        except Exception:
            coding_enabled = False
            sandbox = None
        if category == "coding" and not coding_enabled:
            yield json.dumps({"status": "error", "message": "Docker is unavailable; coding generation skipped."}) + "\n"
            return

        registry = _build_domain_registry(sandbox=sandbox if coding_enabled else None)
        active = list(VALID_CATEGORIES) if category == "all" else [category]
        if not coding_enabled and "coding" in active:
            active.remove("coding")
        counts = distribute_count(count, len(active)) if category == "all" else [count]
        category_counts = dict(zip(active, counts))
        logger = StructuredLogger(run_timestamp=run_ts, log_dir="logs")
        scorer = DifficultyScorer()
        exporter = DatasetExporter(run_timestamp=run_ts, datasets_dir=settings.export.output_dir)
        folder_exporter = TaskFolderExporter(datasets_dir=settings.export.output_dir)
        manifest = ManifestManager(datasets_dir=settings.export.output_dir)
        accepted_total = 0
        rejected_total = 0
        outputs: list[str] = []
        folders: list[str] = []

        for cat, target in category_counts.items():
            gen, sol, ver = registry[cat]
            accepted: list[Any] = []
            attempts = 0
            max_attempts = target * 50
            yield json.dumps({"status": "running", "message": f"Generating {target} {cat} task(s)"}) + "\n"
            while len(accepted) < target and attempts < max_attempts:
                attempts += 1
                try:
                    task = run_pipeline(gen, sol, ver, scorer, logger, {}, generation_method="dashboard")
                except SandboxUnavailableError:
                    yield json.dumps({"status": "warning", "message": "Docker sandbox unavailable mid-run."}) + "\n"
                    break
                if task is None:
                    rejected_total += 1
                    continue
                if not (min_diff <= task.difficulty <= max_diff):
                    rejected_total += 1
                    continue
                accepted.append(task)
                accepted_total += 1
                folder = folder_exporter.export(task)
                folders.append(str(folder))
                yield json.dumps({"status": "accepted", "task": {
                    "id": task.id, "category": task.category, "difficulty": task.difficulty,
                    "folder": folder.name, "prompt": task.prompt[:240],
                }}) + "\n"
                await asyncio.sleep(0.01)
            if accepted:
                path = exporter.export(accepted, cat, fmt=fmt)
                outputs.append(str(path))
                manifest.upsert(path, cat, len(accepted), run_ts)

        logger.close()
        yield json.dumps({"status": "complete", "accepted": accepted_total, "rejected": rejected_total,
                          "outputs": outputs, "folders": folders}) + "\n"

    return StreamingResponse(stream_generation(), media_type="text/event-stream")


def main() -> None:
    uvicorn.run("axiombench.app:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()