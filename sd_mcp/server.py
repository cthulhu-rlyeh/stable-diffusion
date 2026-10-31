"""MCP server exposing the stable-diffusion.cpp instance as chat tools."""

import asyncio

from mcp.server.mcpserver import Image, MCPServer

from . import client

mcp = MCPServer(
    "stable-diffusion",
    instructions=(
        "Generates images on a CPU-only SD-Turbo server. Each 512x512 image takes "
        "roughly 30-45 seconds; generate one at a time."
    ),
)


@mcp.tool()
async def generate_image(
    prompt: str,
    negative_prompt: str = "",
    width: int = 512,
    height: int = 512,
    steps: int = 4,
    seed: int | None = None,
    count: int = 1,
) -> list:
    """Generate image(s) with SD-Turbo and save them locally.

    width/height: multiples of 64, 256-1024 (512 is the model's native size;
    larger is much slower). steps: 1-4 is typical for a turbo model. seed:
    omit for random; the seed used is reported so results can be reproduced.
    count: 1-4 images, generated sequentially with consecutive seeds.
    """
    if not 1 <= count <= 4:
        raise ValueError("count must be between 1 and 4")
    results: list = []
    lines = []
    for i in range(count):
        s = None if seed is None else seed + i
        png, used = await asyncio.to_thread(
            client.generate, prompt, negative_prompt, width, height, steps, s
        )
        path = client.save(png, prompt, used)
        lines.append(f"{path} (seed {used})")
        results.append(Image(data=png, format="png"))
    return ["\n".join(lines), *results]


@mcp.tool()
async def server_status() -> str:
    """Check whether the Stable Diffusion server is reachable."""
    return await asyncio.to_thread(client.status)


if __name__ == "__main__":
    mcp.run()
