# CLAUDE.md

Purpose of this repo: **set up and maintain** the local MCP server/tooling that lets Claude generate images from chat. The user plans to use SD only through Claude. This file is for building and maintaining the repo; guidance on *using* the tool is in [RECOMMENDATIONS.md](RECOMMENDATIONS.md), which you should read before generating or editing images.

## Documentation map

Keep each kind of information in its own place:
- `RECOMMENDATIONS.md` (repo root): how to use the tool well: defaults rule, image input, polling, prompting/editing advice, which LoRA to pick. New test findings go here as advice, not as a log of the test.
- `loras/CATALOG.md`: deliberately light. The installed LoRAs and what is needed to use them (name, strength, settings, trigger words, usability notes, license) plus a Sources table. No advice or test logs.
- `CLAUDE.md` (this file): building, layout, maintenance rules, gotchas.
- `README.md`: setup, CLI and a reference of what exists.
- `skills/image/SKILL.md`: the `/image` workflow; it defers to RECOMMENDATIONS.md instead of restating findings. A small pointer skill at `~/.claude/skills/image/SKILL.md` (outside the repo) tells any chat on this machine to read it.

Pointers to RECOMMENDATIONS.md exist in the MCP server instructions and `generate_image` docstring (`server.py`), in `list_loras` (which returns CATALOG.md and RECOMMENDATIONS.md), in SKILL.md and in the README. Keep them when editing. When the defaults change, update `client.py`, the server docstrings, RECOMMENDATIONS.md, SKILL.md and the README together.

## Layout

- `sd_mcp/client.py` - builds and runs the `sd-cli` subprocess (validation, defaults, saving). All logic lives here so it is unit-testable.
- `sd_mcp/server.py` - thin MCP wrapper (tools: `generate_image`, `get_result`, `cancel_job`, `list_loras`, `clean_samples`, `server_status`). Uses `mcp` 2.x: `from mcp.server.mcpserver import MCPServer, Image` (FastMCP no longer exists).
- `sd_mcp/jobs.py` - background job queue and state files in `samples/jobs/`; `sd_mcp/cleanup.py` - Recycle Bin cleanup; `sd_mcp/cli.py` + `sd.cmd` - foreground command line sharing the client's defaults.
- `tests/` - `pytest` with `subprocess.run` faked. Run: `.venv/Scripts/python.exe -m pytest`.
- `.mcp.json` - registers the MCP server for Claude Code. `samples/` holds generated images (gitignored).
- `bin/` (stable-diffusion.cpp CUDA build), `models/` (Qwen-Image-2.1 GGUFs) and `loras/*.safetensors` are gitignored; the README lists exactly what goes in `bin/` and `models/`.

## How generation works

- One-shot, no server: each `generate_image` call spawns `bin/sd-cli.exe`, which loads the model, renders and exits. VRAM is free between calls. Calls are serialized by a lock in `client.py`.
- Local PC: RTX 5070 Ti (16 GB VRAM, compute capability 12.0), ~31 GB RAM, Windows 11.
- Model: Qwen-Image-2.1, diffusion `Q8_0` GGUF + Qwen3-VL-8B `Q8_0` GGUF text encoder + bf16 VAE, all in `models/qwen-image-2.1/`. Chosen (2026-10-31) as the top open-weights model on the Artificial Analysis arena that fits 16 GB. License is non-commercial.
- `--offload-to-cpu` is always passed: weights live in RAM and are moved to the GPU as needed. The log's "VRAM 0.00MB" line at load time is expected, not a sign of CPU fallback.
- Image input uses `sd-cli -i --strength` (img2img) and `sd-cli -r` ("EDIT mode", one `-r` per reference, max 4, in order). Edit mode needs the Qwen3-VL vision projector `mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf` in `models/` (passed as `--llm_vision`). sd-cli runs from `bin/`, so paths must be absolute.
- Defaults live in `client.py`: `server.generate_image` leaves steps/cfg/loras as `None` and `client.apply_defaults` fills them (omitted `loras` = Lightning; `loras=[]` = none, then 20 steps / CFG 6; explicit values win).
- `client.safe_seed` moves the seed when it matches the seed of a source image (read from the file name), because reusing it degrades edits.
- LoRAs live in `loras/`; `client.parse_loras` validates `name[:weight]`, and `build_command` adds `<lora:name:weight>` prompt tags plus `--lora-model-dir`.
- MCP generation is asynchronous (`sd_mcp/jobs.py`); a job is lost if the server stops.
- Before every new job, `sd_mcp/cleanup.py` moves images in `samples/` older than 7 days, plus their finished job `.json`/`.log`, to the Windows Recycle Bin (recoverable). Failures never block a render. `clean_samples(dry_run=True)` previews it.

## LoRA maintenance

- Keep at most 10 curated LoRAs (file size).
- When adding one: add its row to the catalog's Quick pick, Usage notes and Sources tables (URL + original file name; record the original name before renaming the file); check the "LoRA tensors have been applied" line in the result, since a partial count means poor compatibility; put test findings in RECOMMENDATIONS.md. When deleting one, remove its rows. Update "Slots used" in the catalog.
- Updates: LoRAs for Qwen-Image-2.1 are new and several are early versions (`v0.1`, step checkpoints, "exact-r80"). When the user asks about updates, or the catalog's "Last checked" date is several months old, open each source and look for newer versions, better checkpoints, fixes or new LoRAs worth a slot. Update the date afterwards and say what changed and whether we switched.

## Gotchas

- **CUDA runtime DLLs are required.** The sd.cpp CUDA zip alone does not include them and this PC has no CUDA toolkit. Without `cudart-sd-bin-win-cu12-x64.zip` unpacked into `bin/`, `ggml-cuda.dll` silently fails to load and sd-cli runs on the CPU at ~270 s per step. Confirm the GPU is in use by looking for `loaded CUDA backend` and `ggml_cuda_init: found 1 CUDA devices` in the output.
- sd-cli prints progress bars with carriage returns; `client._tail` strips them from error messages.
- The Bash tool runs Git Bash; PowerShell mangles quoting for some commands. Python here is 3.14; the venv is `.venv/` (not committed). Recreate with the README steps.
- After code changes to `sd_mcp/`, the MCP server must be restarted (restart Claude) to pick them up.

## Retired: mini02 CPU server

An earlier CPU-only SD-Turbo Docker server on the LAN host `mini02` was torn down on 2026-10-31 (container, image and `/srv/sd` removed). The Docker files are in git history (commit f0917bc) if ever needed. mini02's other containers (`client-*`, `your_majesty-*`, `watchtower`) were deliberately stopped for good with restart policy `no`; do not restart them.
