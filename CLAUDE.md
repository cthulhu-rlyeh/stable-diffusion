# CLAUDE.md

Purpose of this repo: **set up and maintain** (1) the self-hosted Stable Diffusion server and (2) the local MCP server/tooling that lets Claude generate images from chat. The user plans to use SD only through Claude.

## Layout

- `server/` - source of truth for the deployed `Dockerfile`, `compose.yaml`, `.env.example`. After editing, copy to the host (see Deploy).
- `sd_mcp/client.py` - HTTP client (request building, validation, saving). All logic lives here so it is unit-testable.
- `sd_mcp/server.py` - thin MCP wrapper (`generate_image`, `server_status`). Uses `mcp` 2.x: `from mcp.server.mcpserver import MCPServer, Image` (FastMCP no longer exists).
- `tests/` - `pytest` with a fake local HTTP server. Run: `.venv/Scripts/python.exe -m pytest`.
- `.mcp.json` - registers the MCP server for Claude Code. `samples/` holds generated images (gitignored).

## The server (host `mini02`)

- Reach it: `ssh cthulhu@192.168.4.29` (key auth, passwordless sudo, member of `docker` group). LAN IP is DHCP-assigned and may change; if it does, find it via `~/.ssh/known_hosts`/`arp -a` and update `SD_URL` in `.mcp.json` and `sd_mcp/client.py`.
- Hardware: Ryzen 7 5700U (8c/16t), 30 GB RAM, **no usable GPU**, so CPU-only. Do not suggest SDXL/Flux here; those belong on the user's local PC (RTX 5070 Ti, 16 GB), which is the planned migration path if more power is needed.
- App dir: `/srv/sd` (`/srv` -> `/mnt/srv`, a separate 916 GB drive `/dev/sda1`; the root volume is only ~98 GB).
- Container `sd`, image `sd-cpp:local`, built from source (stable-diffusion.cpp master) by `server/Dockerfile`. Runs `sd-server` on port 7860, no auth (LAN only). Capped at 14 GB RAM / 8 CPUs.
- Model: `/srv/sd/models/sd_turbo-f16-q8_0.gguf` (from `Green-Sky/SD-Turbo-GGUF` on Hugging Face), selected by `MODEL` in `/srv/sd/.env`.
- Server-side defaults in `compose.yaml`: `--steps 4 --cfg-scale 1.0`. These matter: the sd-server defaults (20 steps, CFG 7) take ~4 min/image vs ~35-45 s. A 512x512 image takes ~30-45 s; requests are processed one at a time.
- Docker's data root was moved to `/mnt/srv/docker` (`/etc/docker/daemon.json`). The old `/var/lib/docker` was deleted afterwards (2026-10-31), so the root volume is no longer holding Docker data.
- The host's older containers (`client-*`, `your_majesty-*`, `watchtower`) were deliberately stopped for good with restart policy `no`. Do not restart them. Their data was kept, not deleted.

## API quirks (verified empirically)

- Endpoint: `POST /v1/images/generations` with `response_format: "b64_json"`.
- Per-request overrides go in the prompt inside `<sd_cpp_extra_args>{json}</sd_cpp_extra_args>`.
  - `seed` and `negative_prompt` work at top level.
  - Steps must be nested: `{"sample_params": {"sample_steps": N}}`. A top-level `steps`/`sample_steps` is silently ignored.
- The PNG's text metadata records the actual steps/CFG/seed used; check it (`strings file.png | grep Steps`) to confirm overrides took effect.

## Deploy / maintain

Update the running server after editing `server/`:

```bash
scp server/Dockerfile server/compose.yaml cthulhu@192.168.4.29:/srv/sd/
ssh cthulhu@192.168.4.29 'cd /srv/sd && docker compose up -d --build && docker logs --tail 20 sd'
```

Add a model: download into `/srv/sd/models/`, set `MODEL=/models/<file>` in `/srv/sd/.env`, `docker compose up -d`. Check `docker logs sd` for the "Version:" line and that it reached "listening on".

## Gotchas for this environment

- The Bash tool runs Git Bash; PowerShell mangles quoting for remote commands. For anything non-trivial, write a script and pipe it: `ssh cthulhu@HOST 'bash -s' < script.sh`.
- Do not wait on a process with `pgrep -f "<cmd>"` over ssh; it matches its own command line and loops forever. Use `pgrep -x <name>`.
- Long remote jobs: background them with `setsid nohup ... > log 2>&1 < /dev/null &` and poll the log.
- Python here is 3.14; the venv is `.venv/` (not committed). Recreate with the README steps.
