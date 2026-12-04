import subprocess
from pathlib import Path

import pytest

from sd_mcp import client

PNG = b"\x89PNG\r\n\x1a\nfake"


@pytest.fixture()
def fake_install(tmp_path, monkeypatch):
    """Point the client at fake binary/model files and capture the sd-cli invocation."""
    cli = tmp_path / "sd-cli.exe"
    models = tmp_path / "models"
    models.mkdir()
    for p in (cli, models / client.DIFFUSION_FILE, models / client.LLM_FILE, models / client.VAE_FILE):
        p.write_bytes(b"x")
    monkeypatch.setenv("SD_CLI", str(cli))
    monkeypatch.setenv("SD_MODEL_DIR", str(models))
    monkeypatch.setenv("SD_OUTPUT_DIR", str(tmp_path / "out"))

    calls: list = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if getattr(fake_run, "fail", False):
            return subprocess.CompletedProcess(cmd, 1, "", "[E] CUDA out of memory\n")
        Path(cmd[cmd.index("-o") + 1]).write_bytes(PNG)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(client.subprocess, "run", fake_run)

    class FakePopen:
        def __init__(self, cmd, stdout=None, **kwargs):
            done = fake_run(cmd)
            stdout.write(done.stderr.encode())
            self.code = done.returncode

        def wait(self, timeout=None):
            return self.code

        def kill(self):
            self.code = -9

    monkeypatch.setattr(client.subprocess, "Popen", FakePopen)
    fake_run.calls = calls
    return fake_run


def _arg(cmd, flag):
    return cmd[cmd.index(flag) + 1]


def test_generate_builds_expected_command(fake_install):
    png, seed = client.generate("a fox", negative_prompt="blurry", width=1280, height=768, steps=25, cfg_scale=5, seed=7)
    assert png == PNG and seed == 7
    cmd = fake_install.calls[0]
    assert _arg(cmd, "-p") == "a fox" and _arg(cmd, "-n") == "blurry"
    assert (_arg(cmd, "-W"), _arg(cmd, "-H")) == ("1280", "768")
    assert _arg(cmd, "--steps") == "25" and _arg(cmd, "--cfg-scale") == "5" and _arg(cmd, "-s") == "7"
    assert "--offload-to-cpu" in cmd
    assert _arg(cmd, "--diffusion-model").endswith(client.DIFFUSION_FILE)
    assert _arg(cmd, "--llm").endswith(client.LLM_FILE)


def test_no_negative_flag_when_empty(fake_install):
    client.generate("a fox", seed=1)
    assert "-n" not in fake_install.calls[0]


def test_image_adds_img2img_flags(fake_install, tmp_path):
    img = tmp_path / "in.png"
    img.write_bytes(PNG)
    client.generate("a fox", seed=1, image=str(img), strength=0.4)
    cmd = fake_install.calls[0]
    assert _arg(cmd, "-i") == str(img) and _arg(cmd, "--strength") == "0.4"
    assert "-r" not in cmd


def test_reference_image_adds_edit_flags(fake_install, tmp_path):
    img = tmp_path / "in.png"
    img.write_bytes(PNG)
    with pytest.raises(client.SDError, match="vision projector"):
        client.generate("edit", reference_image=str(img))
    (client.model_dir() / client.VISION_FILE).write_bytes(b"x")
    client.generate("edit", seed=1, reference_image=str(img))
    cmd = fake_install.calls[0]
    assert _arg(cmd, "-r") == str(img) and _arg(cmd, "--llm_vision").endswith(client.VISION_FILE)
    assert "-i" not in cmd
    with pytest.raises(client.SDError, match="either"):
        client.generate("x", image=str(img), reference_image=str(img))


def test_several_reference_images(fake_install, tmp_path):
    imgs = []
    for n in ("a", "b"):
        p = tmp_path / f"{n}.png"
        p.write_bytes(PNG)
        imgs.append(str(p))
    (client.model_dir() / client.VISION_FILE).write_bytes(b"x")
    client.generate("edit", seed=1, reference_image=imgs)
    cmd = fake_install.calls[0]
    assert [cmd[i + 1] for i, a in enumerate(cmd) if a == "-r"] == imgs
    assert cmd.count("--llm_vision") == 1
    with pytest.raises(client.SDError, match="at most"):
        client.generate("edit", reference_image=imgs * 3)
    with pytest.raises(client.SDError, match="no such file"):
        client.generate("edit", reference_image=[imgs[0], str(tmp_path / "gone.png")])


def test_no_image_flags_by_default(fake_install):
    client.generate("a fox", seed=1)
    assert "-i" not in fake_install.calls[0] and "--strength" not in fake_install.calls[0]


def test_image_input_validation(fake_install, tmp_path):
    img = tmp_path / "in.png"
    img.write_bytes(PNG)
    with pytest.raises(client.SDError, match="no such file"):
        client.generate("x", image=str(tmp_path / "nope.png"))
    with pytest.raises(client.SDError, match="strength"):
        client.generate("x", image=str(img), strength=1.5)


def test_random_seed_is_reported(fake_install):
    _, seed = client.generate("a fox")
    assert _arg(fake_install.calls[0], "-s") == str(seed)


@pytest.mark.parametrize("w,h", [(500, 512), (512, 128), (4096, 512)])
def test_validate_size_rejects_bad(w, h):
    with pytest.raises(client.SDError):
        client.validate_size(w, h)


def test_validate_size_accepts_large():
    client.validate_size(2048, 1536)


def test_bad_args_rejected(fake_install):
    for kwargs in ({"prompt": "  "}, {"prompt": "x", "steps": 0}, {"prompt": "x", "cfg_scale": 99}):
        with pytest.raises(client.SDError):
            client.generate(**kwargs)
    assert fake_install.calls == []


def test_cli_failure_reports_tail(fake_install):
    fake_install.fail = True
    with pytest.raises(client.SDError, match="out of memory"):
        client.generate("a fox")


def test_missing_files_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("SD_CLI", str(tmp_path / "nope.exe"))
    monkeypatch.setenv("SD_MODEL_DIR", str(tmp_path))
    with pytest.raises(client.SDError, match="missing files"):
        client.generate("a fox")
    assert "NOT READY" in client.status()


def test_save_names_file_with_seed_and_slug(tmp_path, monkeypatch):
    monkeypatch.setenv("SD_OUTPUT_DIR", str(tmp_path))
    path = client.save(PNG, "A Red Fox, in snow!", 42)
    assert path.read_bytes() == PNG
    assert path.name.endswith("_s42_a-red-fox-in-snow.png")


def test_status_ready(fake_install):
    assert client.status().startswith("ready")


def test_thumbnail_is_small_jpeg():
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.effect_noise((2048, 1024), 80).convert("RGB").save(buf, format="PNG")
    big = buf.getvalue()
    thumb = client.thumbnail(big)
    im = Image.open(io.BytesIO(thumb))
    assert im.format == "JPEG"
    assert max(im.size) == client.THUMB_MAX_SIDE
    assert im.size == (384, 192)
    assert len(thumb) < 100_000 < len(big)


def test_loras_listed_and_applied(fake_install, tmp_path, monkeypatch):
    d = tmp_path / "loras"
    d.mkdir()
    for n in ("pixel.safetensors", "ink.v2.safetensors", "notes.txt"):
        (d / n).write_bytes(b"x")
    monkeypatch.setenv("SD_LORA_DIR", str(d))
    assert client.list_loras() == ["ink.v2", "pixel"]
    client.generate("a fox", seed=1, loras=["pixel:0.8", "ink.v2.safetensors"])
    cmd = fake_install.calls[0]
    assert _arg(cmd, "-p") == "a fox<lora:pixel:0.8><lora:ink.v2:1>"
    assert _arg(cmd, "--lora-model-dir") == str(d)


@pytest.mark.parametrize("specs", [["nope"], ["pixel:abc"], ["pixel:9"], ["pixel:nan"], ["pixel", "pixel:0.5"]])
def test_bad_loras_rejected(fake_install, tmp_path, monkeypatch, specs):
    (tmp_path / "pixel.safetensors").write_bytes(b"x")
    monkeypatch.setenv("SD_LORA_DIR", str(tmp_path))
    with pytest.raises(client.SDError):
        client.generate("a fox", loras=specs)
    assert fake_install.calls == []


def test_no_lora_flags_by_default_and_manual_tags_rejected(fake_install):
    client.generate("a fox", seed=1)
    assert "--lora-model-dir" not in fake_install.calls[0]
    with pytest.raises(client.SDError, match="loras option"):
        client.generate("a fox <lora:x:1>")


def test_lora_report_picks_tensor_counts():
    log = "loading\r[WARN ] Only (3 / 4) LoRA tensors have been applied, lora_file_path = x\nsampling"
    assert client.lora_report(log) == ["[WARN ] Only (3 / 4) LoRA tensors have been applied, lora_file_path = x"]


@pytest.mark.parametrize("seed,count,expected", [(1234, 1, 1235), (1232, 4, 1235), (99, 1, 99), (None, 1, None)])
def test_safe_seed_avoids_source_seed(seed, count, expected):
    assert client.safe_seed(seed, count, "x/20261204-022230_s1234_a-fox.png", None) == expected


def test_apply_defaults_uses_lightning_when_installed(tmp_path, monkeypatch):
    (tmp_path / "qwen21-lightning-4step.safetensors").write_bytes(b"x")
    monkeypatch.setenv("SD_LORA_DIR", str(tmp_path))
    assert client.apply_defaults(None, None, None) == (4, 1.0, ["qwen21-lightning-4step"])
    # explicit values win; empty list means no LoRA and the classic 20 steps / CFG 6
    assert client.apply_defaults(None, None, []) == (20, 6.0, [])
    assert client.apply_defaults(8, 3.0, None) == (8, 3.0, ["qwen21-lightning-4step"])


def test_apply_defaults_without_lightning_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SD_LORA_DIR", str(tmp_path))
    assert client.apply_defaults(None, None, None) == (20, 6.0, None)
