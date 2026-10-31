"""HTTP client for the stable-diffusion.cpp server (OpenAI-compatible images API)."""

import base64
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = "http://192.168.4.29:7860"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "samples"
GENERATE_TIMEOUT_S = 900


class SDError(RuntimeError):
    pass


def base_url() -> str:
    return os.environ.get("SD_URL", DEFAULT_URL).rstrip("/")


def output_dir() -> Path:
    return Path(os.environ.get("SD_OUTPUT_DIR", DEFAULT_OUTPUT_DIR))


def build_prompt(prompt: str, negative_prompt: str, seed: int, steps: int) -> str:
    """Embed per-request overrides in the prompt.

    sd-server reads them from an <sd_cpp_extra_args> JSON tag. Steps must be
    nested under sample_params; a top-level "steps" key is silently ignored.
    """
    extra: dict = {"seed": seed, "sample_params": {"sample_steps": steps}}
    if negative_prompt:
        extra["negative_prompt"] = negative_prompt
    return f"{prompt}<sd_cpp_extra_args>{json.dumps(extra)}</sd_cpp_extra_args>"


def validate_size(width: int, height: int) -> str:
    for name, v in (("width", width), ("height", height)):
        if not 256 <= v <= 1024 or v % 64:
            raise SDError(f"{name}={v}: must be a multiple of 64 between 256 and 1024")
    return f"{width}x{height}"


def slug(text: str, limit: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit] or "image"


def generate(
    prompt: str,
    negative_prompt: str = "",
    width: int = 512,
    height: int = 512,
    steps: int = 4,
    seed: int | None = None,
) -> tuple[bytes, int]:
    """Generate one image. Returns (png_bytes, seed_used)."""
    if not prompt.strip():
        raise SDError("prompt is empty")
    if not 1 <= steps <= 20:
        raise SDError(f"steps={steps}: must be between 1 and 20")
    if seed is None:
        seed = random.randrange(2**31)
    body = {
        "prompt": build_prompt(prompt, negative_prompt, seed, steps),
        "n": 1,
        "size": validate_size(width, height),
        "response_format": "b64_json",
    }
    req = urllib.request.Request(
        f"{base_url()}/v1/images/generations",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=GENERATE_TIMEOUT_S) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise SDError(f"server returned HTTP {e.code}: {e.read()[:300].decode(errors='replace')}") from e
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise SDError(f"cannot reach {base_url()}: {e}") from e
    try:
        return base64.b64decode(data["data"][0]["b64_json"]), seed
    except (KeyError, IndexError, ValueError) as e:
        raise SDError(f"unexpected response shape: {str(data)[:200]}") from e


def save(png: bytes, prompt: str, seed: int) -> Path:
    out = output_dir()
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{time.strftime('%Y%m%d-%H%M%S')}_s{seed}_{slug(prompt)}.png"
    path.write_bytes(png)
    return path


def status(timeout: float = 5) -> str:
    """One-line health summary; never raises."""
    try:
        with urllib.request.urlopen(base_url() + "/", timeout=timeout) as r:
            return f"{base_url()} is up (HTTP {r.status})"
    except Exception as e:  # noqa: BLE001 - report any failure as status text
        return f"{base_url()} is DOWN: {e}"
