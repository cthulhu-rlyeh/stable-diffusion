# LoRA catalog

Base model: Qwen-Image-2.1 Q8_0. **Keep at most 10 curated LoRAs** (file size). Slots used: 8 of 10.
Add an entry when a LoRA is added, and record what each test actually showed. Keep entries short: settings, verdict, caveats. All results below are single-seed first impressions (2026-12-04).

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
| Older fast LoRA (superseded) | `p_q_image_2.1_8_steps_v0.1_comfyui_bf16` | 1.0 | **do not stack** (garbled output) | 8 steps, CFG 1 | none | 336 MB |

The 8-step LoRA is superseded by Lightning (smaller, faster, stacks); it is a candidate to delete if a slot is needed.

## Test notes

- **Lightning 4-step** (256 tensors): vs 20 steps/CFG 6 with no LoRA at 512x512: ~40 s vs 50-64 s, equal or better quality (meme sign text, watercolor, portrait; on a crowded six-sign market prompt it was clearly better and the 20-step run garbled signs). 1024x1024 costs only ~5 s more. Sampling is ~5 s/step; model load (~15 s) and decode dominate, so fewer steps would not help. Edit mode and two `reference_image`s work (framing may shift slightly). img2img at strength 0.6 kept subject and text but weak at big mood changes; use edit mode for those. Four seeds of one prompt differ little in framing, so vary the prompt for variety. DMD-distilled by LightX2V; no license on the card (base is non-commercial). Card uses a custom scheduler; sd-cli's default euler looked fine.
- **Phone photo (`lbxstyle`)** (448): Lightning + 0.8 gave the best casual-photo look at the same speed as Lightning alone; on a watercolor illustration it changed almost nothing. Subtle in dark scenes, so use everyday well-lit ones. Bigfoot-at-a-window meme (512x512, 30 steps, CFG 6, strength 0.8): realistic daylight photo, both Impact captions correct; negative prompt "cartoon, 3d render, animated, blond fur, dark, night, underexposed". License not stated.
- **Fusal anime** (448): strong painterly anime style; Lightning stack kept the content but looked flatter than 30 steps/CFG 2 (58 s vs 39 s). Qwen research (non-commercial) license. Other v3 style phrases are on the model page.
- **Consistency** (384): old 30-step edit took 178 s and came out dark; with Lightning, a fox moonlight edit took 44 s, kept the pose and framing, and was clean. Author notes it may ignore pose or head movement. Qwen research license.
- **Multiple angles v2** (384): 194-361 s at 30 steps; true side view but dropped the second person and background. Best for isolated props and objects (trained on Objaverse). Azimuth in 30-degree labels such as `back view`, `right side view`; elevation `eye-level shot`, `elevated shot`, `high-angle shot`, `top-down shot`. Apache-2.0. Not tested with Lightning.
- **Next scene** (448): 116 s; added a visitor in a new doorway but not armored and little pull-back. Trained on film frames, strongest on filmic scenes, landscapes, establishing shots; chain at strength <= 0.7. Apache-2.0. Not tested with Lightning.
- **ChatR Omni v0.1** (448; rank-128, text-to-image and edit, no trigger): no clear benefit on an SFW kitchen prompt. On an artistic revealing-robes temple prompt (640x896, 30 steps, CFG 5) it gave a strong, polished result that followed the prompt closely; tip: describe setting and fabric in detail and say "tasteful artistic figure study". Same-seed control with Lightning on a fantasy angel: near-identical with or without Omni (without: slightly more detail and drama; with: smoother, more photographic). Keep it for content the base model tones down, not ordinary fantasy art. Card admits it scores ~4 points below base on general SFW prompts and can over-sharpen skin; benchmarks are the uploader's own. Qwen research license. Not tested: card settings (35 steps, 1024), edit mode, explicit content. Its 8-step/4-step Turbo LoRAs (671 MB each) are not downloaded; Lightning does the same job. A CUDA "shared object initialization failed" error appeared once while a game held ~8.8 GB of VRAM; not a LoRA problem.
- **8-step speed** (672): 45 s vs 62 s baseline at 768x768 and good prompt match, but stacking it with the phone LoRA gave garbage.

## Check back for updates

**Reminder for future me:** LoRAs for Qwen-Image-2.1 are new and several are early versions (`v0.1`, step checkpoints, "exact-r80"). Every few months, open each source below and look for newer versions, better checkpoints, fixes or new LoRAs worth a slot. Last checked: **2026-12-04** (all downloaded that day). Update this date after each check, and note what changed and whether we switched.

Rules for keeping the sources trustworthy: every LoRA in `loras/` must have a row in the table below with its URL and original file name (add it the moment a LoRA is downloaded, rename the file only after recording the original name); remove the row when the file is deleted; the 10-LoRA cap still applies.

## Sources

| LoRA | Source (original file name if renamed) |
|---|---|
| Lightning 4-step | https://huggingface.co/lightx2v/Qwen-Image-2.1-Lightning (`pytorch_lora_weights.safetensors`) |
| 8-step speed | https://huggingface.co/Comfy-Org/Qwen-Image-2.1/tree/main/loras |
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

## General lessons

- Never edit an image with the seed that made it: output comes out oversaturated and over-sharpened (stable-diffusion.cpp issue 2131; reproduced here at seed 1234, clean at 5678).
- Check the "LoRA tensors have been applied" line; a partial count means poor compatibility.
- Stacking: Lightning works with phone, Fusal, Consistency and Omni; the 8-step LoRA does not. Stacks with the angles and next-scene LoRAs are untested.
