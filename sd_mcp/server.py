"""MCP server exposing the local stable-diffusion.cpp CLI as chat tools."""

import asyncio

from mcp.server.mcpserver import Image, MCPServer

from . import client

mcp = MCPServer(
    "stable-diffusion",
    instructions=(
        "Generates images locally with Qwen-Image-2.1 on the RTX 5070 Ti, one-shot per call "
        "(the model loads, renders and exits). A 1024x1024 image at 30 steps takes about "
        "90 seconds; larger sizes take longer. Generate one at a time."
    ),
)


@mcp.tool()
async def generate_image(
    prompt: str,
    negative_prompt: str = "",
    width: int = client.DEFAULT_SIZE,
    height: int = client.DEFAULT_SIZE,
    steps: int = client.DEFAULT_STEPS,
    cfg_scale: float = client.DEFAULT_CFG,
    seed: int | None = None,
    count: int = 1,
    image: str | None = None,
    strength: float = client.DEFAULT_STRENGTH,
    reference_image: str | None = None,
) -> list:
    """Generate image(s) with Qwen-Image-2.1 and save them locally.

    Returns the saved full-size file path(s) plus a small JPEG thumbnail of each
    (the full PNG is too large to return inline).

    width/height: multiples of 32, 256-2048 (1024x1024 is the sweet spot; larger
    is slower and uses more VRAM). steps: 20-40 is typical. cfg_scale: prompt
    adherence, around 4-7. Natural-language, detailed prompts work best, and the
    model renders text in images well. seed: omit for random; the seed used is
    reported so results can be reproduced. count: 1-4 images, generated
    sequentially with consecutive seeds.

    image: optional absolute local path (e.g. a file from a previous call) used
    as the starting point (img2img). The prompt describes the desired result.
    strength 0-1 is how far the result may depart from the image (0.3 stays
    close, 0.75 default, 1.0 ignores it). Set width/height to the image's
    aspect ratio to avoid distortion.

    reference_image: absolute local path to EDIT: the prompt states the change
    ("add a sun and clouds to the sky, keep the house unchanged") and the rest
    of the image is preserved. Use this rather than `image` when the picture
    should stay recognisably the same. Not combinable with `image`; strength
    is ignored.
    """
    if not 1 <= count <= 4:
        raise ValueError("count must be between 1 and 4")
    results: list = []
    lines = []
    for i in range(count):
        s = None if seed is None else seed + i
        png, used = await asyncio.to_thread(
            client.generate, prompt, negative_prompt, width, height, steps, cfg_scale, s,
            image, strength, reference_image,
        )
        path = client.save(png, prompt, used)
        lines.append(f"{path} (seed {used})")
        results.append(Image(data=client.thumbnail(png), format="jpeg"))
    return ["\n".join(lines), *results]


@mcp.tool()
async def server_status() -> str:
    """Check that the local sd-cli binary and model files are in place."""
    return await asyncio.to_thread(client.status)


if __name__ == "__main__":
    mcp.run()
