"""Background generation jobs, so MCP calls can return before a render finishes.

One worker thread runs jobs in order. Each job's state is a JSON file next to its
live sd-cli log in <output dir>/jobs/.
"""

import json
import os
import random
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import cleanup, client

CHECK_BACK = "Check get_result after 1 minute, then once a minute until the job is done."
_worker = ThreadPoolExecutor(max_workers=1)
_live: set[str] = set()
_cancelled: set[str] = set()
_procs: dict = {}
_lock = threading.Lock()  # guards _cancelled and _procs


def jobs_dir() -> Path:
    return client.output_dir() / "jobs"


def log_path(job_id: str) -> Path:
    return jobs_dir() / f"{job_id}.log"


def _write(job: dict) -> None:
    path = jobs_dir() / f"{job['id']}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=2), encoding="utf-8")
    for attempt in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: a reader has the file open right now
            if attempt == 49:
                raise
            time.sleep(0.02)


def submit(request: dict, count: int = 1) -> dict:
    """Validate and queue a request (client.generate keyword arguments). Returns the job."""
    if not 1 <= count <= 4:
        raise client.SDError("count must be between 1 and 4")
    # Tidy first, but never recycle a source image this request is about to read.
    tidy = cleanup.clean(keep=[request.get("image"), *client.reference_list(request.get("reference_image"))])
    client.validate_request(**request)
    asked = request.get("seed")
    seed = random.randrange(2**31) if asked is None else asked
    seed = client.safe_seed(
        seed, count, request.get("image"), *client.reference_list(request.get("reference_image"))
    )
    request = {**request, "seed": seed}
    notes = []
    if not tidy.startswith("samples cleanup: nothing"):
        notes.append(tidy)
    if asked is not None and seed != asked:
        notes.append(f"seed changed from {asked} to {seed}: it matches the source image's seed")
    job_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    job = {
        "id": job_id, "status": "queued", "request": request, "count": count,
        "created": time.time(), "started": None, "finished": None,
        "images": [], "report": [], "notes": notes, "error": None,
    }
    jobs_dir().mkdir(parents=True, exist_ok=True)
    _write(job)
    _live.add(job_id)
    _worker.submit(_run, dict(job))
    return job


def _started(job_id: str, proc) -> None:
    with _lock:
        _procs[job_id] = proc
        if job_id in _cancelled:
            proc.kill()


def cancel(job_id: str) -> dict:
    """Stop a queued or running job, killing its sd-cli process."""
    job = get(job_id)
    if job["status"] not in ("queued", "running"):
        raise client.SDError(f"job {job['id']} is already {job['status']}")
    with _lock:
        _cancelled.add(job["id"])
        if job["id"] in _procs:
            _procs[job["id"]].kill()
    return {**job, "status": "cancelling"}


def _run(job: dict) -> None:
    try:
        if job["id"] in _cancelled:
            raise client.SDError("cancelled before it started")
        job.update(status="running", started=time.time(), images=[], report=[])
        _write(job)
        request = job["request"]
        for i in range(job["count"]):
            if job["id"] in _cancelled:
                raise client.SDError("cancelled")
            report: list[str] = []
            png, seed = client.generate(
                **{**request, "seed": request["seed"] + i},
                report=report, log_path=log_path(job["id"]),
                on_start=lambda proc: _started(job["id"], proc),
            )
            path = client.save(png, request["prompt"], seed)
            job["images"].append({"path": str(path), "seed": seed})
            job["report"] = list(dict.fromkeys(job["report"] + report))
            _write(job)
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001 - any failure must end up in the job state
        if job["id"] in _cancelled:
            job.update(status="cancelled", error=None)
        else:
            job.update(status="failed", error=str(e))
    job["finished"] = time.time()
    _write(job)
    with _lock:
        _procs.pop(job["id"], None)
    _live.discard(job["id"])


def get(job_id: str | None = None) -> dict:
    """Load a job (the newest if job_id is omitted)."""
    if job_id is None:
        found = sorted(jobs_dir().glob("*.json"), key=lambda p: p.stat().st_mtime)
        if not found:
            raise client.SDError("no jobs yet")
        job_id = found[-1].stem
    path = jobs_dir() / f"{job_id}.json"
    if not re.fullmatch(r"[0-9a-f-]+", job_id) or not path.is_file():
        raise client.SDError(f"no such job: {job_id}")
    live = job_id in _live  # read before the file, so a job finishing now is not called lost
    job = json.loads(path.read_text(encoding="utf-8"))
    if job["status"] in ("queued", "running") and not live:
        job.update(status="lost", error="the server that was running this job has stopped")
    return job


def describe(job: dict) -> str:
    lines = [f"job {job['id']}: {job['status']}"]
    if job["started"]:
        end = job["finished"] or (time.time() if job["status"] == "running" else None)
        if end:
            lines.append(f"elapsed {end - job['started']:.0f}s")
    lines += [f"{i['path']} (seed {i['seed']})" for i in job["images"]]
    lines += job.get("notes", []) + job["report"]
    if job["error"]:
        lines.append(job["error"])
    lines.append(f"log: {log_path(job['id'])}")
    if job["status"] in ("queued", "running"):
        tail = client.log_tail(log_path(job["id"]))
        if tail:
            lines.append(tail)
        lines.append(CHECK_BACK)
    return "\n".join(lines)
