"""One-shot runner for the local stable-diffusion.cpp CLI (Qwen-Image-2.1 on the local GPU).

Each generation spawns `sd-cli`, which loads the model, renders one image and exits,
so nothing stays resident and VRAM is free between requests.
"""

import io
import os
import random
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image as PILImage

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CLI = ROOT / "bin" / "sd-cli.exe"
DEFAULT_MODEL_DIR = ROOT / "models" / "qwen-image-2.1"
DEFAULT_OUTPUT_DIR = ROOT / "samples"
GENERATE_TIMEOUT_S = 1800
THUMB_MAX_SIDE = 384

DIFFUSION_FILE = "qwen_image_2.1-Q8_0.gguf"
LLM_FILE = "Qwen3VL-8B-Instruct-Q8_0.gguf"
VAE_FILE = "qwen_image_2.1_vae_bf16.safetensors"
# Qwen3-VL vision projector; lets the model see a reference image for edits.
VISION_FILE = "mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf"

MIN_SIZE, MAX_SIZE, SIZE_MULTIPLE = 256, 2048, 32
DEFAULT_SIZE, DEFAULT_STEPS, DEFAULT_CFG = 1024, 30, 6.0
DEFAULT_STRENGTH = 0.75

# The GPU can only run one job; serialize requests instead of letting them fight over VRAM.
_run_lock = threading.Lock()


class SDError(RuntimeError):
    pass


def cli_path() -> Path:
    return Path(os.environ.get("SD_CLI", DEFAULT_CLI))


def model_dir() -> Path:
    return Path(os.environ.get("SD_MODEL_DIR", DEFAULT_MODEL_DIR))


def output_dir() -> Path:
    return Path(os.environ.get("SD_OUTPUT_DIR", DEFAULT_OUTPUT_DIR))


def validate_size(width: int, height: int) -> None:
    for name, v in (("width", width), ("height", height)):
        if not MIN_SIZE <= v <= MAX_SIZE or v % SIZE_MULTIPLE:
            raise SDError(
                f"{name}={v}: must be a multiple of {SIZE_MULTIPLE} between {MIN_SIZE} and {MAX_SIZE}"
            )


def slug(text: str, limit: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit] or "image"


def build_command(
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    steps: int,
    cfg_scale: float,
    seed: int,
    out_path: Path,
    image: str | None = None,
    strength: float = DEFAULT_STRENGTH,
    reference_image: str | None = None,
) -> list[str]:
    md = model_dir()
    cmd = [
        str(cli_path()),
        "--diffusion-model", str(md / DIFFUSION_FILE),
        "--vae", str(md / VAE_FILE),
        "--llm", str(md / LLM_FILE),
        "-p", prompt,
        "-W", str(width),
        "-H", str(height),
        "--steps", str(steps),
        "--cfg-scale", str(cfg_scale),
        "--sampling-method", "euler",
        "--offload-to-cpu",
        "-s", str(seed),
        "-o", str(out_path),
    ]
    if negative_prompt:
        cmd += ["-n", negative_prompt]
    if image:
        cmd += ["-i", image, "--strength", str(strength)]
    if reference_image:
        cmd += ["-r", reference_image, "--llm_vision", str(md / VISION_FILE)]
    return cmd


def missing_files() -> list[Path]:
    md = model_dir()
    needed = [cli_path(), md / DIFFUSION_FILE, md / LLM_FILE, md / VAE_FILE]
    return [p for p in needed if not p.is_file()]


def _tail(text: str, lines: int = 12) -> str:
    # sd-cli redraws progress bars with carriage returns; drop them so the tail is readable.
    kept = [ln for ln in text.replace("\r", "\n").splitlines() if ln.strip() and not ln.lstrip().startswith("|")]
    return "\n".join(kept[-lines:])


def generate(
    prompt: str,
    negative_prompt: str = "",
    width: int = DEFAULT_SIZE,
    height: int = DEFAULT_SIZE,
    steps: int = DEFAULT_STEPS,
    cfg_scale: float = DEFAULT_CFG,
    seed: int | None = None,
    image: str | None = None,
    strength: float = DEFAULT_STRENGTH,
    reference_image: str | None = None,
) -> tuple[bytes, int]:
    """Render one image. Returns (png_bytes, seed_used).

    image: optional starting image (img2img); `strength` is how far the result may depart
    from it (0 keeps it, 1 ignores it).
    reference_image: instruction-style edit of that image (the prompt says what to change,
    the rest is preserved). Cannot be combined with `image`.
    """
    if not prompt.strip():
        raise SDError("prompt is empty")
    if not 1 <= steps <= 100:
        raise SDError(f"steps={steps}: must be between 1 and 100")
    if not 0 <= cfg_scale <= 20:
        raise SDError(f"cfg_scale={cfg_scale}: must be between 0 and 20")
    if not 0 <= strength <= 1:
        raise SDError(f"strength={strength}: must be between 0 and 1")
    if image and reference_image:
        raise SDError("use either image (img2img) or reference_image (edit), not both")
    for name, path in (("image", image), ("reference_image", reference_image)):
        if path and not Path(path).is_file():
            raise SDError(f"{name}: no such file: {path}")
    validate_size(width, height)
    missing = missing_files()
    if missing:
        raise SDError("missing files: " + ", ".join(str(p) for p in missing))
    if reference_image and not (model_dir() / VISION_FILE).is_file():
        raise SDError(f"reference_image needs the vision projector {model_dir() / VISION_FILE} (see README)")
    if seed is None:
        seed = random.randrange(2**31)

    with tempfile.TemporaryDirectory(prefix="sd_") as tmp:
        out_path = Path(tmp) / "out.png"
        cmd = build_command(
            prompt, negative_prompt, width, height, steps, cfg_scale, seed, out_path,
            image, strength, reference_image,
        )
        with _run_lock:
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=GENERATE_TIMEOUT_S,
                    cwd=cli_path().parent,
                )
            except subprocess.TimeoutExpired as e:
                raise SDError(f"sd-cli timed out after {GENERATE_TIMEOUT_S}s") from e
            except OSError as e:
                raise SDError(f"cannot run {cli_path()}: {e}") from e
        if proc.returncode != 0 or not out_path.is_file():
            raise SDError(
                f"sd-cli failed (exit {proc.returncode}):\n{_tail(proc.stdout + proc.stderr)}"
            )
        return out_path.read_bytes(), seed


def save(png: bytes, prompt: str, seed: int) -> Path:
    out = output_dir()
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{time.strftime('%Y%m%d-%H%M%S')}_s{seed}_{slug(prompt)}.png"
    path.write_bytes(png)
    return path


def thumbnail(png: bytes, max_side: int = THUMB_MAX_SIDE) -> bytes:
    """Downscale to a small JPEG so the tool result stays far below MCP size limits."""
    with PILImage.open(io.BytesIO(png)) as im:
        im = im.convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=80)
        return buf.getvalue()


def status() -> str:
    """One-line readiness summary; never raises."""
    missing = missing_files()
    if missing:
        return "NOT READY, missing: " + ", ".join(str(p) for p in missing)
    gpu = "GPU unknown"
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode == 0 and r.stdout.strip():
            gpu = r.stdout.strip().splitlines()[0]
    except Exception:  # noqa: BLE001 - nvidia-smi is optional, status must not raise
        pass
    return f"ready: {cli_path()} + Qwen-Image-2.1 Q8_0 ({gpu})"
