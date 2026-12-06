"""MCP server exposing the local stable-diffusion.cpp CLI as chat tools."""

import asyncio
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer

from . import cleanup, client, jobs

mcp = MCPServer(
    "stable-diffusion",
    instructions=(
        "Generates images locally with Qwen-Image-2.1 on the RTX 5070 Ti. The generate_image "
        "defaults (size, steps, CFG, Lightning LoRA, random seed) are tuned: do not override them "
        "unless the user explicitly asks. Renders are slow, so "
        "generate_image only queues a background job and returns at once. Call get_result "
        "after 1 minute, then once a minute until done. Jobs run one at a time. "
        "Tested advice on prompting, editing and LoRA stacking is in RECOMMENDATIONS.md at the repo root "
        "(also returned by list_loras); read it before edits, LoRA use or when a result misses the request."
    ),
)


@mcp.tool()
async def generate_image(
    prompt: str,
    negative_prompt: str = "",
    width: int = client.DEFAULT_SIZE,
    height: int = client.DEFAULT_SIZE,
    steps: int | None = None,
    cfg_scale: float | None = None,
    seed: int | None = None,
    count: int = 1,
    image: str | None = None,
    strength: float = client.DEFAULT_STRENGTH,
    reference_image: str | list[str] | None = None,
    loras: list[str] | None = None,
) -> str:
    """Start generating image(s) with Qwen-Image-2.1 in the background.

    Returns immediately with a job id and log path, NOT the image. Generation
    often takes a minute or more: call get_result after 1 minute, then once a
    minute until the job is done.

    USE THE DEFAULTS: leave width, height, steps, cfg_scale and loras unset unless
    the user explicitly asks for something different. The defaults were tuned for
    speed/quality: 512x512 with the Lightning 4-step LoRA (4 steps, CFG 1, ~40 s).
    Do not raise size or steps "for quality" on your own.

    Before edits, LoRA use, or fixing a result that missed the prompt, read
    RECOMMENDATIONS.md (repo root; also returned by list_loras): tested advice on
    prompting, editing and stacking.

    width/height: multiples of 32, 256-2048. Default is 512x512 (fast, low VRAM);
    pass 1024 or more only when the user asks for a larger image.
    steps/cfg_scale: omitted = 4 steps, CFG 1 with the default Lightning LoRA
    (or 20 steps, CFG 6 when loras=[] or Lightning is not listed). Natural-language,
    detailed prompts work best, and the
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

    loras: omit to get the default (Lightning 4-step). Pass [] for no LoRA. A custom
    list REPLACES the default, so include "qwen21-lightning-4step" in it to keep the
    fast mode; for a casual phone-photo / meme look use
    ["qwen21-lightning-4step", "lbxstyle-qwen-image-2.1-step-1890:0.8"] with the
    trigger word `lbxstyle` at the start of the prompt (tested: good). Each entry is "name" or
    "name:weight" (default weight 1.0, range -2 to 2). Call list_loras for the names. Many LoRAs need
    a trigger word in the prompt. The result includes how many LoRA tensors
    sd-cli applied; a partial count means the LoRA is not fully compatible.
    """
    steps, cfg_scale, loras = client.apply_defaults(steps, cfg_scale, loras)
    request = dict(
        prompt=prompt, negative_prompt=negative_prompt, width=width, height=height,
        steps=steps, cfg_scale=cfg_scale, seed=seed, image=image, strength=strength,
        reference_image=reference_image, loras=loras,
    )
    return jobs.describe(jobs.submit(request, count))


@mcp.tool()
async def get_result(job_id: str | None = None) -> list:
    """Status of a generate_image job (the newest if job_id is omitted).

    While queued or running it returns the end of the log; wait 1 minute
    before asking again. When done it returns the saved path(s) and a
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
    trigger words and sources, plus the testing recommendations. Read it before
    choosing a LoRA."""
    names = client.list_loras()
    listing = "\n".join(names) if names else f"no LoRAs in {client.lora_dir()}"
    for path in (client.lora_dir() / "CATALOG.md", client.ROOT / "RECOMMENDATIONS.md"):
        if path.is_file():
            listing += f"\n\n{path}\n{path.read_text(encoding='utf-8')}"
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
