# LoRA catalog

Base model: Qwen-Image-2.1 Q8_0. **Keep at most 10 curated LoRAs** (file size). Slots used: 7 of 10.
Add an entry when a LoRA is added, and record what testing showed as advice under Recommendations (the finding, not the test log).

**Default:** `qwen21-lightning-4step` is applied automatically (4 steps, CFG 1, ~40 s at 512x512). Any other LoRA is **stacked after Lightning** (list Lightning first) unless noted; use the "card settings" column only when a final, higher-quality render is wanted (`loras` without Lightning, so 30+ steps). An explicit `loras` list replaces the default, so always include Lightning to keep the fast mode.

## Quick pick

| Need | LoRA name | Strength | Stacked with Lightning (4 steps, CFG 1) | Card settings (no Lightning) | Trigger / prompt form | Size |
|---|---|---|---|---|---|---|
| Fast default | `qwen21-lightning-4step` | 1.0 | is the default; also works for edits | n/a | none | 64 MB |
| Anime / painterly | `fusal-qwen-image-2.1-v3-exact-r80` | 0.8 | ok for drafts (flatter) | 30 steps, CFG 2 (richer gouache) | `fusal style. Sunlit painterly gouache anime illustration; ...` | 419 MB |
| Casual phone photo / memes | `lbxstyle-qwen-image-2.1-step-1890` | 0.8 | **best look, use this** | 30 steps, CFG 6 | `lbxstyle.` at the start | 168 MB |
| Edits that stay in place | `qwen21-consistency` | 1.0 | good (edit mode) | edit, 30 steps, CFG 6 | plain edit instruction | 159 MB |
| New camera angle | `qwen21-multiple-angles-v2` | 0.9 | untested | edit, 30 steps, CFG 6 | `<mva> {azimuth}, {elevation}[ close-up]` | 319 MB |
| Scene continuation | `qwen21-next-scene-2500` | 0.9 | untested | edit, 28 steps, CFG 1 | `Next Scene: ...` | 336 MB |
| Uncensored / adult-tuned (experimental) | `chatrlabs-omni-lora-v0.1-bf16` | 1.0 | works | 35 steps, CFG 5 | none | 671 MB |

## Recommendations

Findings from testing (2026-12-04, single seeds, so treat as strong hints). Add new findings here as advice, not as a log of the test that produced them.

**General**
- Use Lightning for everything by default: ~40 s vs 50-64 s at 20 steps with equal or better quality, and it handled hard prompts (crowds, six separate sign texts) better than the 20-step run. Model load (~15 s) and decode dominate the time, so fewer steps would not help.
- Going to 1024x1024 with Lightning costs only ~5 s more; ask for it when detail matters.
- Seeds of one prompt vary little in framing; change the prompt wording for real variety.
- For a final render where richness matters more than speed, drop Lightning and use the LoRA's card settings.
- img2img is weak at big mood changes (night, weather); use edit mode (`reference_image`) for those.
- Never edit an image with the seed that made it: output comes out oversaturated and over-sharpened (stable-diffusion.cpp issue 2131; seed 1234 on its own image reproduced it, 5678 was clean).
- Check that spatial relations came out right ("riding", "on top of"); 4 steps can place subjects side by side. Fix by stating the relationship explicitly.
- Stacking: Lightning works with the phone, Fusal, Consistency and Omni LoRAs. Stacks with the angles and next-scene LoRAs are untested.
- When adding a LoRA, check the "LoRA tensors have been applied" line in the result; a partial count means poor compatibility.

**Per LoRA**
- **Lightning 4-step:** works for text-to-image, edits and multiple reference images (framing may shift slightly). sd-cli's default euler sampler is fine despite the card's custom scheduler. DMD-distilled by LightX2V; no license on the card (base is non-commercial).
- **Phone photo (`lbxstyle`):** best choice for memes and casual photos; stack with Lightning at 0.8 and start the prompt with `lbxstyle.`. Use everyday, well-lit scenes (subtle in dark ones). Almost no effect on illustrations. For a real-photo meme add a negative prompt such as "cartoon, 3d render, animated, dark, night, underexposed". License not stated.
- **Fusal anime:** use for painterly anime; trigger `fusal style. Sunlit painterly gouache anime illustration; ...` (other v3 style phrases are on the model page). Lightning stack is fine for drafts but flatter; use 30 steps, CFG 2 without Lightning for the final. Qwen research (non-commercial) license.
- **Consistency:** the best edit tool once stacked with Lightning (edit mode): keeps subject, pose and framing while changing the scene, and was clean. Author notes it may ignore pose or head movement. Qwen research license.
- **Multiple angles v2:** gives true side/back views but drops secondary people and background, so use it for isolated props and objects (trained on Objaverse), not scenes. Azimuth in 30-degree labels such as `back view`, `right side view`; elevation `eye-level shot`, `elevated shot`, `high-angle shot`, `top-down shot`. Slow at 30 steps (3-6 min); not yet tried with Lightning. Apache-2.0.
- **Next scene:** best on filmic scenes, landscapes and establishing shots; chain at strength <= 0.7. Adds elements loosely (a new person appeared but not as described), with little camera pull-back. Not yet tried with Lightning. Apache-2.0.
- **ChatR Omni v0.1:** keep for content the base model tones down; no benefit on ordinary SFW or fantasy art (a same-seed control was near-identical, Omni just a bit smoother and more photographic). Works stacked with Lightning. For artistic revealing-outfit subjects describe setting and fabric in detail and say "tasteful artistic figure study". Card admits it scores ~4 points below base on general SFW prompts and can over-sharpen skin; benchmarks are the uploader's own. Qwen research license. Not yet tried: card settings (35 steps, 1024), edit mode, explicit content. Its 8-step/4-step Turbo LoRAs (671 MB each) are not needed since Lightning does the same job.
- A CUDA "shared object initialization failed" error appears when another program (e.g. a game) holds several GB of VRAM; close it and retry.

## Check back for updates

**Reminder for future me:** LoRAs for Qwen-Image-2.1 are new and several are early versions (`v0.1`, step checkpoints, "exact-r80"). Every few months, open each source below and look for newer versions, better checkpoints, fixes or new LoRAs worth a slot. Last checked: **2026-12-04** (all downloaded that day). Update this date after each check, and note what changed and whether we switched.

Rules for keeping the sources trustworthy: every LoRA in `loras/` must have a row in the table below with its URL and original file name (add it the moment a LoRA is downloaded, rename the file only after recording the original name); remove the row when the file is deleted; the 10-LoRA cap still applies.

## Sources

| LoRA | Source (original file name if renamed) |
|---|---|
| Lightning 4-step | https://huggingface.co/lightx2v/Qwen-Image-2.1-Lightning (`pytorch_lora_weights.safetensors`) |
| Fusal anime | https://huggingface.co/MicksHF/Qwen-Image-2.1-Anime-Fusal |
| Phone photo | https://huggingface.co/19nbrown/qwen-image-2.1-casual-phone-photo-style-lora |
| Consistency | https://huggingface.co/ausboss/Qwen-Image-2.1-Consistency-LoRA (`qwen-image-2.1-consistency.safetensors`, step 1500) |
| Multiple angles v2 | https://huggingface.co/akhaliq/Qwen-Image-2.1-Multiple-Angles-LoRA (`checkpoints_v2/...v2_000001500.safetensors`) |
| Next scene | https://huggingface.co/akhaliq/Qwen-Image-2.1-Next-Scene-LoRA (`next_scene_step2500.safetensors`) |
| ChatR Omni v0.1 | https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-LoRA-v0.1 (`chatrlabs-omni-lora-v0.1-bf16.safetensors`) |

## Candidates and gaps

- Cinematic Painterly (Civitai 2967890, trigger `cine1p`, ~80 MB): not downloaded.
- Opulent Darkness (trigger `OpulentDarkness`, ~150 MB): download page not found yet.
- Foreground extract (`trmz/qwen-image-2.1-fg-extract-lora`): on hold; needs two input images, which the tool cannot pass, and has little track record.
- Pixel art: nothing trusted for Qwen-Image-2.1 yet.
- Removed 2026-12-04: the Comfy-Org 8-step speed LoRA (`p_q_image_2.1_8_steps_v0.1_comfyui_bf16`, 336 MB, https://huggingface.co/Comfy-Org/Qwen-Image-2.1/tree/main/loras). It was 45 s vs 62 s at 768x768 but superseded by Lightning, and stacking it with the phone LoRA gave garbage. Do not re-add it alongside Lightning.
