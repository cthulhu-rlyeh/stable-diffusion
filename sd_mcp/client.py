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
DEFAULT_LORA_DIR = ROOT / "loras"
LORA_SUFFIXES = (".safetensors", ".ckpt")
MAX_LORA_WEIGHT = 2.0
GENERATE_TIMEOUT_S = 1800
THUMB_MAX_SIDE = 384

DIFFUSION_FILE = "qwen_image_2.1-Q8_0.gguf"
LLM_FILE = "Qwen3VL-8B-Instruct-Q8_0.gguf"
VAE_FILE = "qwen_image_2.1_vae_bf16.safetensors"
# Qwen3-VL vision projector; lets the model see a reference image for edits.
VISION_FILE = "mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf"

MIN_SIZE, MAX_SIZE, SIZE_MULTIPLE = 256, 2048, 32
DEFAULT_SIZE, DEFAULT_STEPS, DEFAULT_CFG = 512, 20, 6.0
DEFAULT_STRENGTH = 0.75
MAX_REFERENCES = 4

# Tuned defaults (2026-12-04 tests): the Lightning 4-step LoRA is ~40 s vs ~50-64 s at 20 steps
# with equal or better quality. Applied when the caller omits `loras`; pass loras=[] for none.
DEFAULT_LORAS = ["qwen21-lightning-4step"]
LIGHTNING = "qwen21-lightning-4step"
LIGHTNING_STEPS, LIGHTNING_CFG = 4, 1.0


def apply_defaults(
    steps: int | None, cfg_scale: float | None, loras: list[str] | None
) -> tuple[int, float, list[str] | None]:
    """Fill in omitted steps/cfg/loras. Explicit values always win.

    Omitted `loras` means the default LoRAs (if installed); an empty list means none.
    Omitted steps/cfg follow the LoRAs: Lightning -> 4 steps, CFG 1; otherwise 20 steps, CFG 6.
    """
    if loras is None:
        have = _lora_files()
        loras = [n for n in DEFAULT_LORAS if n in have] or None
    lightning = any(s.split(":")[0] == LIGHTNING for s in loras or [])
    if steps is None:
        steps = LIGHTNING_STEPS if lightning else DEFAULT_STEPS
    if cfg_scale is None:
        cfg_scale = LIGHTNING_CFG if lightning else DEFAULT_CFG
    return steps, cfg_scale, loras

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


def lora_dir() -> Path:
    return Path(os.environ.get("SD_LORA_DIR", DEFAULT_LORA_DIR))


def _lora_files() -> dict[str, Path]:
    d = lora_dir()
    if not d.is_dir():
        return {}
    return {p.stem: p for p in sorted(d.iterdir()) if p.is_file() and p.suffix.lower() in LORA_SUFFIXES}


def list_loras() -> list[str]:
    """Names of the LoRAs in the lora folder (file name without extension)."""
    return list(_lora_files())


def parse_loras(specs: list[str] | None) -> list[tuple[str, float]]:
    """Turn "name" / "name:weight" strings into (name, weight), checking each file exists."""
    available = _lora_files()
    parsed: list[tuple[str, float]] = []
    for spec in specs or []:
        name, sep, raw = spec.strip().rpartition(":")
        if not sep:
            name, raw = raw, "1"
        for suffix in LORA_SUFFIXES:
            if name.lower().endswith(suffix):
                name = name[: -len(suffix)]
        if name not in available:
            have = ", ".join(available) or "none"
            raise SDError(f"unknown LoRA {name!r} in {lora_dir()} (available: {have})")
        if any(c in name for c in "<>:"):
            raise SDError(f"LoRA file name {name!r} cannot contain < > or :")
        try:
            weight = float(raw)
        except ValueError:
            raise SDError(f"LoRA {name!r}: weight {raw!r} is not a number") from None
        if not -MAX_LORA_WEIGHT <= weight <= MAX_LORA_WEIGHT:
            raise SDError(f"LoRA {name!r}: weight {raw} must be between -{MAX_LORA_WEIGHT:g} and {MAX_LORA_WEIGHT:g}")
        if any(n == name for n, _ in parsed):
            raise SDError(f"LoRA {name!r} listed twice")
        parsed.append((name, weight))
    return parsed


def lora_report(log: str) -> list[str]:
    """Lines where sd-cli says how many LoRA tensors it applied or skipped."""
    marks = ("lora tensors have been", "required lora has no tensors", "load lora tensors from")
    lines = log.replace("\r", "\n").splitlines()
    return list(dict.fromkeys(ln.strip() for ln in lines if any(m in ln.lower() for m in marks)))


def validate_size(width: int, height: int) -> None:
    for name, v in (("width", width), ("height", height)):
        if not MIN_SIZE <= v <= MAX_SIZE or v % SIZE_MULTIPLE:
            raise SDError(
                f"{name}={v}: must be a multiple of {SIZE_MULTIPLE} between {MIN_SIZE} and {MAX_SIZE}"
            )


def slug(text: str, limit: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit] or "image"


def reference_list(reference_image: str | list[str] | None) -> list[str]:
    """One path or several, as a list (empty if none)."""
    if not reference_image:
        return []
    refs = [reference_image] if isinstance(reference_image, str) else list(reference_image)
    return [r for r in refs if r]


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
    reference_image: str | list[str] | None = None,
    loras: list[tuple[str, float]] | None = None,
) -> list[str]:
    md = model_dir()
    # sd.cpp selects LoRAs through tags in the prompt, resolved against --lora-model-dir.
    tags = "".join(f"<lora:{name}:{weight:g}>" for name, weight in loras or [])
    cmd = [
        str(cli_path()),
        "--diffusion-model", str(md / DIFFUSION_FILE),
        "--vae", str(md / VAE_FILE),
        "--llm", str(md / LLM_FILE),
        "-p", prompt + tags,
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
    refs = reference_list(reference_image)
    if refs:
        for ref in refs:
            cmd += ["-r", ref]
        cmd += ["--llm_vision", str(md / VISION_FILE)]
    if loras:
        cmd += ["--lora-model-dir", str(lora_dir())]
    return cmd


def missing_files() -> list[Path]:
    md = model_dir()
    needed = [cli_path(), md / DIFFUSION_FILE, md / LLM_FILE, md / VAE_FILE]
    return [p for p in needed if not p.is_file()]


def _tail(text: str, lines: int = 12) -> str:
    # sd-cli redraws progress bars with carriage returns; drop them so the tail is readable.
    kept = [ln for ln in text.replace("\r", "\n").splitlines() if ln.strip() and not ln.lstrip().startswith("|")]
    return "\n".join(kept[-lines:])


def validate_request(
    prompt: str,
    negative_prompt: str = "",
    width: int = DEFAULT_SIZE,
    height: int = DEFAULT_SIZE,
    steps: int = DEFAULT_STEPS,
    cfg_scale: float = DEFAULT_CFG,
    seed: int | None = None,
    image: str | None = None,
    strength: float = DEFAULT_STRENGTH,
    reference_image: str | list[str] | None = None,
    loras: list[str] | None = None,
) -> list[tuple[str, float]]:
    """Raise SDError if the request cannot run; return the parsed LoRAs."""
    if not prompt.strip():
        raise SDError("prompt is empty")
    if not 1 <= steps <= 100:
        raise SDError(f"steps={steps}: must be between 1 and 100")
    if not 0 <= cfg_scale <= 20:
        raise SDError(f"cfg_scale={cfg_scale}: must be between 0 and 20")
    if not 0 <= strength <= 1:
        raise SDError(f"strength={strength}: must be between 0 and 1")
    refs = reference_list(reference_image)
    if image and refs:
        raise SDError("use either image (img2img) or reference_image (edit), not both")
    if len(refs) > MAX_REFERENCES:
        raise SDError(f"reference_image: at most {MAX_REFERENCES} images, got {len(refs)}")
    for name, path in [("image", image)] + [("reference_image", r) for r in refs]:
        if path and not Path(path).is_file():
            raise SDError(f"{name}: no such file: {path}")
    if "<lora:" in prompt.lower():
        raise SDError("select LoRAs with the loras option, not <lora:...> tags in the prompt")
    selected = parse_loras(loras)
    validate_size(width, height)
    missing = missing_files()
    if missing:
        raise SDError("missing files: " + ", ".join(str(p) for p in missing))
    if refs and not (model_dir() / VISION_FILE).is_file():
        raise SDError(f"reference_image needs the vision projector {model_dir() / VISION_FILE} (see README)")
    return selected


def source_seed(path: str) -> int | None:
    """The seed that made an image, if it is one of ours (read from the file name)."""
    found = re.search(r"_s(\d+)_", Path(path).name)
    return int(found.group(1)) if found else None


def safe_seed(seed: int | None, count: int, *sources: str | None) -> int | None:
    """Move `seed` if any of seed..seed+count-1 made a source image.

    Reusing the source's seed for an edit gives oversaturated, over-sharpened output.
    """
    if seed is None:
        return None
    used = {source_seed(p) for p in sources if p}
    while used & set(range(seed, seed + count)):
        seed += 1
    return seed


def _run(cmd: list[str], log_path: Path | None, on_start=None) -> subprocess.CompletedProcess:
    # stdin is closed off so sd-cli never shares the MCP server's protocol pipe.
    opts = dict(stdin=subprocess.DEVNULL, timeout=GENERATE_TIMEOUT_S, cwd=cli_path().parent)
    if log_path is None:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **opts)
    timeout = opts.pop("timeout")
    with open(log_path, "ab") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, **opts)
        if on_start:
            on_start(proc)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
    return subprocess.CompletedProcess(cmd, code, read_log(log_path), "")


def read_log(path: Path) -> str:
    return path.read_bytes().decode(errors="replace") if path.is_file() else ""


def log_tail(path: Path, lines: int = 8) -> str:
    kept = [ln for ln in read_log(path).replace("\r", "\n").splitlines() if ln.strip()]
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
    reference_image: str | list[str] | None = None,
    loras: list[str] | None = None,
    report: list[str] | None = None,
    log_path: Path | None = None,
    on_start=None,
) -> tuple[bytes, int]:
    """Render one image. Returns (png_bytes, seed_used).

    image: optional starting image (img2img); `strength` is how far the result may depart
    from it (0 keeps it, 1 ignores it).
    reference_image: instruction-style edit of that image (the prompt says what to change,
    the rest is preserved); a list passes several references, in order ("image 1", "image 2").
    Cannot be combined with `image`.
    loras: "name" or "name:weight" entries from the lora folder.
    report: if given, receives sd-cli's lines about applied/skipped LoRA tensors.
    log_path: if given, sd-cli output is written there while it runs.
    on_start: with log_path, receives the sd-cli process so a caller can kill it.
    """
    selected = validate_request(
        prompt, negative_prompt, width, height, steps, cfg_scale, seed,
        image, strength, reference_image, loras,
    )
    if seed is None:
        seed = random.randrange(2**31)

    with tempfile.TemporaryDirectory(prefix="sd_") as tmp:
        out_path = Path(tmp) / "out.png"
        cmd = build_command(
            prompt, negative_prompt, width, height, steps, cfg_scale, seed, out_path,
            image, strength, reference_image, selected,
        )
        with _run_lock:
            try:
                proc = _run(cmd, log_path, on_start)
            except subprocess.TimeoutExpired as e:
                raise SDError(f"sd-cli timed out after {GENERATE_TIMEOUT_S}s") from e
            except OSError as e:
                raise SDError(f"cannot run {cli_path()}: {e}") from e
        if proc.returncode != 0 or not out_path.is_file():
            raise SDError(
                f"sd-cli failed (exit {proc.returncode}):\n{_tail(proc.stdout + proc.stderr)}"
            )
        if selected and report is not None:
            report.extend(lora_report(proc.stdout + "\n" + proc.stderr))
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
