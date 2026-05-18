"""FastAPI-based Web App and Dashboard for AxiomBench."""

from __future__ import annotations

import asyncio
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator, Any
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
import uvicorn

from axiombench.config import settings
from axiombench.schema import Task

app = FastAPI(
    title="AxiomBench Dashboard",
    description="Sleek, locally-hosted web terminal and dashboard for AxiomBench reasoning task generation.",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# CORS — allow all origins for local development
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/status")
def get_status():
    """Retrieve the current sandbox status and configuration defaults."""
    sandbox_available = False
    try:
        from axiombench.sandbox.docker_sandbox import DockerSandbox
        sandbox = DockerSandbox()
        sandbox_available = sandbox.is_available()
    except Exception:
        pass

    return {
        "sandbox_available": sandbox_available,
        "config": {
            "sandbox": settings.sandbox.model_dump(),
            "export": settings.export.model_dump(),
            "cli": settings.cli.model_dump(),
        },
        "cwd": str(Path.cwd()),
    }


@app.get("/api/datasets")
def list_datasets():
    """List all available datasets in the output directory."""
    datasets_dir = Path(settings.export.output_dir)
    if not datasets_dir.exists():
        return []

    datasets = []
    # Walk and look for json, jsonl, csv, hf folders
    for path in datasets_dir.iterdir():
        if path.is_file():
            if path.suffix == ".json":
                # Original json dataset
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    datasets.append({
                        "name": path.name,
                        "format": "json",
                        "category": data.get("metadata", {}).get("category", "unknown"),
                        "task_count": data.get("metadata", {}).get("task_count", 0),
                        "timestamp": data.get("metadata", {}).get("generation_timestamp", ""),
                        "size_bytes": path.stat().st_size,
                    })
                except Exception:
                    pass
            elif path.suffix == ".jsonl":
                # JSONL dataset (count lines)
                try:
                    count = 0
                    first_task = None
                    with open(path, "r", encoding="utf-8") as f:
                        for line in f:
                            if not first_task and line.strip():
                                first_task = json.loads(line)
                            count += 1
                    datasets.append({
                        "name": path.name,
                        "format": "jsonl",
                        "category": first_task.get("category", "unknown") if first_task else "unknown",
                        "task_count": count,
                        "timestamp": path.stem.split("_")[-1] if "_" in path.stem else "",
                        "size_bytes": path.stat().st_size,
                    })
                except Exception:
                    pass
            elif path.suffix == ".csv":
                # CSV dataset (count lines - 1)
                try:
                    count = 0
                    category = "unknown"
                    with open(path, "r", encoding="utf-8") as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            if count == 0:
                                category = row.get("category", "unknown")
                            count += 1
                    datasets.append({
                        "name": path.name,
                        "format": "csv",
                        "category": category,
                        "task_count": count,
                        "timestamp": path.stem.split("_")[-1] if "_" in path.stem else "",
                        "size_bytes": path.stat().st_size,
                    })
                except Exception:
                    pass
        elif path.is_dir() and path.name.startswith("hf_"):
            # HF dataset directory
            jsonl_path = path / "dataset.jsonl"
            if jsonl_path.exists():
                try:
                    count = 0
                    with open(jsonl_path, "r", encoding="utf-8") as f:
                        count = sum(1 for _ in f)
                    datasets.append({
                        "name": path.name,
                        "format": "hf",
                        "category": path.name.split("_")[1] if len(path.name.split("_")) > 1 else "unknown",
                        "task_count": count,
                        "timestamp": path.name.split("_")[-1] if "_" in path.name else "",
                        "size_bytes": jsonl_path.stat().st_size,
                    })
                except Exception:
                    pass

    return sorted(datasets, key=lambda x: x["name"], reverse=True)


@app.get("/api/dataset/{filename}/tasks")
def get_dataset_tasks(
    filename: str,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    search: str | None = None,
    category: str | None = None,
    min_difficulty: int | None = None,
    max_difficulty: int | None = None,
):
    """Retrieve tasks from a specific dataset with pagination, search, and filter options."""
    datasets_dir = Path(settings.export.output_dir)
    file_path = datasets_dir / filename
    tasks: list[dict[str, Any]] = []

    # Handle directory format for HF
    if not file_path.exists() and filename.startswith("hf_"):
        file_path = datasets_dir / filename / "dataset.jsonl"

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Load tasks from respective formats
    try:
        if file_path.suffix == ".json":
            data = json.loads(file_path.read_text(encoding="utf-8"))
            tasks = data.get("tasks", [])
        elif file_path.suffix == ".jsonl":
            with open(file_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        tasks.append(json.loads(line))
        elif file_path.suffix == ".csv":
            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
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
                        }
                    })
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to parse dataset: {exc}")

    # Apply filters
    filtered_tasks = []
    for task in tasks:
        # Category filter
        if category and task.get("category") != category:
            continue
        # Difficulty filter
        diff = task.get("difficulty", 5)
        if min_difficulty is not None and diff < min_difficulty:
            continue
        if max_difficulty is not None and diff > max_difficulty:
            continue
        # Text search filter
        if search:
            search_lower = search.lower()
            prompt_match = search_lower in task.get("prompt", "").lower()
            answer_match = search_lower in str(task.get("golden_response", {}).get("answer", "")).lower()
            id_match = search_lower in task.get("id", "").lower()
            if not (prompt_match or answer_match or id_match):
                continue
        
        filtered_tasks.append(task)

    # Paginate
    total_tasks = len(filtered_tasks)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    paginated_tasks = filtered_tasks[start_idx:end_idx]

    return {
        "tasks": paginated_tasks,
        "total_count": total_tasks,
        "page": page,
        "limit": limit,
        "total_pages": (total_tasks + limit - 1) // limit,
    }


@app.get("/api/stats")
def get_stats():
    """Retrieve global task statistics across all generated datasets."""
    datasets_dir = Path(settings.export.output_dir)
    total_datasets = 0
    total_tasks = 0
    category_counts = {"logic": 0, "math": 0, "coding": 0, "constraint": 0, "graph": 0}
    difficulty_counts = {str(i): 0 for i in range(1, 11)}

    if not datasets_dir.exists():
        return {
            "total_datasets": 0,
            "total_tasks": 0,
            "category_distribution": category_counts,
            "difficulty_distribution": difficulty_counts,
        }

    for path in datasets_dir.iterdir():
        tasks = []
        is_dataset = False
        if path.is_file():
            if path.suffix == ".json":
                is_dataset = True
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    tasks = data.get("tasks", [])
                except Exception:
                    pass
            elif path.suffix == ".jsonl":
                is_dataset = True
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip():
                                tasks.append(json.loads(line))
                except Exception:
                    pass
            elif path.suffix == ".csv":
                is_dataset = True
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            tasks.append({"category": row.get("category"), "difficulty": int(row.get("difficulty", 5))})
                except Exception:
                    pass
        elif path.is_dir() and path.name.startswith("hf_"):
            is_dataset = True
            jsonl_path = path / "dataset.jsonl"
            if jsonl_path.exists():
                try:
                    with open(jsonl_path, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip():
                                tasks.append(json.loads(line))
                except Exception:
                    pass

        if is_dataset:
            total_datasets += 1
            total_tasks += len(tasks)
            for t in tasks:
                cat = t.get("category")
                if cat in category_counts:
                    category_counts[cat] += 1
                diff = str(t.get("difficulty", 5))
                if diff in difficulty_counts:
                    difficulty_counts[diff] += 1

    return {
        "total_datasets": total_datasets,
        "total_tasks": total_tasks,
        "category_distribution": category_counts,
        "difficulty_distribution": difficulty_counts,
    }


@app.get("/api/generate")
def generate_tasks(
    category: str = Query("logic"),
    count: int = Query(5, ge=1, le=100),
    min_diff: int = Query(1, ge=1, le=10),
    max_diff: int = Query(10, ge=1, le=10),
    fmt: str = Query("json"),
):
    """Dynamically generate reasoning tasks and stream stdout and progress in real-time."""
    
    async def stream_generation():
        run_ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%S")
        yield json.dumps({"status": "starting", "message": f"Initialising generation for category '{category}' (count: {count})..."}) + "\n"
        await asyncio.sleep(0.1)

        # Build Domain Registry
        sandbox = None
        coding_enabled = True
        try:
            from axiombench.sandbox.docker_sandbox import DockerSandbox
            sandbox = DockerSandbox()
            if not sandbox.is_available():
                coding_enabled = False
                sandbox = None
                if category == "coding":
                    yield json.dumps({"status": "error", "message": "Docker is not available, cannot generate coding tasks."}) + "\n"
                    return
        except Exception as exc:
            coding_enabled = False
            sandbox = None
            if category == "coding":
                yield json.dumps({"status": "error", "message": f"Docker initialization failed: {exc}"}) + "\n"
                return

        from axiombench.main import _build_domain_registry, distribute_count
        registry = _build_domain_registry(sandbox=sandbox if coding_enabled else None)

        active_categories = [category]
        if category == "all":
            active_categories = ["logic", "math", "coding", "constraint", "graph"]
            if not coding_enabled:
                active_categories.remove("coding")
            counts = distribute_count(count, len(active_categories))
            category_counts = dict(zip(active_categories, counts))
        else:
            category_counts = {category: count}

        from axiombench.scoring.difficulty_scorer import DifficultyScorer
        from axiombench.export.dataset_exporter import DatasetExporter
        from axiombench.export.manifest import ManifestManager
        from axiombench.orchestrator import run_pipeline
        from axiombench.logging.structured_logger import StructuredLogger
        from axiombench.sandbox.docker_sandbox import SandboxUnavailableError

        logger = StructuredLogger(run_timestamp=run_ts, log_dir=str(Path("logs")))
        scorer = DifficultyScorer()
        exporter = DatasetExporter(run_timestamp=run_ts, datasets_dir=settings.export.output_dir)
        manifest = ManifestManager(datasets_dir=settings.export.output_dir)

        accepted_tasks = []
        rejection_reasons = {}
        output_paths = []

        yield json.dumps({"status": "running", "message": "Starting main generation pipeline..."}) + "\n"
        await asyncio.sleep(0.1)

        for cat, item_count in category_counts.items():
            if cat not in registry:
                continue

            yield json.dumps({"status": "running", "message": f"Generating {item_count} tasks for category '{cat}'..."}) + "\n"
            await asyncio.sleep(0.05)

            gen, sol, ver = registry[cat]
            generated_for_category = []

            for i in range(item_count):
                try:
                    task = run_pipeline(
                        generator=gen,
                        solver=sol,
                        verifier=ver,
                        scorer=scorer,
                        logger=logger,
                        params={},
                        generation_method="standard",
                    )
                except SandboxUnavailableError as exc:
                    yield json.dumps({"status": "warning", "message": "Docker sandbox became unavailable mid-run."}) + "\n"
                    if "coding" in registry:
                        del registry["coding"]
                    break
                except Exception as exc:
                    rejection_reasons["unhandled_exception"] = rejection_reasons.get("unhandled_exception", 0) + 1
                    yield json.dumps({"status": "rejected", "message": f"Task generation threw exception: {exc}"}) + "\n"
                    await asyncio.sleep(0.02)
                    continue

                if task is None:
                    rejection_reasons["pipeline_failure"] = rejection_reasons.get("pipeline_failure", 0) + 1
                    yield json.dumps({"status": "rejected", "message": "Task rejected (solver/verifier mismatch or timeout)."}) + "\n"
                    await asyncio.sleep(0.02)
                    continue

                # Filter by difficulty
                if not (min_diff <= task.difficulty <= max_diff):
                    rejection_reasons["difficulty_filter"] = rejection_reasons.get("difficulty_filter", 0) + 1
                    yield json.dumps({"status": "rejected", "message": f"Task rejected by difficulty filter ({task.difficulty} not in [{min_diff}, {max_diff}])."}) + "\n"
                    await asyncio.sleep(0.02)
                    continue

                accepted_tasks.append(task)
                generated_for_category.append(task)

                yield json.dumps({
                    "status": "accepted",
                    "task": {
                        "id": task.id,
                        "category": task.category,
                        "difficulty": task.difficulty,
                        "prompt": task.prompt[:150] + "..." if len(task.prompt) > 150 else task.prompt,
                        "answer": str(task.golden_response.answer),
                    }
                }) + "\n"
                await asyncio.sleep(0.05)

            if generated_for_category:
                try:
                    file_path = exporter.export(generated_for_category, cat, fmt=fmt)
                    output_paths.append(file_path)
                    manifest.upsert(
                        file_path=file_path,
                        category=cat,
                        task_count=len(generated_for_category),
                        generation_timestamp=run_ts,
                    )
                except Exception as exc:
                    yield json.dumps({"status": "error", "message": f"Export failed: {exc}"}) + "\n"

        logger.close()
        
        total_accepted = len(accepted_tasks)
        total_rejected = sum(rejection_reasons.values())
        reasons_str = ", ".join(f"{r}: {n}" for r, n in rejection_reasons.items()) if rejection_reasons else "none"

        yield json.dumps({
            "status": "complete",
            "accepted": total_accepted,
            "rejected": total_rejected,
            "reasons": reasons_str,
            "outputs": output_paths,
        }) + "\n"

    return StreamingResponse(stream_generation(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# Logs endpoint
# ---------------------------------------------------------------------------

@app.get("/api/logs")
def list_logs(limit: int = Query(50, ge=1, le=500)):
    """Return the most recent log entries across all run log files."""
    logs_dir = Path("logs")
    if not logs_dir.exists():
        return []

    all_entries: list[dict] = []
    for log_file in sorted(logs_dir.glob("run_*.log"), reverse=True)[:10]:
        try:
            for line in log_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    try:
                        all_entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        except Exception:
            pass

    # Sort by iso_timestamp descending, return most recent `limit` entries
    all_entries.sort(key=lambda e: e.get("iso_timestamp", ""), reverse=True)
    return all_entries[:limit]


@app.get("/api/logs/{filename}")
def get_log_file(filename: str, limit: int = Query(100, ge=1, le=1000)):
    """Return entries from a specific log file."""
    logs_dir = Path("logs")
    log_path = logs_dir / filename

    # Prevent path traversal
    if not log_path.resolve().is_relative_to(logs_dir.resolve()):
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not log_path.exists():
        raise HTTPException(status_code=404, detail="Log file not found")

    entries: list[dict] = []
    try:
        for line in log_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read log: {exc}")

    return entries[-limit:]


@app.get("/api/log_files")
def list_log_files():
    """List all available log files."""
    logs_dir = Path("logs")
    if not logs_dir.exists():
        return []

    files = []
    for log_file in sorted(logs_dir.glob("run_*.log"), reverse=True):
        try:
            size = log_file.stat().st_size
            line_count = sum(1 for _ in log_file.open(encoding="utf-8") if _.strip())
            files.append({
                "filename": log_file.name,
                "size_bytes": size,
                "entry_count": line_count,
            })
        except Exception:
            pass
    return files


# ---------------------------------------------------------------------------
# Dataset download endpoint
# ---------------------------------------------------------------------------

@app.get("/api/dataset/{filename}/download")
def download_dataset(filename: str):
    """Download a dataset file directly."""
    datasets_dir = Path(settings.export.output_dir)

    # Handle HF directory format
    if filename.startswith("hf_"):
        hf_dir = datasets_dir / filename
        if hf_dir.is_dir():
            jsonl_path = hf_dir / "dataset.jsonl"
            if jsonl_path.exists():
                return FileResponse(
                    path=str(jsonl_path),
                    media_type="application/x-ndjson",
                    filename=f"{filename}_dataset.jsonl",
                )
        raise HTTPException(status_code=404, detail="HF dataset not found")

    file_path = datasets_dir / filename

    # Prevent path traversal
    try:
        file_path.resolve().relative_to(datasets_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Dataset file not found")

    suffix = file_path.suffix.lower()
    media_types = {
        ".json": "application/json",
        ".jsonl": "application/x-ndjson",
        ".csv": "text/csv",
    }
    media_type = media_types.get(suffix, "application/octet-stream")

    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=filename,
    )


# ---------------------------------------------------------------------------
# UI Delivery
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def get_dashboard():
    """Serve the single-page glassmorphic UI dashboard."""
    return DASHBOARD_HTML


# ---------------------------------------------------------------------------
# Premium Glassmorphic Dashboard UI Code
# ---------------------------------------------------------------------------

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AxiomBench — Benchmarking Dashboard</title>
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    <!-- TailwindCSS CDN (Premium dark template styling support) -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Chart.js CDN -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Outfit', 'sans-serif'],
                        mono: ['JetBrains Mono', 'monospace'],
                    }
                }
            }
        }
    </script>
    <style>
        /* Glassmorphism custom backdrops */
        .glass-panel {
            background: rgba(17, 12, 28, 0.65);
            backdrop-filter: blur(16px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
        }
        .glass-card {
            background: rgba(255, 255, 255, 0.02);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.05);
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }
        .glass-card:hover {
            border-color: rgba(139, 92, 246, 0.4);
            background: rgba(255, 255, 255, 0.04);
            transform: translateY(-2px);
        }
        /* Custom scrollbar */
        ::-webkit-scrollbar {
            width: 6px;
            height: 6px;
        }
        ::-webkit-scrollbar-track {
            background: rgba(0, 0, 0, 0.1);
        }
        ::-webkit-scrollbar-thumb {
            background: rgba(255, 255, 255, 0.15);
            border-radius: 3px;
        }
        ::-webkit-scrollbar-thumb:hover {
            background: rgba(139, 92, 246, 0.5);
        }
        /* Glowing effects */
        .glow-purple {
            box-shadow: 0 0 40px -10px rgba(139, 92, 246, 0.3);
        }
        .glow-green {
            box-shadow: 0 0 40px -10px rgba(16, 185, 129, 0.3);
        }
    </style>
</head>
<body class="bg-[#0b0714] text-gray-100 min-h-screen flex flex-col antialiased selection:bg-purple-500 selection:text-white overflow-x-hidden">

    <!-- Glowing Background Orbs -->
    <div class="fixed top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-purple-900/10 blur-[120px] pointer-events-none z-0"></div>
    <div class="fixed bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-900/10 blur-[120px] pointer-events-none z-0"></div>

    <!-- Header Navigation -->
    <header class="glass-panel sticky top-0 z-50 w-full px-6 py-4 flex items-center justify-between border-b border-white/5">
        <div class="flex items-center space-x-3">
            <!-- Logo Icon -->
            <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-purple-600 to-indigo-600 flex items-center justify-center font-extrabold text-white text-xl shadow-lg shadow-purple-500/20">
                A
            </div>
            <div>
                <h1 class="text-xl font-bold tracking-tight bg-gradient-to-r from-white via-gray-200 to-purple-400 bg-clip-text text-transparent">AxiomBench</h1>
                <p class="text-xs text-purple-400/80 font-mono tracking-wider">GENERATION RUNNER</p>
            </div>
        </div>

        <nav class="hidden md:flex items-center space-x-6">
            <button onclick="switchTab('dashboard')" class="text-sm font-semibold text-gray-200 hover:text-purple-400 transition-colors py-1 border-b-2 border-transparent" id="nav-dashboard">Dashboard</button>
            <button onclick="switchTab('explorer')" class="text-sm font-semibold text-gray-400 hover:text-purple-400 transition-colors py-1 border-b-2 border-transparent" id="nav-explorer">Dataset Explorer</button>
        </nav>

        <div class="flex items-center space-x-3">
            <div class="flex items-center space-x-2 bg-black/40 px-3 py-1.5 rounded-full border border-white/5">
                <span id="sandbox-indicator" class="w-2.5 h-2.5 rounded-full bg-red-500 animate-pulse"></span>
                <span id="sandbox-label" class="text-xs font-mono text-gray-400">Docker Checking...</span>
            </div>
        </div>
    </header>

    <!-- Main Workspace Container -->
    <main class="flex-1 w-full max-w-7xl mx-auto px-6 py-8 z-10 relative">

        <!-- TAB: DASHBOARD -->
        <div id="tab-dashboard" class="space-y-8">
            <!-- Analytics Cards -->
            <div class="grid grid-cols-1 md:grid-cols-4 gap-6">
                <div class="glass-panel p-6 rounded-2xl glow-purple relative overflow-hidden flex flex-col justify-between h-36">
                    <div class="text-sm font-mono text-purple-400 uppercase tracking-wider">Total Datasets</div>
                    <div class="text-4xl font-extrabold text-white" id="stat-datasets">0</div>
                    <div class="text-xs text-gray-400">Stored inside export directory</div>
                </div>
                <div class="glass-panel p-6 rounded-2xl glow-green relative overflow-hidden flex flex-col justify-between h-36">
                    <div class="text-sm font-mono text-emerald-400 uppercase tracking-wider">Generated Tasks</div>
                    <div class="text-4xl font-extrabold text-white" id="stat-tasks">0</div>
                    <div class="text-xs text-gray-400">Verified golden responses</div>
                </div>
                <div class="glass-panel p-6 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36 border-white/5">
                    <div class="text-sm font-mono text-indigo-400 uppercase tracking-wider">Sandbox Limit</div>
                    <div class="text-2xl font-bold text-white" id="stat-limit">10s / 128MB</div>
                    <div class="text-xs text-gray-400 font-mono" id="stat-sandbox-status">Checking availability...</div>
                </div>
                <div class="glass-panel p-6 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36 border-white/5">
                    <div class="text-sm font-mono text-amber-400 uppercase tracking-wider">Engine Location</div>
                    <div class="text-sm font-semibold truncate text-white" id="stat-cwd">C:\\...</div>
                    <div class="text-xs text-gray-400">Local benchmark host server</div>
                </div>
            </div>

            <!-- Workspace Action Row -->
            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
                <!-- Task Generator Configuration Panel -->
                <div class="glass-panel p-6 rounded-2xl h-fit space-y-6">
                    <div>
                        <h2 class="text-lg font-bold text-white flex items-center space-x-2">
                            <span>⚡ Task Generator Setup</span>
                        </h2>
                        <p class="text-xs text-gray-400">Configure parameters for the next synthetic benchmark run.</p>
                    </div>

                    <div class="space-y-4">
                        <!-- Category Choice -->
                        <div>
                            <label class="block text-xs font-semibold uppercase text-gray-400 mb-2">Task Category</label>
                            <select id="gen-category" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-purple-500 transition-colors">
                                <option value="logic">Logic Reasoning (Permutations/Puzzles)</option>
                                <option value="math">Mathematics (SymPy Algebraic Equations)</option>
                                <option value="coding">Coding (Isolated Python Code Tracing)</option>
                                <option value="constraint">Constraint Optimization (Google OR-Tools)</option>
                                <option value="graph">Graph Reasoning (NetworkX Traversals)</option>
                                <option value="all">All domains combined (Distributed counts)</option>
                            </select>
                        </div>

                        <!-- Count Selection -->
                        <div>
                            <label class="block text-xs font-semibold uppercase text-gray-400 mb-2">Generation Count</label>
                            <input type="number" id="gen-count" value="10" min="1" max="100" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-purple-500 transition-colors font-mono">
                        </div>

                        <!-- Difficulty Boundaries -->
                        <div class="grid grid-cols-2 gap-4">
                            <div>
                                <label class="block text-xs font-semibold uppercase text-gray-400 mb-2">Min Difficulty</label>
                                <input type="number" id="gen-min-diff" value="1" min="1" max="10" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-purple-500 transition-colors font-mono">
                            </div>
                            <div>
                                <label class="block text-xs font-semibold uppercase text-gray-400 mb-2">Max Difficulty</label>
                                <input type="number" id="gen-max-diff" value="10" min="1" max="10" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-purple-500 transition-colors font-mono">
                            </div>
                        </div>

                        <!-- Export Format Choice -->
                        <div>
                            <label class="block text-xs font-semibold uppercase text-gray-400 mb-2">Export Format</label>
                            <select id="gen-format" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-purple-500 transition-colors font-mono">
                                <option value="json">Standard JSON dataset (metadata wrap)</option>
                                <option value="jsonl">JSON Lines (.jsonl ideal for LLM fine-tuning)</option>
                                <option value="csv">Standard CSV tabular format (.csv sheets)</option>
                                <option value="hf">Hugging Face Dataset (Folder + YAML README)</option>
                            </select>
                        </div>

                        <!-- Start Button -->
                        <button onclick="startGeneration()" id="btn-generate" class="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-bold py-3 rounded-xl transition-all shadow-lg shadow-purple-500/20 active:scale-95 flex items-center justify-center space-x-2">
                            <span>🚀 Launch Pipeline</span>
                        </button>
                    </div>
                </div>

                <!-- Execution Terminal Stream & Progress Log -->
                <div class="glass-panel p-6 rounded-2xl lg:col-span-2 flex flex-col h-[520px] overflow-hidden space-y-4">
                    <div class="flex items-center justify-between border-b border-white/5 pb-3">
                        <div>
                            <h2 class="text-lg font-bold text-white flex items-center space-x-2">
                                <span class="w-2 h-2 rounded-full bg-purple-500 animate-pulse"></span>
                                <span>📟 Live Pipeline Monitor</span>
                            </h2>
                            <p class="text-xs text-gray-400">Monitor generator step execution, accepted tasks, and verification runs.</p>
                        </div>
                        <button onclick="clearTerminal()" class="text-xs font-mono text-gray-400 hover:text-purple-400 transition-colors px-2 py-1 rounded bg-white/5 hover:bg-white/10">Clear Terminal</button>
                    </div>

                    <!-- Terminal log body -->
                    <div id="terminal-screen" class="flex-1 bg-black/70 rounded-xl p-4 font-mono text-xs overflow-y-auto space-y-2 text-gray-300 border border-white/5 selection:bg-purple-900">
                        <span class="text-purple-400">AxiomBench shell initialized. Awaiting pipeline trigger...</span>
                    </div>

                    <!-- ProgressBar Indicator -->
                    <div id="progress-bar-container" class="hidden w-full bg-white/5 h-2 rounded-full overflow-hidden">
                        <div id="progress-bar-fill" class="bg-gradient-to-r from-purple-500 to-indigo-500 h-full w-0 transition-all duration-300"></div>
                    </div>
                </div>
            </div>

            <!-- Statistical Visualizations & Datasets Table -->
            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
                <!-- Distribution Visualization charts -->
                <div class="glass-panel p-6 rounded-2xl flex flex-col items-center justify-center min-h-[360px] space-y-4">
                    <h3 class="text-sm font-semibold font-mono text-gray-400 uppercase tracking-wider w-full text-left">Category Distribution</h3>
                    <div class="relative w-full max-w-[240px] flex-1">
                        <canvas id="categoryChart"></canvas>
                    </div>
                </div>

                <!-- Generated Datasets Table -->
                <div class="glass-panel p-6 rounded-2xl lg:col-span-2 flex flex-col min-h-[360px]">
                    <h3 class="text-sm font-semibold font-mono text-gray-400 uppercase tracking-wider mb-4">Exported Datasets</h3>
                    <div class="flex-1 overflow-y-auto max-h-[300px]">
                        <table class="w-full text-left border-collapse">
                            <thead>
                                <tr class="border-b border-white/5 text-xs text-purple-400 uppercase font-mono tracking-wider">
                                    <th class="py-2.5 px-3">Dataset Name</th>
                                    <th class="py-2.5 px-3">Format</th>
                                    <th class="py-2.5 px-3">Category</th>
                                    <th class="py-2.5 px-3">Tasks</th>
                                    <th class="py-2.5 px-3">Size</th>
                                    <th class="py-2.5 px-3 text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody id="datasets-table-body" class="text-sm text-gray-300">
                                <!-- Dynamic rows -->
                                <tr>
                                    <td colspan="6" class="text-center py-8 text-gray-500">Loading datasets...</td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>

        <!-- TAB: EXPLORER -->
        <div id="tab-explorer" class="glass-panel p-6 rounded-2xl space-y-6 hidden">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-white/5 pb-4">
                <div>
                    <h2 class="text-xl font-bold text-white">🔍 Dataset Task Explorer</h2>
                    <p class="text-xs text-gray-400">Search, paginate, and deep-dive inspect tasks and generated golden reasoning paths.</p>
                </div>
                <!-- Selection of active dataset -->
                <div class="flex items-center space-x-3">
                    <label class="text-xs text-gray-400 uppercase font-mono">Select Dataset:</label>
                    <select id="explorer-dataset-select" onchange="loadExplorerTasks(1)" class="bg-black/50 border border-white/10 rounded-xl px-4 py-2 text-sm focus:outline-none focus:border-purple-500 font-mono text-purple-400">
                        <!-- Loaded dynamically -->
                    </select>
                </div>
            </div>

            <!-- Query Filters Bar -->
            <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                <input type="text" id="explorer-search" placeholder="Search tasks, prompts or answers..." oninput="loadExplorerTasks(1)" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2 text-sm focus:outline-none focus:border-purple-500 transition-colors">
                
                <select id="explorer-category" onchange="loadExplorerTasks(1)" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2 text-sm focus:outline-none focus:border-purple-500">
                    <option value="">All Categories</option>
                    <option value="logic">Logic</option>
                    <option value="math">Mathematics</option>
                    <option value="coding">Coding</option>
                    <option value="constraint">Constraint</option>
                    <option value="graph">Graph</option>
                </select>

                <div class="grid grid-cols-2 gap-2">
                    <input type="number" id="explorer-min-diff" placeholder="Min Diff" min="1" max="10" oninput="loadExplorerTasks(1)" class="bg-black/50 border border-white/10 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-500 text-center font-mono">
                    <input type="number" id="explorer-max-diff" placeholder="Max Diff" min="1" max="10" oninput="loadExplorerTasks(1)" class="bg-black/50 border border-white/10 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-500 text-center font-mono">
                </div>

                <div class="flex items-center justify-end space-x-2 text-xs font-mono text-gray-400" id="explorer-totals-display">
                    Displaying 0 tasks
                </div>
            </div>

            <!-- Interactive Task Inspector Rows -->
            <div id="explorer-tasks-container" class="space-y-6">
                <!-- Loaded dynamically -->
                <div class="text-center py-12 text-gray-500">Please select a dataset to explore.</div>
            </div>

            <!-- Pagination Bar -->
            <div class="flex items-center justify-between border-t border-white/5 pt-4">
                <button onclick="changeExplorerPage(-1)" id="btn-page-prev" class="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/5 text-sm font-semibold transition-colors disabled:opacity-50" disabled>Previous</button>
                <span id="explorer-page-label" class="text-sm font-mono text-gray-400">Page 1 of 1</span>
                <button onclick="changeExplorerPage(1)" id="btn-page-next" class="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/5 text-sm font-semibold transition-colors disabled:opacity-50" disabled>Next</button>
            </div>
        </div>

    </main>

    <!-- Footer block -->
    <footer class="w-full text-center py-6 border-t border-white/5 mt-auto">
        <p class="text-xs text-gray-500 font-mono">&copy; 2026 AxiomBench. DeepMind Pair-programmed and Verified. All tasks solver-backed.</p>
    </footer>

    <!-- Dashboard Operations logic script -->
    <script>
        let currentTab = 'dashboard';
        let categoryChart = null;
        let explorerActivePage = 1;
        let explorerTotalPages = 1;

        // On Load initialization
        window.addEventListener('DOMContentLoaded', () => {
            fetchStatus();
            fetchStats();
            fetchDatasets();
            initCharts();
        });

        // Tab Switching Mechanism
        function switchTab(tabId) {
            currentTab = tabId;
            const tabs = ['dashboard', 'explorer'];
            tabs.forEach(t => {
                document.getElementById(`tab-${t}`).classList.add('hidden');
                document.getElementById(`nav-${t}`).classList.remove('text-purple-400', 'border-purple-500');
                document.getElementById(`nav-${t}`).classList.add('text-gray-400');
            });
            document.getElementById(`tab-${tabId}`).classList.remove('hidden');
            document.getElementById(`nav-${tabId}`).classList.add('text-purple-400', 'border-purple-500');
            document.getElementById(`nav-${tabId}`).classList.remove('text-gray-400');

            if (tabId === 'explorer') {
                populateExplorerDatasetDropdown();
            }
        }

        // Fetch engine details
        function fetchStatus() {
            fetch('/api/status')
                .then(r => r.json())
                .then(data => {
                    // Update indicator
                    const ind = document.getElementById('sandbox-indicator');
                    const lbl = document.getElementById('sandbox-label');
                    const statSandbox = document.getElementById('stat-sandbox-status');

                    if (data.sandbox_available) {
                        ind.classList.remove('bg-red-500');
                        ind.classList.add('bg-emerald-500');
                        lbl.innerText = "Docker Enabled";
                        lbl.classList.remove('text-gray-400');
                        lbl.classList.add('text-emerald-400');
                        statSandbox.innerText = "Docker Sandbox ready";
                        statSandbox.classList.add('text-emerald-400');
                    } else {
                        ind.classList.add('bg-red-500');
                        ind.classList.remove('bg-emerald-500');
                        lbl.innerText = "Docker Disabled";
                        statSandbox.innerText = "Docker Sandbox missing";
                        statSandbox.classList.add('text-red-400');
                    }

                    // Sandbox limit display
                    document.getElementById('stat-limit').innerText = `${data.config.sandbox.cpu_limit_seconds}s / ${data.config.sandbox.memory_limit_mb}MB`;
                    document.getElementById('stat-cwd').innerText = data.cwd;
                    document.getElementById('stat-cwd').title = data.cwd;
                });
        }

        // Fetch statistics summary
        function fetchStats() {
            fetch('/api/stats')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('stat-datasets').innerText = data.total_datasets;
                    document.getElementById('stat-tasks').innerText = data.total_tasks;
                    updateCharts(data.category_distribution);
                });
        }

        // Fetch datasets
        function fetchDatasets() {
            fetch('/api/datasets')
                .then(r => r.json())
                .then(data => {
                    const tbody = document.getElementById('datasets-table-body');
                    tbody.innerHTML = '';

                    if (data.length === 0) {
                        tbody.innerHTML = '<tr><td colspan="6" class="text-center py-8 text-gray-500">No generated datasets found. Run pipeline!</td></tr>';
                        return;
                    }

                    data.forEach(d => {
                        const tr = document.createElement('tr');
                        tr.className = "border-b border-white/5 hover:bg-white/5 transition-colors";
                        
                        const sizeKB = (d.size_bytes / 1024).toFixed(1);
                        
                        tr.innerHTML = `
                            <td class="py-3 px-3 font-semibold truncate max-w-[200px]" title="${d.name}">${d.name}</td>
                            <td class="py-3 px-3 font-mono text-xs"><span class="px-2 py-0.5 rounded bg-purple-500/10 text-purple-400">${d.format.toUpperCase()}</span></td>
                            <td class="py-3 px-3 capitalize">${d.category}</td>
                            <td class="py-3 px-3 font-mono font-bold">${d.task_count}</td>
                            <td class="py-3 px-3 font-mono text-xs text-gray-400">${sizeKB} KB</td>
                            <td class="py-3 px-3 text-right">
                                <button onclick="exploreDatasetDirectly('${d.name}')" class="text-xs font-semibold text-purple-400 hover:text-purple-300 transition-colors px-2 py-1 rounded hover:bg-white/5">Inspect</button>
                            </td>
                        `;
                        tbody.appendChild(tr);
                    });
                });
        }

        // Populates dropdown in explorer
        function populateExplorerDatasetDropdown(selectValue = null) {
            fetch('/api/datasets')
                .then(r => r.json())
                .then(data => {
                    const dropdown = document.getElementById('explorer-dataset-select');
                    dropdown.innerHTML = '';
                    if (data.length === 0) {
                        dropdown.innerHTML = '<option value="">None Available</option>';
                        return;
                    }

                    data.forEach(d => {
                        const opt = document.createElement('option');
                        opt.value = d.name;
                        opt.innerText = `${d.name} (${d.task_count} tasks)`;
                        dropdown.appendChild(opt);
                    });

                    if (selectValue) {
                        dropdown.value = selectValue;
                    }
                    
                    loadExplorerTasks(1);
                });
        }

        function exploreDatasetDirectly(datasetName) {
            switchTab('explorer');
            setTimeout(() => {
                populateExplorerDatasetDropdown(datasetName);
            }, 100);
        }

        // Init Chart visualizations
        function initCharts() {
            const ctx = document.getElementById('categoryChart').getContext('2d');
            categoryChart = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: ['Logic', 'Math', 'Coding', 'Constraint', 'Graph'],
                    datasets: [{
                        data: [0, 0, 0, 0, 0],
                        backgroundColor: [
                            'rgba(139, 92, 246, 0.75)',
                            'rgba(16, 185, 129, 0.75)',
                            'rgba(59, 130, 246, 0.75)',
                            'rgba(245, 158, 11, 0.75)',
                            'rgba(236, 72, 153, 0.75)'
                        ],
                        borderColor: 'rgba(255, 255, 255, 0.1)',
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            display: true,
                            position: 'bottom',
                            labels: {
                                color: '#9ca3af',
                                font: {
                                    family: 'Outfit',
                                    size: 11
                                }
                            }
                        }
                    }
                }
            });
        }

        // Update charts with stats counts
        function updateCharts(catStats) {
            if (!categoryChart) return;
            const order = ['logic', 'math', 'coding', 'constraint', 'graph'];
            const data = order.map(o => catStats[o] || 0);
            categoryChart.data.datasets[0].data = data;
            categoryChart.update();
        }

        // Terminal commands
        function clearTerminal() {
            document.getElementById('terminal-screen').innerHTML = '';
        }

        function logToTerminal(message, type = 'info') {
            const screen = document.getElementById('terminal-screen');
            const colorMap = {
                info: 'text-gray-300',
                success: 'text-emerald-400 font-bold',
                warning: 'text-amber-400',
                error: 'text-red-400 font-bold',
                detail: 'text-purple-400'
            };

            const span = document.createElement('div');
            span.className = `${colorMap[type]} border-l-2 border-white/5 pl-2 py-0.5 leading-relaxed`;
            span.innerText = `[${new Date().toLocaleTimeString()}] ${message}`;
            screen.appendChild(span);
            screen.scrollTop = screen.scrollHeight;
        }

        // Stream Pipeline execution progress
        async function startGeneration() {
            const category = document.getElementById('gen-category').value;
            const count = document.getElementById('gen-count').value;
            const minDiff = document.getElementById('gen-min-diff').value;
            const maxDiff = document.getElementById('gen-max-diff').value;
            const format = document.getElementById('gen-format').value;

            // UI Disable state
            const btn = document.getElementById('btn-generate');
            btn.disabled = true;
            btn.innerHTML = '<span>⏳ Generating Tasks...</span>';
            
            // Progress Bar setup
            const progressBar = document.getElementById('progress-bar-container');
            const progressFill = document.getElementById('progress-bar-fill');
            progressBar.classList.remove('hidden');
            progressFill.style.width = '5%';

            logToTerminal(`Streaming pipeline request sent (Domain: ${category.toUpperCase()}, Count: ${count}, Format: ${format})`, 'detail');

            try {
                const response = await fetch(`/api/generate?category=${category}&count=${count}&min_diff=${minDiff}&max_diff=${maxDiff}&fmt=${format}`);
                if (!response.body) {
                    throw new Error("Streaming unavailable.");
                }

                const reader = response.body.getReader();
                const decoder = new TextDecoder("utf-8");
                let buffer = "";
                let acceptedCount = 0;

                while (true) {
                    const { done, value } = await readChunkWithTimeout(reader);
                    if (done) break;

                    buffer += decoder.decode(value, { stream: true });
                    const lines = buffer.split("\n");
                    buffer = lines.pop(); // keep remainder

                    for (const line of lines) {
                        if (!line.trim()) continue;
                        try {
                            const event = JSON.parse(line);
                            
                            if (event.status === 'starting') {
                                logToTerminal(event.message, 'info');
                            } else if (event.status === 'running') {
                                logToTerminal(event.message, 'detail');
                            } else if (event.status === 'accepted') {
                                acceptedCount++;
                                const progressPercentage = Math.min(100, Math.round((acceptedCount / count) * 95) + 5);
                                progressFill.style.width = `${progressPercentage}%`;
                                
                                logToTerminal(`[ACCEPTED] task_id=${event.task.id} category=${event.task.category} difficulty=${event.task.difficulty} answer=${event.task.answer}`, 'success');
                            } else if (event.status === 'rejected') {
                                logToTerminal(event.message, 'warning');
                            } else if (event.status === 'warning') {
                                logToTerminal(event.message, 'warning');
                            } else if (event.status === 'error') {
                                logToTerminal(event.message, 'error');
                            } else if (event.status === 'complete') {
                                progressFill.style.width = '100%';
                                logToTerminal(`Generation Complete! Accepted: ${event.accepted}, Rejected: ${event.rejected}. Export target: ${event.outputs.join(', ')}`, 'success');
                            }
                        } catch (e) {
                            // Parse error fallback
                            logToTerminal(line, 'info');
                        }
                    }
                }
            } catch (err) {
                logToTerminal(`Pipeline runner failure: ${err.message}`, 'error');
            } finally {
                // Restore button
                btn.disabled = false;
                btn.innerHTML = '<span>🚀 Launch Pipeline</span>';
                setTimeout(() => {
                    progressBar.classList.add('hidden');
                    progressFill.style.width = '0%';
                }, 3000);
                
                // Refresh statistics & tables
                fetchStatus();
                fetchStats();
                fetchDatasets();
            }
        }

        // Add small chunk timeout to prevent browser UI freeze
        function readChunkWithTimeout(reader) {
            return Promise.race([
                reader.read(),
                new Promise((_, reject) => setTimeout(() => reject(new Error("Timeout reading event stream chunk.")), 25000))
            ]);
        }

        // Explorer tasks retriever
        function loadExplorerTasks(page) {
            const dropdown = document.getElementById('explorer-dataset-select');
            const datasetName = dropdown.value;
            if (!datasetName) {
                document.getElementById('explorer-tasks-container').innerHTML = '<div class="text-center py-12 text-gray-500">No active datasets generated. Launch pipelines on the dashboard.</div>';
                return;
            }

            const search = document.getElementById('explorer-search').value;
            const category = document.getElementById('explorer-category').value;
            const minDiff = document.getElementById('explorer-min-diff').value;
            const maxDiff = document.getElementById('explorer-max-diff').value;

            let url = `/api/dataset/${datasetName}/tasks?page=${page}&limit=10`;
            if (search) url += `&search=${encodeURIComponent(search)}`;
            if (category) url += `&category=${category}`;
            if (minDiff) url += `&min_difficulty=${minDiff}`;
            if (maxDiff) url += `&max_difficulty=${maxDiff}`;

            fetch(url)
                .then(r => r.json())
                .then(data => {
                    explorerActivePage = data.page;
                    explorerTotalPages = data.total_pages;

                    // Update Labels
                    document.getElementById('explorer-totals-display').innerText = `Total items matching: ${data.total_count}`;
                    document.getElementById('explorer-page-label').innerText = `Page ${data.page} of ${Math.max(1, data.total_pages)}`;
                    
                    // Buttons
                    document.getElementById('btn-page-prev').disabled = data.page <= 1;
                    document.getElementById('btn-page-next').disabled = data.page >= data.total_pages;

                    const container = document.getElementById('explorer-tasks-container');
                    container.innerHTML = '';

                    if (data.tasks.length === 0) {
                        container.innerHTML = '<div class="text-center py-12 text-gray-500">No tasks matched your query filter bounds.</div>';
                        return;
                    }

                    data.tasks.forEach(t => {
                        const card = document.createElement('div');
                        card.className = "glass-panel p-6 rounded-2xl relative overflow-hidden flex flex-col space-y-4 hover:border-purple-500/20 transition-all";
                        
                        // Reasoning array list mapping
                        const reasoningList = t.golden_response.reasoning.map(r => `<li class="border-l-2 border-purple-500/30 pl-3 py-1 text-gray-300 font-sans">${r}</li>`).join('');

                        card.innerHTML = `
                            <!-- Card Header Info -->
                            <div class="flex items-center justify-between border-b border-white/5 pb-3">
                                <div class="flex items-center space-x-3">
                                    <span class="px-2 py-0.5 rounded bg-purple-500/15 text-purple-400 font-mono text-xs font-bold uppercase">${t.category}</span>
                                    <span class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-400 font-mono text-xs font-bold">Diff: ${t.difficulty}</span>
                                </div>
                                <span class="text-xs font-mono text-gray-500 truncate max-w-[200px]" title="ID: ${t.id}">ID: ${t.id}</span>
                            </div>

                            <!-- Prompt Box -->
                            <div>
                                <h4 class="text-xs uppercase font-mono text-gray-400 mb-1.5 font-bold">Task Prompt</h4>
                                <div class="bg-black/30 rounded-xl p-4 font-mono text-sm leading-relaxed border border-white/5 select-all whitespace-pre-wrap">${escapeHTML(t.prompt)}</div>
                            </div>

                            <!-- Golden Reasoning & Answer block -->
                            <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
                                <!-- Golden Reasoning steps -->
                                <div class="md:col-span-2">
                                    <h4 class="text-xs uppercase font-mono text-gray-400 mb-1.5 font-bold">Golden Reasoning Steps</h4>
                                    <ul class="space-y-1.5 text-sm list-none pl-0">
                                        ${reasoningList}
                                    </ul>
                                </div>
                                <!-- Answer Box -->
                                <div class="flex flex-col justify-end bg-purple-500/5 border border-purple-500/10 rounded-xl p-4">
                                    <h4 class="text-xs uppercase font-mono text-purple-400 mb-1 font-bold">Golden Answer</h4>
                                    <div class="text-2xl font-bold font-mono text-white select-all">${escapeHTML(String(t.golden_response.answer))}</div>
                                    <div class="text-[10px] text-gray-500 font-mono mt-1.5">Verification: ${t.verification.method}</div>
                                </div>
                            </div>
                        `;
                        container.appendChild(card);
                    });
                });
        }

        function changeExplorerPage(delta) {
            const targetPage = explorerActivePage + delta;
            if (targetPage >= 1 && targetPage <= explorerTotalPages) {
                loadExplorerTasks(targetPage);
            }
        }

        // HTML escaping helper
        function escapeHTML(str) {
            return str
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;")
                .replace(/'/g, "&#039;");
        }
    </script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Entry point — run with: python -m axiombench.app
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "axiombench.app:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info",
    )
