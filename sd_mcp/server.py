"""MCP server exposing the local stable-diffusion.cpp CLI as chat tools."""

import asyncio
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer

from . import cleanup, client, jobs

mcp = MCPServer(
    "stable-diffusion",
    instructions=(
        "Generates images locally with Qwen-Image-2.1 on the RTX 5070 Ti. Renders are slow, so "
        "generate_image only queues a background job and returns at once. Do not poll: call "
        "get_result no sooner than 5 minutes later. Jobs run one at a time."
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
    reference_image: str | list[str] | None = None,
    loras: list[str] | None = None,
) -> str:
    """Start generating image(s) with Qwen-Image-2.1 in the background.

    Returns immediately with a job id and log path, NOT the image. Generation
    takes several minutes: call get_result no sooner than 5 minutes later.

    width/height: multiples of 32, 256-2048. Default is 512x512 (fast, low VRAM);
    pass 1024 or more only when a larger image is wanted (slower, more VRAM).
    steps: default 20; 20-40 is typical. cfg_scale: prompt
    adherence, around 4-7. Natural-language, detailed prompts work best, and the
    model renders text in images well. seed: omit for random; the seed used is
    reported so results can be reproduced. count: 1-4 images, generated
    sequentially with consecutive seeds.

    image: optional absolute local path (e.g. a file from a previous call) used
    as the starting point (img2img). The prompt describes the desired result.
    strength 0-1 is how far the result may depart from the image (0.3 stays
    close, 0.75 default, 1.0 ignores it). Set width/height to the image's
    aspect ratio to avoid distortion.

    reference_image: absolute local path (or a list of up to 4) to EDIT: the prompt states the change
    ("add a sun and clouds to the sky, keep the house unchanged") and the rest
    of the image is preserved. Several paths are passed in order and the prompt can
    refer to them as "image 1", "image 2" (e.g. "put the person from
    image 1 in the room of image 2"). Use this rather than `image` when the
    picture should stay recognisably the same. Not combinable with `image`; strength
    is ignored.

    loras: optional LoRAs to apply, each "name" or "name:weight" (default
    weight 1.0, range -2 to 2). Call list_loras for the names. Many LoRAs need
    a trigger word in the prompt. The result includes how many LoRA tensors
    sd-cli applied; a partial count means the LoRA is not fully compatible.
    """
    request = dict(
        prompt=prompt, negative_prompt=negative_prompt, width=width, height=height,
        steps=steps, cfg_scale=cfg_scale, seed=seed, image=image, strength=strength,
        reference_image=reference_image, loras=loras,
    )
    return jobs.describe(jobs.submit(request, count))


@mcp.tool()
async def get_result(job_id: str | None = None) -> list:
    """Status of a generate_image job (the newest if job_id is omitted).

    While queued or running it returns the end of the log; wait at least 5
    minutes before asking again. When done it returns the saved path(s) and a
    small JPEG thumbnail of each.
    """
    job = await asyncio.to_thread(jobs.get, job_id)
    results: list = [jobs.describe(job)]
    for item in job["images"]:
        path = Path(item["path"])
        if job["status"] == "done" and path.is_file():
            results.append(Image(data=client.thumbnail(path.read_bytes()), format="jpeg"))
    return results


@mcp.tool()
async def cancel_job(job_id: str) -> str:
    """Stop a queued or running generate_image job and kill its render."""
    return jobs.describe(await asyncio.to_thread(jobs.cancel, job_id))


@mcp.tool()
async def list_loras() -> str:
    """List the LoRAs available to generate_image, with the catalog of settings,
    trigger words and test notes. Read it before choosing a LoRA."""
    names = client.list_loras()
    listing = "\n".join(names) if names else f"no LoRAs in {client.lora_dir()}"
    catalog = client.lora_dir() / "CATALOG.md"
    if catalog.is_file():
        listing += f"\n\n{catalog}\n{catalog.read_text(encoding='utf-8')}"
    return listing


@mcp.tool()
async def clean_samples(dry_run: bool = False) -> str:
    """Move images older than 7 days, and their finished job files and logs, to the
    Recycle Bin (recoverable until it is emptied). This already runs before every
    new job; call it to preview with dry_run=True or to run it on demand."""
    return await asyncio.to_thread(cleanup.clean, dry_run)


@mcp.tool()
async def server_status() -> str:
    """Check that the local sd-cli binary and model files are in place."""
    return await asyncio.to_thread(client.status)


if __name__ == "__main__":
    mcp.run()
