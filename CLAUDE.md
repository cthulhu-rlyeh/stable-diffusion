# CLAUDE.md

Purpose of this repo: **set up and maintain** the local MCP server/tooling that lets Claude generate images from chat. The user plans to use SD only through Claude.

## Layout

- `sd_mcp/client.py` - builds and runs the `sd-cli` subprocess (validation, saving). All logic lives here so it is unit-testable.
- `sd_mcp/server.py` - thin MCP wrapper (`generate_image`, `server_status`). Uses `mcp` 2.x: `from mcp.server.mcpserver import MCPServer, Image` (FastMCP no longer exists).
- `tests/` - `pytest` with `subprocess.run` faked. Run: `.venv/Scripts/python.exe -m pytest`.
- `.mcp.json` - registers the MCP server for Claude Code. `samples/` holds generated images (gitignored).
- `bin/` (stable-diffusion.cpp CUDA build) and `models/` (Qwen-Image-2.1 GGUFs) are gitignored; the README lists exactly what goes in them.

## How generation works

- One-shot, no server: each `generate_image` call spawns `bin/sd-cli.exe`, which loads the model, renders and exits. VRAM is free between calls. Calls are serialized by a lock in `client.py`.
- Local PC: RTX 5070 Ti (16 GB VRAM, compute capability 12.0), ~31 GB RAM, Windows 11.
- Model: Qwen-Image-2.1, diffusion `Q8_0` GGUF + Qwen3-VL-8B `Q8_0` GGUF text encoder + bf16 VAE, all in `models/qwen-image-2.1/`. Chosen (2026-10-31) as the top open-weights model on the Artificial Analysis arena that fits 16 GB. License is non-commercial.
- `--offload-to-cpu` is always passed: weights live in RAM and are moved to the GPU as needed. The log's "VRAM 0.00MB" line at load time is expected, not a sign of CPU fallback.
- Measured: 1024x1024, 30 steps, cfg 6.0 takes ~80 s (about 12 s model load, ~65 s sampling, ~8 s VAE decode).
- Image input: `generate_image(image=<path>, strength=0.75)` is plain img2img (`sd-cli -i --strength`), prompt + starting image; no extra weights needed. Instruction-style edit: `generate_image(reference_image=<path>)` (`sd-cli -r`, "EDIT mode"), prompt says what to change and the rest is preserved. Needs the Qwen3-VL vision projector `mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf` in `models/` (passed as `--llm_vision`; ~45 s at 512x512, 20 steps). `image` and `reference_image` are mutually exclusive. `reference_image` also takes a list (max 4, one `-r` each, in order); the prompt refers to them as "image 1", "image 2". Paths must be absolute (sd-cli runs from `bin/`).
- Sizes must be multiples of 32 (256-2048). Defaults: 512x512, 20 steps, cfg 6.0, euler sampler (small by default; pass larger sizes only when asked).

- LoRAs live in `loras/`; `client.parse_loras` validates `name[:weight]`, and `build_command` adds `<lora:name:weight>` prompt tags plus `--lora-model-dir`.

- MCP generation is asynchronous (`sd_mcp/jobs.py`): `generate_image` returns a job id; wait at least 5 minutes before `get_result`.

- Before every new job, `sd_mcp/cleanup.py` moves images in `samples/` older than 7 days, plus their finished job `.json`/`.log`, to the Windows Recycle Bin (recoverable). Failures never block a render. `clean_samples(dry_run=True)` previews it.

- `loras/CATALOG.md` holds per-LoRA settings and test notes (max 10 LoRAs); update it whenever a LoRA is added or tested. `list_loras` returns it.

## Gotchas

- **CUDA runtime DLLs are required.** The sd.cpp CUDA zip alone does not include them and this PC has no CUDA toolkit. Without `cudart-sd-bin-win-cu12-x64.zip` unpacked into `bin/`, `ggml-cuda.dll` silently fails to load and sd-cli runs on the CPU at ~270 s per step. Confirm the GPU is in use by looking for `loaded CUDA backend` and `ggml_cuda_init: found 1 CUDA devices` in the output.
- sd-cli prints progress bars with carriage returns; `client._tail` strips them from error messages.
- The PNG's text metadata records the parameters used; `bin/sd-cli.exe --image file.png` prints it.
- The Bash tool runs Git Bash; PowerShell mangles quoting for some commands. Python here is 3.14; the venv is `.venv/` (not committed). Recreate with the README steps.

## Retired: mini02 CPU server

An earlier CPU-only SD-Turbo Docker server on the LAN host `mini02` was torn down on 2026-10-31 (container, image and `/srv/sd` removed). The Docker files are in git history (commit f0917bc) if ever needed. mini02's other containers (`client-*`, `your_majesty-*`, `watchtower`) were deliberately stopped for good with restart policy `no`; do not restart them.
