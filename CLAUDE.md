# CLAUDE.md

Purpose of this repo: **set up and maintain** the local MCP server/tooling that lets Claude generate images from chat. The user plans to use SD only through Claude.

## Layout

- `sd_mcp/client.py` - builds and runs the `sd-cli` subprocess (validation, saving). All logic lives here so it is unit-testable.
- `sd_mcp/server.py` - thin MCP wrapper (`generate_image`, `server_status`). Uses `mcp` 2.x: `from mcp.server.mcpserver import MCPServer, Image` (FastMCP no longer exists).
- `tests/` - `pytest` with `subprocess.run` faked. Run: `.venv/Scripts/python.exe -m pytest`.
- `skills/image/SKILL.md` - the `/image` skill (source of truth, tracked here). A small pointer skill at `~/.claude/skills/image/SKILL.md` (outside the repo) tells any chat on this machine to read it. Update it whenever defaults or LoRA guidance change.
- `.mcp.json` - registers the MCP server for Claude Code. `samples/` holds generated images (gitignored).
- `bin/` (stable-diffusion.cpp CUDA build) and `models/` (Qwen-Image-2.1 GGUFs) are gitignored; the README lists exactly what goes in them.

## How generation works

- One-shot, no server: each `generate_image` call spawns `bin/sd-cli.exe`, which loads the model, renders and exits. VRAM is free between calls. Calls are serialized by a lock in `client.py`.
- Local PC: RTX 5070 Ti (16 GB VRAM, compute capability 12.0), ~31 GB RAM, Windows 11.
- Model: Qwen-Image-2.1, diffusion `Q8_0` GGUF + Qwen3-VL-8B `Q8_0` GGUF text encoder + bf16 VAE, all in `models/qwen-image-2.1/`. Chosen (2026-10-31) as the top open-weights model on the Artificial Analysis arena that fits 16 GB. License is non-commercial.
- `--offload-to-cpu` is always passed: weights live in RAM and are moved to the GPU as needed. The log's "VRAM 0.00MB" line at load time is expected, not a sign of CPU fallback.
- Measured: 1024x1024, 30 steps, cfg 6.0 takes ~80 s (about 12 s model load, ~65 s sampling, ~8 s VAE decode).
- Image input: `generate_image(image=<path>, strength=0.75)` is plain img2img (`sd-cli -i --strength`), prompt + starting image; no extra weights needed. Instruction-style edit: `generate_image(reference_image=<path>)` (`sd-cli -r`, "EDIT mode"), prompt says what to change and the rest is preserved. Needs the Qwen3-VL vision projector `mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf` in `models/` (passed as `--llm_vision`; ~45 s at 512x512, 20 steps). `image` and `reference_image` are mutually exclusive. `reference_image` also takes a list (max 4, one `-r` each, in order); the prompt refers to them as "image 1", "image 2". Paths must be absolute (sd-cli runs from `bin/`).
- Sizes must be multiples of 32 (256-2048). Defaults (tuned 2026-12-04): 512x512, **Lightning 4-step LoRA applied automatically (4 steps, CFG 1, ~40 s)**, random seed, euler sampler. `server.generate_image` leaves steps/cfg/loras as `None` and `client.apply_defaults` fills them: omitted `loras` = Lightning; `loras=[]` = none, then 20 steps / CFG 6; explicit values always win.
- **Claude must not override these defaults** (size, steps, cfg, loras) unless the user explicitly asks; that defeats the tuning. For a meme / casual phone-photo look the user asked for, use `loras=["qwen21-lightning-4step", "lbxstyle-qwen-image-2.1-step-1890:0.8"]` with `lbxstyle` leading the prompt.
- Test results behind the defaults: at 512x512 Lightning is ~40 s vs 50-64 s for 20 steps with equal or better quality (meme sign text, watercolor, portrait). Lightning + phone LoRA gave the best casual-photo look at the same speed. The old 8-step LoRA (stacked with the phone LoRA it produced garbage) was removed 2026-12-04; Lightning replaces it.

- LoRAs live in `loras/`; `client.parse_loras` validates `name[:weight]`, and `build_command` adds `<lora:name:weight>` prompt tags plus `--lora-model-dir`.

- MCP generation is asynchronous (`sd_mcp/jobs.py`): `generate_image` returns a job id; check `get_result` after 1 minute, then once a minute until done.

- Before every new job, `sd_mcp/cleanup.py` moves images in `samples/` older than 7 days, plus their finished job `.json`/`.log`, to the Windows Recycle Bin (recoverable). Failures never block a render. `clean_samples(dry_run=True)` previews it.

- `loras/CATALOG.md` holds per-LoRA settings and test notes (max 10 LoRAs); update it whenever a LoRA is added or tested. `list_loras` returns it. The catalog also has a "Sources" table (URL + original file name for every LoRA; keep it complete) and a "Check back for updates" note with a last-checked date: when the user asks about updates, or the date is several months old, re-check the sources for newer versions.

## Gotchas

- **CUDA runtime DLLs are required.** The sd.cpp CUDA zip alone does not include them and this PC has no CUDA toolkit. Without `cudart-sd-bin-win-cu12-x64.zip` unpacked into `bin/`, `ggml-cuda.dll` silently fails to load and sd-cli runs on the CPU at ~270 s per step. Confirm the GPU is in use by looking for `loaded CUDA backend` and `ggml_cuda_init: found 1 CUDA devices` in the output.
- sd-cli prints progress bars with carriage returns; `client._tail` strips them from error messages.
- The PNG's text metadata records the parameters used; `bin/sd-cli.exe --image file.png` prints it.
- The Bash tool runs Git Bash; PowerShell mangles quoting for some commands. Python here is 3.14; the venv is `.venv/` (not committed). Recreate with the README steps.

## Retired: mini02 CPU server

An earlier CPU-only SD-Turbo Docker server on the LAN host `mini02` was torn down on 2026-10-31 (container, image and `/srv/sd` removed). The Docker files are in git history (commit f0917bc) if ever needed. mini02's other containers (`client-*`, `your_majesty-*`, `watchtower`) were deliberately stopped for good with restart policy `no`; do not restart them.
