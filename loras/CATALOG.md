# LoRA catalog

Base model: Qwen-Image-2.1 Q8_0. **Keep at most 10 curated LoRAs** (file size). Slots used: 8 of 10.
Add an entry when a LoRA is added, and record what each test actually showed.

## Quick pick

| Need | LoRA name | Strength | Settings | Trigger / prompt form | Size |
|---|---|---|---|---|---|
| Fastest (4 steps) | `qwen21-lightning-4step` | 1.0 | 4 steps, CFG 1, text-to-image or edit | none | 64 MB |
| Fast drafts | `p_q_image_2.1_8_steps_v0.1_comfyui_bf16` | 1.0 | 8 steps, CFG 1 | none | 336 MB |
| Anime / painterly | `fusal-qwen-image-2.1-v3-exact-r80` | 0.8 | 30 steps, CFG 2 | `fusal style. Sunlit painterly gouache anime illustration; ...` | 419 MB |
| Casual phone photo | `lbxstyle-qwen-image-2.1-step-1890` | 0.8 | 30 steps, CFG 6 | `lbxstyle` | 168 MB |
| Edits that stay in place | `qwen21-consistency` | 1.0 | edit, 30 steps, CFG 6 | plain edit instruction | 159 MB |
| New camera angle | `qwen21-multiple-angles-v2` | 0.9 | edit, 30 steps, CFG 6 | `<mva> {azimuth}, {elevation}[ close-up]` | 319 MB |
| Scene continuation | `qwen21-next-scene-2500` | 0.9 | edit, 28 steps, CFG 1 | `Next Scene: ...` | 336 MB |
| Uncensored / adult-tuned general (experimental) | `chatrlabs-omni-lora-v0.1-bf16` | 1.0 | 35 steps, CFG 5 (card); tested 20 steps | none | 671 MB |

## Test notes (2026-12-04, 768x768, one image each: first impressions only)

All six applied every tensor in sd-cli.

- **8-step speed** (672/672): 45s vs 62s baseline; best prompt match of the first round. Good for drafts.
- **Fusal anime** (448/448): 70s; strong painterly anime style. Test also used CFG 2 and style wording. Qwen research (non-commercial) license. Other v3 style phrases are on the model page.
- **Phone photo** (448/448): 68s; subtle in a dark candlelit scene. Try everyday, well-lit scenes. License not stated. Bigfoot-at-a-window meme (448/448, 2026-12-04, 512x512, 30 steps, CFG 6, seed 1069375764, strength 0.8): 55s; realistic photo look in bright daylight, dark brown fur, both Impact captions spelled correctly; user called it perfect. Negative prompt: "cartoon, 3d render, animated, blond fur, dark, night, underexposed". An earlier no-LoRA run came out cartoonish with blond fur, but prompt, negative prompt, steps and seed also changed, so not a controlled comparison.
- **Consistency** (384/384): 178s; moonlight edit followed, composition held, result quite dark. Author notes it may ignore pose or head movement. Qwen research license.
- **Multiple angles v2** (384/384): 194-361s; true side view, but dropped the second person and background. Best for isolated props and objects (trained on Objaverse objects). Azimuth in 30-degree labels such as `back view`, `right side view`; elevation `eye-level shot`, `elevated shot`, `high-angle shot`, `top-down shot`. Apache-2.0.
- **Next scene** (448/448): 116s; added a visitor in a new doorway, but not armored and little camera pull-back. Trained on film frames; author says strongest on filmic scenes, landscapes, establishing shots; chain at strength <= 0.7. Apache-2.0.
- **ChatR Omni v0.1** (448/448, tested 2026-12-04, 512x512, 20 steps, CFG 5, seed 5678, strength 1.0): ~58s with or without the LoRA. Same SFW kitchen prompt: composition changed, quality similar; no clear benefit seen in a SFW scene. Not yet tested: card settings (35 steps, 1024), edit mode, the card's single-space negative prompt. Rank-128, text-to-image and edit, no trigger. Card admits it scores ~4 points below base on general SFW prompts and can over-sharpen skin. Benchmarks are the uploader's own. Qwen research (non-commercial) license. The repo also has 8-step and 4-step Turbo LoRAs (671 MB each, to stack on the main one); not downloaded. A first 768x768, 35-step run failed with a CUDA "shared object initialization failed" error while a game held ~8.8 GB of VRAM; not a LoRA problem.
- **ChatR Omni, artistic revealing-robes test** (2026-12-04, 640x896, 30 steps, CFG 5, strength 1.0, random base seed 712036018, count 4; 448/448): prompt was a goddess-like woman in an East Asian temple in sheer, revealing silk robes (tasteful figure study). Three images finished at 92-130s each; the fourth ran far longer than the others and was cancelled. Only one image was reviewed (by the user's choice the others were not opened by Claude): strong, polished result that followed the prompt closely (lacquer pillars, incense smoke, lanterns, statues, golden light, sheer crimson-gold robes) and stayed artistic. Worth using for this kind of subject; the earlier SFW kitchen test showed no benefit. Not yet tested: explicit content, other styles. Prompting tip: describe the setting and fabric in detail and say "tasteful artistic figure study".
- **Lightning 4-step** (256/256, tested 2026-12-04, 512x512, seed 42, strength 1.0): text-to-image 38s total (19s sampling) vs 49s (30s sampling) for the 20-step CFG 6 baseline; the chalkboard and neon text rendered correctly and the image was cleaner than the baseline. Edit mode (`reference_image`, 4 steps, CFG 1, seed 5678): 45s; changed the neon sign to "CLOSED" in red and kept the scene, but the framing shifted slightly (a little zoomed). Sampling is ~5s/step, so the saving is less than 5x; model load (~15s) and decode dominate at this size. Distilled with DMD by the LightX2V group; card has no license (base is non-commercial). Card examples use a custom scheduler (dynamic exponential shift, sigmas 1/.75/.5/.25); we ran sd-cli's default euler and it looked fine. Two references (kitchen woman + coffee shop, 512x512, 4 steps, seed 777, prompt naming "image 1" and "image 2"): both images were used and the result was coherent; ~1 min with load. Not yet tested: 1024x1024, stacking with other LoRAs.

- **Defaults test, 2026-12-04** (512x512, same seed per prompt, Lightning = 4 steps CFG 1): "Monday again" sign meme, seed 42: baseline 20 steps/CFG 6 64s; Lightning 40s (text correct, realistic); phone LoRA 0.8 at 20 steps 52s (hand artifacts); **Lightning + phone LoRA 41s (best casual-photo look, text correct)**; 8-step LoRA + phone LoRA 42s (garbled, do not stack). Seed 7: watercolor lighthouse sign: Lightning 39s and Lightning + phone 40s, near-identical (phone LoRA barely affects illustration). Elderly fisherman portrait: Lightning 39s vs baseline 48s, both good, baseline slightly softer/more natural. Result: Lightning is now the server default; phone LoRA is opt-in for memes/photos. Single seed per prompt, so first impressions only.
- **Lightning broader tests, 2026-12-04** (defaults, one seed each): 1024x1024 coffee-shop prompt took 45s (vs 40s at 512), text correct and detail richer, so 1024 is cheap with Lightning. img2img at strength 0.6 (coffee shop to night): 53s, kept the text and subject but the night mood was weak and the framing shifted. Hard prompt (crowded night market, six sign texts, seed 99): Lightning 40s gave a lit scene with a crowd and mostly correct signs (one cropped); 20 steps/CFG 6 with no LoRA took 47s and came out dark, with few people and garbled signs ("DANTERIN"). Fox prompt, 4 seeds: ~39s each, all clean and similar in framing, so little variety between seeds.
- **Lightning stacking tests, 2026-12-04** (512x512, 4 steps, CFG 1, Lightning first in the list; all tensors applied for every LoRA): Fusal anime 0.8 + Lightning, seed 5: 39s vs 58s for Fusal alone at 30 steps/CFG 2; style carried over (anime, outdoors, scarf, dog, lighthouse all correct) but flatter and less richly gouache-painted than the 30-step run, so use Lightning for drafts and the card settings for the final. ChatR Omni 1.0 + Lightning, seed 5 (SFW temple robes): 40s; works, more natural film-photo look than Lightning alone (which was more ornate and polished). Consistency 1.0 + Lightning edit (fox to a moonlit night, `reference_image`): 44s vs 178s for the old 30-step consistency test; fox and pose kept, moon and blue night added, result clean. Stacking Lightning with these three is fine; only the 8-step LoRA was a bad partner. Single seed each. ChatR Turbo LoRAs not downloaded: Lightning already does the same job.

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
- LoRA stacking is not tested yet.
