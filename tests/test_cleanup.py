import json
import os
import time

from sd_mcp import cleanup
from test_client import fake_install  # noqa: F401 - fixture

DAY = 86400


def age(path, days):
    t = time.time() - days * DAY
    os.utime(path, (t, t))


def make_job(out, job_id, status, image=None):
    jobs = out / "jobs"
    jobs.mkdir(exist_ok=True)
    images = [{"path": str(image), "seed": 1}] if image else []
    (jobs / f"{job_id}.json").write_text(json.dumps({"id": job_id, "status": status, "images": images}))
    (jobs / f"{job_id}.log").write_text("log")
    return jobs / f"{job_id}.json", jobs / f"{job_id}.log"


def test_old_images_and_finished_jobs_are_found(fake_install, tmp_path, monkeypatch):  # noqa: F811
    out = tmp_path / "samples"
    out.mkdir()
    monkeypatch.setenv("SD_OUTPUT_DIR", str(out))
    old, new = out / "20260101-000000_s1_old.png", out / "20261204-000000_s2_new.png"
    old.write_bytes(b"x"), new.write_bytes(b"x")
    age(old, 8)
    j_old = make_job(out, "aa-1", "done", old)
    j_new = make_job(out, "bb-2", "done", new)
    j_running = make_job(out, "cc-3", "running")
    for f in j_old + j_running:
        age(f, 9)
    stale = set(cleanup.find_stale())
    assert stale == {old, *j_old}
    assert not stale & {new, *j_new, *j_running}


def test_clean_recycles_and_dry_run_does_not(fake_install, tmp_path, monkeypatch):  # noqa: F811
    out = tmp_path / "samples"
    out.mkdir()
    monkeypatch.setenv("SD_OUTPUT_DIR", str(out))
    old = out / "20260101-000000_s1_old.png"
    old.write_bytes(b"x")
    age(old, 30)
    sent = []
    monkeypatch.setattr(cleanup, "to_recycle_bin", sent.extend)
    assert "would move 1 files" in cleanup.clean(dry_run=True)
    assert sent == []
    assert "moved 1 files" in cleanup.clean()
    assert sent == [old]


def test_failure_never_raises(fake_install, tmp_path, monkeypatch):  # noqa: F811
    out = tmp_path / "samples"
    out.mkdir()
    monkeypatch.setenv("SD_OUTPUT_DIR", str(out))
    (out / "20260101-000000_s1_old.png").write_bytes(b"x")
    age(out / "20260101-000000_s1_old.png", 30)

    def boom(paths):
        raise OSError("no bin")

    monkeypatch.setattr(cleanup, "to_recycle_bin", boom)
    assert "skipped: no bin" in cleanup.clean()


def test_only_our_images_and_in_use_sources_are_kept(fake_install, tmp_path, monkeypatch):  # noqa: F811
    out = tmp_path / "samples"
    out.mkdir()
    monkeypatch.setenv("SD_OUTPUT_DIR", str(out))
    stranger = out / "holiday.png"
    ours = out / "20260101-000000_s1_fox.png"
    wanted = out / "20260101-000001_s2_fox.png"
    queued_src = out / "20260101-000002_s3_fox.png"
    for p in (stranger, ours, wanted, queued_src):
        p.write_bytes(b"x")
        age(p, 30)
    jobs = out / "jobs"
    jobs.mkdir()
    (jobs / "dd-4.json").write_text(
        json.dumps({"status": "queued", "images": [], "request": {"reference_image": [str(queued_src)]}})
    )
    assert cleanup.find_stale(keep=[str(wanted)]) == [ours]


def test_submit_keeps_an_old_source_image(fake_install, tmp_path, monkeypatch):  # noqa: F811
    from sd_mcp import jobs

    src = client_out() / "20260101-000000_s9_fox.png"
    src.parent.mkdir(exist_ok=True)
    src.write_bytes(b"x")
    age(src, 30)
    (cleanup.client.model_dir() / cleanup.client.VISION_FILE).write_bytes(b"x")
    monkeypatch.setattr(cleanup, "to_recycle_bin", lambda paths: (_ for _ in ()).throw(AssertionError(paths)))
    jobs.submit({"prompt": "edit", "reference_image": [str(src)]})
    assert src.is_file()


def client_out():
    return cleanup.client.output_dir()
