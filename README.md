# stable-diffusion

A small MCP server so Claude can generate images from chat using a local [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) build and Qwen-Image-2.1 on the local GPU. Generation is one-shot: each call spawns `sd-cli`, which loads the model, renders and exits, so nothing stays resident between requests.

- `sd_mcp/client.py` - builds and runs the `sd-cli` command, validates input, applies defaults, saves images.
- `sd_mcp/server.py` - MCP wrapper (tools `generate_image`, `get_result`, `cancel_job`, `list_loras`, `clean_samples`, `server_status`).
- `sd_mcp/jobs.py`, `sd_mcp/cleanup.py`, `sd_mcp/cli.py` - background jobs, Recycle Bin cleanup, the `sd` command line.
- `loras/` - LoRA files (gitignored) and `CATALOG.md`, the list of installed LoRAs and how to use them.
- `RECOMMENDATIONS.md` - tested advice for using the tool (defaults, prompting, editing, LoRAs). `CLAUDE.md` - notes for maintaining the repo.
- `tests/` - unit tests for the client (`pytest`, no GPU needed; `subprocess.run` is faked).
- `bin/`, `models/` - the sd.cpp binary and model files (gitignored, see below).

Tested advice on using the tool (defaults, prompting, editing, LoRAs) is in [RECOMMENDATIONS.md](RECOMMENDATIONS.md).

## Command line

`sd.cmd` runs the same generator as the MCP tool (`sd_mcp/cli.py` calls `client.generate`/`client.save`, and shares its defaults), so it works from any terminal:

```bat
C:\projects\stable-diffusion\sd.cmd "a red fox in snow" -W 1536 -H 1024 --count 2
C:\projects\stable-diffusion\sd.cmd --status
```

Flags: `-n` negative prompt, `-W`/`-H` size, `--steps`, `--cfg`, `-s` seed, `-c` count, `-i` starting image (img2img) with `--strength` 0-1 (default 0.75), `-r` reference image to edit (prompt says what to change; the rest is kept; repeat `-r` for up to 4 references, which the prompt calls "image 1", "image 2"). Images land in `samples/` and the paths are printed. Add the repo folder to `PATH` to just type `sd`.

## LoRAs

Put LoRA files in `loras/` (gitignored; override with `SD_LORA_DIR`; see `loras/README.md` and `loras/CATALOG.md`). Select them with `generate_image(loras=["name:0.8"])` or `sd "prompt" -l name:0.8` (repeatable), and list them with the `list_loras` tool or `sd --list-loras`. The output reports how many LoRA tensors `sd-cli` applied.

## Background jobs

The MCP `generate_image` tool queues a job and returns at once; `get_result` returns status, the log tail or the images. State and logs are in `samples/jobs/`. `cancel_job` stops a queued or running job. A job is lost if the server stops. Before each new job, images and finished job files older than 7 days are moved to the Recycle Bin (`clean_samples` tool; `dry_run` previews). The `sd` command still runs in the foreground.

## Local setup

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest
```

`.mcp.json` registers the MCP server for Claude Code in this directory. Optional environment variables:
`SD_CLI` (default `bin/sd-cli.exe`), `SD_MODEL_DIR` (default `models/qwen-image-2.1`), `SD_OUTPUT_DIR` (default `samples/`) and `SD_LORA_DIR` (default `loras/`).

## Binary and models

From the [stable-diffusion.cpp releases](https://github.com/leejet/stable-diffusion.cpp/releases) (tested with `master-1030-0a06712`), unzip into `bin/`:

- `sd-master-<hash>-bin-win-cuda12-x64.zip`
- `cudart-sd-bin-win-cu12-x64.zip` (CUDA runtime DLLs; without them the CUDA backend silently fails to load and sd-cli falls back to the CPU)

Download into `models/qwen-image-2.1/`:

- `qwen_image_2.1-Q8_0.gguf` from `leejet/Qwen-Image-2.1-GGUF`
- `Qwen3VL-8B-Instruct-Q8_0.gguf` from `Qwen/Qwen3-VL-8B-Instruct-GGUF`
- `qwen_image_2.1_vae_bf16.safetensors` from `Comfy-Org/Qwen-Image-2.1` (`vae/`)
- `mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf` from `Qwen/Qwen3-VL-8B-Instruct-GGUF` (vision projector; only needed for `-r` / `reference_image` edits)

Qwen-Image-2.1 is released under a non-commercial research license.
