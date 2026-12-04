import threading
import time

import pytest

from sd_mcp import client, jobs
from test_client import fake_install  # noqa: F401 - fixture


def wait(job_id):
    for _ in range(200):
        job = jobs.get(job_id)
        if job["status"] in ("done", "failed", "cancelled"):
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_job_runs_in_background_and_saves(fake_install):  # noqa: F811
    job = jobs.submit({"prompt": "a fox", "seed": 5}, count=2)
    done = wait(job["id"])
    assert done["status"] == "done"
    assert [i["seed"] for i in done["images"]] == [5, 6]
    assert jobs.get()["id"] == job["id"]
    assert "done" in jobs.describe(done)


def test_job_failure_is_recorded(fake_install):  # noqa: F811
    fake_install.fail = True
    done = wait(jobs.submit({"prompt": "a fox"})["id"])
    assert done["status"] == "failed" and "sd-cli failed" in done["error"]


def test_bad_request_rejected_before_queueing(fake_install):  # noqa: F811
    with pytest.raises(client.SDError):
        jobs.submit({"prompt": " "})
    with pytest.raises(client.SDError, match="no jobs"):
        jobs.get()
    with pytest.raises(client.SDError, match="no such job"):
        jobs.get("../x")


def test_orphaned_job_reported_lost(fake_install):  # noqa: F811
    job = wait(jobs.submit({"prompt": "a fox"})["id"])
    jobs._write({**job, "status": "running"})
    assert jobs.get(job["id"])["status"] == "lost"


def test_cancel_kills_running_and_skips_queued(fake_install, monkeypatch):  # noqa: F811
    started, killed = threading.Event(), threading.Event()

    class Hanging:
        def __init__(self, cmd, **kwargs):
            started.set()

        def wait(self, timeout=None):
            killed.wait(5)
            return -9

        def kill(self):
            killed.set()

    monkeypatch.setattr(client.subprocess, "Popen", Hanging)
    first = jobs.submit({"prompt": "a fox"})
    second = jobs.submit({"prompt": "a hen"})
    assert started.wait(5)
    jobs.cancel(second["id"])
    jobs.cancel(first["id"])
    assert wait(first["id"])["status"] == "cancelled"
    assert wait(second["id"])["status"] == "cancelled"
    assert killed.is_set()
    with pytest.raises(client.SDError, match="already"):
        jobs.cancel(first["id"])


def test_source_seed_is_not_reused(fake_install, tmp_path):  # noqa: F811
    src = tmp_path / "20260101-000000_s7_x.png"
    src.write_bytes(b"x")
    job = jobs.submit({"prompt": "x", "seed": 7, "image": str(src)})
    assert job["request"]["seed"] == 8 and "seed changed" in jobs.describe(wait(job["id"]))
