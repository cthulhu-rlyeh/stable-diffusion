---
name: image
description: Generate or edit images locally with the stable-diffusion MCP (Qwen-Image-2.1 on the RTX 5070 Ti). Use when the user asks for an image, picture, meme, illustration, photo, or to edit/restyle an existing image, or types /image.
---

# /image: local image generation

Source of truth lives in the repo at `C:\projects\stable-diffusion\skills\image\SKILL.md` (tracked in git). The MCP tools are `generate_image`, `get_result`, `cancel_job`, `list_loras`, `clean_samples`, `server_status` (server `stable-diffusion`; load deferred tools with ToolSearch if needed).

## The one rule: use the defaults

Call `generate_image` with the prompt only. **Leave width, height, steps, cfg_scale, loras and seed unset** unless the user explicitly asks for something different (e.g. "make it 1024", "use the anime LoRA", "seed 42"). The defaults were tuned: 512x512, Lightning 4-step LoRA applied automatically (4 steps, CFG 1), random seed, about 40 s. Do not raise size or steps "for quality".

If the user passes `/image <text>`, treat the text as the request and write a good prompt from it.

## Workflow

0. For anything beyond a plain one-shot prompt (edits, stacking LoRAs, specific looks, fixing a miss), read `C:\projects\stable-diffusion\RECOMMENDATIONS.md` first: tested advice on prompting, editing and LoRAs. It is also returned by `list_loras`.

1. Write a detailed natural-language prompt: subject, setting, lighting, style. Put any text to render in double quotes; the model spells it well.
2. Call `generate_image` (returns a job id immediately; jobs run one at a time).
3. Call `get_result` after 1 minute, then once a minute until done. Do not poll faster. For several images queue them all, then check.
4. Show the result and give the saved path (under `samples/`). Report the seed so it can be reproduced. Images older than 7 days are recycled automatically. **Always share the image itself in the chat** (e.g. `SendUserFile` with `display: "render"`, or return it inline), never just a path or link: the session may be remote, where the user cannot open a local path.
5. **Check the result against the request.** Renders are cheap (~40 s), so look at the returned image and compare it with what the user actually asked for: every subject present, the action or spatial relationship right (e.g. "riding", "holding", "on top of"), requested text spelled correctly, style and mood as intended. Say plainly in one or two sentences what matched and what missed. If something is off, **offer a revised prompt** (show it, with what you changed and why) and ask whether to run it; do not silently re-render, and do not change size/steps/LoRAs to fix it. If it matches, just present it. Typical misses at 4 steps are spatial relations (subjects standing side by side instead of one on the other), counts, and long text; fix by stating the relationship explicitly ("the pony sits on top of the elephant's back, its hooves on the elephant's shoulders"), simplifying the prompt, or reordering so the key action comes first. Same-seed re-runs with a new prompt are fine when comparing, but default to a random seed.
6. Variations: `count` (1-4, consecutive seeds) gives similar framing, so change the prompt wording for real variety.

## When the user asks for something specific

- **Larger image:** set width/height (multiples of 32, 256-2048). With Lightning, 1024x1024 costs only ~5 s more than 512.
- **Meme / casual phone-photo look:** `loras=["qwen21-lightning-4step", "lbxstyle-qwen-image-2.1-step-1890:0.8"]` and start the prompt with `lbxstyle.` A custom `loras` list replaces the default, so keep Lightning in it.
- **No LoRA / classic quality mode:** `loras=[]` gives 20 steps, CFG 6.
- **Other LoRAs:** call `list_loras` first; it returns `loras/CATALOG.md` (per-LoRA settings, triggers) and `RECOMMENDATIONS.md` (testing advice). Lightning stacks fine with the phone, Fusal, Consistency and Omni LoRAs.
- **Edit an existing image** (keep it recognisable): `reference_image=<absolute path>` (or a list of up to 4; prompt says "image 1", "image 2"); the prompt states the change only. Never reuse the source image's seed.
- **Restyle / loosely inspired by an image (img2img):** `image=<absolute path>`, `strength` 0.3 stays close, 0.75 default, 1.0 ignores it; match width/height to the image's aspect ratio. Weak at large mood changes; prefer edit mode for those.
- Paths must be absolute.

## Troubleshooting

- `server_status` checks that `sd-cli.exe` and the model files are present. After code changes to `sd_mcp/`, the MCP server must be restarted (restart Claude) to pick them up.
- A CUDA "shared object initialization failed" error usually means another program (a game) is holding VRAM; retry after closing it.
- Hard to fix: if a job runs far longer than ~2 minutes at 512x512, `cancel_job` it and retry.
