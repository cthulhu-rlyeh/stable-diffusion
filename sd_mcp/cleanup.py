"""Housekeeping for the samples folder: old images and their job files go to the Recycle Bin.

Nothing is deleted outright, so a mistake can be undone from the Recycle Bin until it is emptied.
Runs before every new job (jobs.submit) and on demand through the clean_samples tool.
"""

import ctypes
import json
import re
import sys
import time
from ctypes import wintypes
from pathlib import Path

from . import client

KEEP_DAYS = 7
NOTHING = "samples cleanup: nothing older than %d days"
TERMINAL = ("done", "failed", "cancelled", "lost")
# Only files client.save() made are ever touched, so a shared SD_OUTPUT_DIR is safe.
OUR_IMAGE = re.compile(r"\d{8}-\d{6}_s\d+_.*\.png", re.IGNORECASE)


def to_recycle_bin(paths: list[Path]) -> None:
    """Send files to the Windows Recycle Bin (recoverable). Raises OSError on failure."""
    if not paths:
        return
    if sys.platform != "win32":
        raise OSError("the Recycle Bin is only supported on Windows")

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    FO_DELETE = 3
    # ALLOWUNDO (recycle) | NOCONFIRMATION | NOERRORUI | SILENT
    flags = 0x0040 | 0x0010 | 0x0400 | 0x0004
    op = SHFILEOPSTRUCTW(
        None, FO_DELETE, "\0".join(str(p) for p in paths) + "\0\0", None, flags, False, None, None
    )
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code != 0 or op.fAnyOperationsAborted:
        raise OSError(f"Recycle Bin operation failed (code {code:#x})")


def _job_images(job_file: Path) -> list[str]:
    try:
        return [i["path"] for i in json.loads(job_file.read_text(encoding="utf-8"))["images"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _job_status(job_file: Path) -> str | None:
    try:
        return json.loads(job_file.read_text(encoding="utf-8"))["status"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _in_use(jobs_dir: Path) -> set[str]:
    """Source images that queued or running jobs still have to read."""
    used: set[str] = set()
    for job_file in jobs_dir.glob("*.json"):
        try:
            job = json.loads(job_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if job.get("status") in ("queued", "running"):
            req = job.get("request") or {}
            used |= {_norm(p) for p in [req.get("image"), *client.reference_list(req.get("reference_image"))] if p}
    return used


def _norm(path: str | Path) -> str:
    return str(Path(path).resolve()).lower()


def find_stale(
    now: float | None = None, keep_days: int = KEEP_DAYS, keep: list[str] | None = None
) -> list[Path]:
    """Our images older than keep_days, plus finished jobs (json + log) that old.

    Live jobs, and any image in `keep` or used by a queued/running job, are left alone.
    """
    cutoff = (time.time() if now is None else now) - keep_days * 86400
    out = client.output_dir()
    jobs_dir = out / "jobs"
    protected = {_norm(p) for p in keep or [] if p}
    if jobs_dir.is_dir():
        protected |= _in_use(jobs_dir)
    stale = [
        p for p in out.glob("*.png")
        if OUR_IMAGE.fullmatch(p.name) and p.is_file() and p.stat().st_mtime < cutoff
        and _norm(p) not in protected
    ]
    if jobs_dir.is_dir():
        for job_file in jobs_dir.glob("*.json"):
            if job_file.stat().st_mtime >= cutoff or _job_status(job_file) not in TERMINAL:
                continue
            # A job whose image is still fresh (e.g. re-touched) keeps its record.
            if any(Path(p).is_file() and Path(p).stat().st_mtime >= cutoff for p in _job_images(job_file)):
                continue
            stale += [job_file, job_file.with_suffix(".log")]
        stale += [p for p in jobs_dir.glob("*.tmp") if p.stat().st_mtime < cutoff]
    return [p for p in stale if p.is_file()]


def clean(
    dry_run: bool = False, now: float | None = None, keep_days: int = KEEP_DAYS,
    keep: list[str] | None = None,
) -> str:
    """Recycle stale samples. Returns a one-line summary; never raises."""
    try:
        stale = find_stale(now, keep_days, keep)
        if not stale:
            return NOTHING % keep_days
        size = sum(p.stat().st_size for p in stale) / 1e6
        listing = f"{len(stale)} files ({size:.1f} MB) older than {keep_days} days"
        if dry_run:
            return "samples cleanup (dry run): would move " + listing + " to the Recycle Bin:\n" + "\n".join(
                str(p) for p in stale
            )
        to_recycle_bin(stale)
        return f"samples cleanup: moved {listing} to the Recycle Bin"
    except Exception as e:  # noqa: BLE001 - housekeeping must never block a render
        return f"samples cleanup skipped: {e}"
