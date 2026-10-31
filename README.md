# stable-diffusion

A self-hosted Stable Diffusion server plus a small MCP server so Claude can generate images from chat.

- `server/` - Dockerfile and compose file for [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) (CPU-only). Deployed to `/srv/sd` on the host `mini02`.
- `sd_mcp/` - MCP server (`generate_image`, `server_status`) that calls the server's OpenAI-compatible API.
- `tests/` - unit tests for the client (`pytest`).

## Local setup

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest
```

`.mcp.json` registers the MCP server for Claude Code in this directory. Configuration is by environment variable:
`SD_URL` (default `http://192.168.4.29:7860`) and `SD_OUTPUT_DIR` (default `./samples`).

## Server deploy

On the host, in `/srv/sd`: copy `server/Dockerfile` and `server/compose.yaml` there, put a model in `models/`, create `.env` from `server/.env.example`, then `docker compose up -d --build`. See `CLAUDE.md` for details and gotchas.
