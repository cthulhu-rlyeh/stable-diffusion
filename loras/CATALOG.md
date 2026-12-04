# LoRA catalog

Base model: Qwen-Image-2.1 Q8_0. **Keep at most 10 curated LoRAs** (file size). Slots used: 6 of 10.
Add an entry when a LoRA is added, and record what each test actually showed.

## Quick pick

| Need | LoRA name | Strength | Settings | Trigger / prompt form | Size |
|---|---|---|---|---|---|
| Fast drafts | `p_q_image_2.1_8_steps_v0.1_comfyui_bf16` | 1.0 | 8 steps, CFG 1 | none | 336 MB |
| Anime / painterly | `fusal-qwen-image-2.1-v3-exact-r80` | 0.8 | 30 steps, CFG 2 | `fusal style. Sunlit painterly gouache anime illustration; ...` | 419 MB |
| Casual phone photo | `lbxstyle-qwen-image-2.1-step-1890` | 0.8 | 30 steps, CFG 6 | `lbxstyle` | 168 MB |
| Edits that stay in place | `qwen21-consistency` | 1.0 | edit, 30 steps, CFG 6 | plain edit instruction | 159 MB |
| New camera angle | `qwen21-multiple-angles-v2` | 0.9 | edit, 30 steps, CFG 6 | `<mva> {azimuth}, {elevation}[ close-up]` | 319 MB |
| Scene continuation | `qwen21-next-scene-2500` | 0.9 | edit, 28 steps, CFG 1 | `Next Scene: ...` | 336 MB |

## Test notes (2026-12-04, 768x768, one image each: first impressions only)

All six applied every tensor in sd-cli.

- **8-step speed** (672/672): 45s vs 62s baseline; best prompt match of the first round. Good for drafts.
- **Fusal anime** (448/448): 70s; strong painterly anime style. Test also used CFG 2 and style wording. Qwen research (non-commercial) license. Other v3 style phrases are on the model page.
- **Phone photo** (448/448): 68s; subtle in a dark candlelit scene. Try everyday, well-lit scenes. License not stated.
- **Consistency** (384/384): 178s; moonlight edit followed, composition held, result quite dark. Author notes it may ignore pose or head movement. Qwen research license.
- **Multiple angles v2** (384/384): 194-361s; true side view, but dropped the second person and background. Best for isolated props and objects (trained on Objaverse objects). Azimuth in 30-degree labels such as `back view`, `right side view`; elevation `eye-level shot`, `elevated shot`, `high-angle shot`, `top-down shot`. Apache-2.0.
- **Next scene** (448/448): 116s; added a visitor in a new doorway, but not armored and little camera pull-back. Trained on film frames; author says strongest on filmic scenes, landscapes, establishing shots; chain at strength <= 0.7. Apache-2.0.

## Sources

| LoRA | Source (original file name if renamed) |
|---|---|
| 8-step speed | https://huggingface.co/Comfy-Org/Qwen-Image-2.1/tree/main/loras |
| Fusal anime | https://huggingface.co/MicksHF/Qwen-Image-2.1-Anime-Fusal |
| Phone photo | https://huggingface.co/19nbrown/qwen-image-2.1-casual-phone-photo-style-lora |
| Consistency | https://huggingface.co/ausboss/Qwen-Image-2.1-Consistency-LoRA (`qwen-image-2.1-consistency.safetensors`, step 1500) |
| Multiple angles v2 | https://huggingface.co/akhaliq/Qwen-Image-2.1-Multiple-Angles-LoRA (`checkpoints_v2/...v2_000001500.safetensors`) |
| Next scene | https://huggingface.co/akhaliq/Qwen-Image-2.1-Next-Scene-LoRA (`next_scene_step2500.safetensors`) |

## Candidates and gaps

- Cinematic Painterly (Civitai 2967890, trigger `cine1p`, ~80 MB): not downloaded.
- Opulent Darkness (trigger `OpulentDarkness`, ~150 MB): download page not found yet.
- Foreground extract (`trmz/qwen-image-2.1-fg-extract-lora`): on hold; needs two input images, which the tool cannot pass, and has little track record.
- Pixel art: nothing trusted for Qwen-Image-2.1 yet.

## General lessons

- Never edit an image with the seed that made it: output comes out oversaturated and over-sharpened (stable-diffusion.cpp issue 2131; reproduced here at seed 1234, clean at 5678).
- Check the "LoRA tensors have been applied" line; a partial count means poor compatibility.
- LoRA stacking is not tested yet.
