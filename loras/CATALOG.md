# LoRA catalog

The LoRAs installed for Qwen-Image-2.1 Q8_0 and what is needed to use them. Slots used: 7 of 10. Advice on prompting, editing and which LoRA to pick is in [../RECOMMENDATIONS.md](../RECOMMENDATIONS.md); how to maintain this file is in [../CLAUDE.md](../CLAUDE.md).

`qwen21-lightning-4step` is applied by default (4 steps, CFG 1). Any other LoRA is stacked after it: list Lightning first, since a custom `loras` list replaces the default. "Card settings" apply only without Lightning (slower final render). Strength is the weight in `name:weight`.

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

## Usage notes

- **Lightning:** DMD-distilled by LightX2V. Works for text-to-image, edits and multiple references. No license on the card (base model is non-commercial).
- **Fusal anime:** other v3 style phrases are on the model page. Qwen research (non-commercial) license.
- **Phone photo:** needs everyday, well-lit scenes (subtle in dark ones); almost no effect on illustrations. For a real-photo meme add a negative prompt such as "cartoon, 3d render, animated, dark, night, underexposed". License not stated.
- **Consistency:** the author notes it may ignore pose or head movement. Qwen research license.
- **Multiple angles v2:** azimuth in 30-degree labels such as `back view`, `right side view`; elevation `eye-level shot`, `elevated shot`, `high-angle shot`, `top-down shot`. Trained on Objaverse, so suited to isolated objects, not scenes. Slow without Lightning (3-6 min at 30 steps). Apache-2.0.
- **Next scene:** chain at strength <= 0.7. Apache-2.0.
- **ChatR Omni v0.1:** for artistic revealing-outfit subjects describe setting and fabric in detail and say "tasteful artistic figure study". The card admits it scores ~4 points below base on general SFW prompts and can over-sharpen skin (benchmarks are the uploader's own). Qwen research license.

## Sources

Last checked for newer versions: **2026-12-04** (all downloaded that day).

| LoRA | Source (original file name if renamed) |
|---|---|
| Lightning 4-step | https://huggingface.co/lightx2v/Qwen-Image-2.1-Lightning (`pytorch_lora_weights.safetensors`) |
| Fusal anime | https://huggingface.co/MicksHF/Qwen-Image-2.1-Anime-Fusal |
| Phone photo | https://huggingface.co/19nbrown/qwen-image-2.1-casual-phone-photo-style-lora |
| Consistency | https://huggingface.co/ausboss/Qwen-Image-2.1-Consistency-LoRA (`qwen-image-2.1-consistency.safetensors`, step 1500) |
| Multiple angles v2 | https://huggingface.co/akhaliq/Qwen-Image-2.1-Multiple-Angles-LoRA (`checkpoints_v2/...v2_000001500.safetensors`) |
| Next scene | https://huggingface.co/akhaliq/Qwen-Image-2.1-Next-Scene-LoRA (`next_scene_step2500.safetensors`) |
| ChatR Omni v0.1 | https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-LoRA-v0.1 (`chatrlabs-omni-lora-v0.1-bf16.safetensors`) |
