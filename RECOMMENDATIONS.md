# Image generation recommendations

How to get good results from the image tool in this repo (Qwen-Image-2.1 via the `stable-diffusion` MCP server): defaults, image input, prompting, editing and which LoRA to pick, from testing. LoRA settings, trigger words and licenses are in [loras/CATALOG.md](loras/CATALOG.md).

## Defaults and usage

**Do not override the defaults** (size, steps, cfg, loras) unless the user explicitly asks; that defeats the tuning (2026-12-04).
- Defaults: 512x512, Lightning 4-step LoRA applied automatically (4 steps, CFG 1, ~40 s), random seed, euler sampler. Sizes must be multiples of 32 (256-2048).
- Leave `steps`, `cfg_scale` and `loras` unset: omitted `loras` means Lightning; `loras=[]` means no LoRA, which then uses 20 steps / CFG 6. Explicit values always win. A custom `loras` list replaces the default, so list Lightning first to keep the fast mode.
- Meme / casual phone-photo look: `loras=["qwen21-lightning-4step", "lbxstyle-qwen-image-2.1-step-1890:0.8"]` with `lbxstyle` leading the prompt.

**Image input**
- img2img: `generate_image(image=<path>, strength=0.75)`; prompt plus starting image, no extra weights. Strength 0.3 stays close, 1.0 ignores the image; match width/height to its aspect ratio.
- Edit: `generate_image(reference_image=<path>)`; the prompt says what to change and the rest is preserved (~45 s at 512x512, 20 steps). Takes a list of up to 4 paths; the prompt calls them "image 1", "image 2".
- `image` and `reference_image` are mutually exclusive. Paths must be absolute.

**Jobs and timing**
- `generate_image` queues a background job and returns a job id. Call `get_result` after 1 minute, then once a minute until done; jobs run one at a time.
- Measured: 1024x1024, 30 steps, CFG 6.0 takes ~80 s (about 12 s model load, ~65 s sampling, ~8 s VAE decode).
- The PNG's text metadata records the parameters used; `bin/sd-cli.exe --image file.png` prints it.

## Findings from testing

**General** (2026-12-04, single seeds, so treat as strong hints)
- Use Lightning for everything by default: ~40 s vs 50-64 s at 20 steps with equal or better quality (meme sign text, watercolor, portrait), and it handled hard prompts (crowds, six separate sign texts) better than the 20-step run. Model load (~15 s) and decode dominate the time, so fewer steps would not help.
- Going to 1024x1024 with Lightning costs only ~5 s more; ask for it when detail matters.
- Seeds of one prompt vary little in framing; change the prompt wording for real variety.
- Sometimes a batch gets the wanted result better and more easily than iterative edits, especially for faces and expressions: put the look in the full prompt, run several random seeds (about five, ~40 s each at 512x512), and pick the best. Chained edits can drift in framing and brightness.
- For a final render where richness matters more than speed, drop Lightning and use the LoRA's card settings from the catalog.
- img2img is weak at big mood changes (night, weather); use edit mode (`reference_image`) for those.
- Editing an image with the seed that made it gives oversaturated, over-sharpened output (stable-diffusion.cpp issue 2131). The tool avoids this automatically for images it saved (it reads the seed from the file name and moves yours); for an image from elsewhere, avoid its seed.
- Check that spatial relations came out right ("riding", "on top of"); 4 steps can place subjects side by side. Fix by stating the relationship explicitly.
- A CUDA "shared object initialization failed" error appears when another program (e.g. a game) holds several GB of VRAM; close it and retry.

**Prompting and editing** (2026-12-05, one anime character at 512x1024, one seed each, so weak hints)
- Describe a background as one shaped thing (where it starts, where it flows, where space stays empty). A list of "thick swirling layered clouds" in many colors came out as repeating diagonal stripes.
- Asking for "storm clouds" with "wide areas of deep indigo" gave depth but a calmer, darker, less neon picture. Name the brightness and saturation wanted.
- "Keep the character unchanged" alone does not hold size or position: in edit mode with Lightning only, the character shrank, slid left and was cropped. Adding `qwen21-consistency` to the same prompt held it much closer (not exactly).
- Ask for few changes per edit. Of about six suit details in one edit, the large ones landed (glowing piping, tail rings), small ones were weak or missing (backpack, buttons, paw gloves).
- A detail hidden by the pose will not appear: paw gloves showed up well only after asking for a raised hand with the palm facing the viewer (Lightning only, 768x1536).
- Whisker decals "on the helmet rim/shell beside the face" landed on the face twice, even when asked for clean cheeks. Naming the unwanted spot may not help; not yet tried: a prompt that never mentions face or cheeks, or a reference image of the decal.
- Chained edits drifted: the nebula got darker and the character stayed off-center. Go back to the cleanest earlier image when possible.
- Edit time with Lightning: about 52 s at 512x1024, about 105 s at 768x1536.

**Choosing a LoRA**
- **Lightning 4-step:** works for text-to-image, edits and multiple reference images (framing may shift slightly). sd-cli's default euler sampler is fine despite the card's custom scheduler.
- **Phone photo:** best choice for memes and casual photos; it gave the best casual-photo look stacked with Lightning at the same speed.
- **Fusal anime:** use for painterly anime. The Lightning stack is fine for drafts but flatter; for the final drop Lightning (card settings).
- **Consistency:** the best edit tool once stacked with Lightning (edit mode): keeps subject, pose and framing while changing the scene, and was clean.
- **Multiple angles v2:** gives true side/back views but drops secondary people and background, so use it for isolated props and objects, not scenes. Not yet tried with Lightning.
- **Next scene:** best on filmic scenes, landscapes and establishing shots. Adds elements loosely (a new person appeared but not as described), with little camera pull-back. Not yet tried with Lightning.
- **ChatR Omni v0.1:** keep for content the base model tones down; no benefit on ordinary SFW or fantasy art (a same-seed control was near-identical, Omni just a bit smoother and more photographic). Works stacked with Lightning. Not yet tried: card settings (35 steps, 1024), edit mode, explicit content. Its 8-step/4-step Turbo LoRAs (671 MB each) are not needed since Lightning does the same job.
