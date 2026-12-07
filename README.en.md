# Comfyui-Anima-Wardrobe-V6

<p align="right">
  <a href="README.md">中文</a> ｜ <b>English</b>
</p>

> [!CAUTION]
> **⛔ Commercial use prohibited · No repackaging or redistribution** — Copyright © 2026 灵冻不冻 (lingdongbudong). All rights reserved.
> This repository is licensed under the **[PolyForm Strict License 1.0.0](LICENSE)** as of **2026-11-24**.
>
> - **❌ No commercial use** — you may not use this plugin (source, prompt pools, scene / character / outfit libraries, presets, or any derivative) for any commercial purpose: paid distribution, bundling, paid generation services, commercial courses, or as the technical base of a commercial service. Written permission is required.
> - **❌ No repackaging or redistribution** — do not repackage, rename, wrap, re-upload, or include this plugin in third-party bundles, mirror archives, net-disk collections or resource sites, **modified or not**.
> - **❌ Do not remove or alter** this notice, the author attribution, or the source link.
> - **✅ Permitted** — personal non-commercial use (research, study, hobby, generating your own images) and modifying the source for your own use; quoting screenshots / recordings for non-commercial sharing with full attribution and this notice intact.
>
> **Commercial / derivative-work / repost licensing** → [Bilibili DM](https://space.bilibili.com/516891894) for written permission.
> **Legacy versions** published before **2026-11-24** remain under the license they were published with (GPL-3.0); that grant is not withdrawn.
> Full terms: **[NOTICE.md](NOTICE.md)**.

---

## What it is

A ComfyUI custom node that turns prompt building into a **click-to-assemble panel**. Pick a scene
card and it pins place, lighting, camera angle, pose and outfit into the prompt body in one go;
pick a character and it pins hair, eyes, figure and signature traits. Everything else stays random.

Unlike a plain prompt generator, every field is **independently overridable** — a preset writes
only the fields it owns and leaves the rest to the sampler, so you can lock an outfit and still
let the scene, pose and expression vary.

## What's inside

| | Count | Breakdown |
|---|---|---|
| **Scene presets** | **801** | sfw 269 / pose 104 / near 68 / art 153 / nsfw 107 / weapon 100 |
| **Characters** | **2510** | across 287 works; 27 ship with a local Anima LoRA plus its trigger words |
| **Outfit library** | **195** | cross-category, tier-gated; can be pool-random or pinned to one set |
| **NSFW tiers** | **5** | sfw / suggestive / explicit / hardcore / extreme |

Scene presets are split by aspect — **354 portrait / 349 landscape / 98 both** — because a
720×1280 workflow crops the 349 landscape ones. A preset's tier is **derived from its content**,
not hand-written, so it can never be drawn above what it actually describes.

## Recent changes

| Version | What |
|---|---|
| **v6.42.0** | Removed the card's 「👁 预览」 button (redundant with the new expand-preview) |
| **v6.41.0** | Clicking an already-applied card's title again **unapplies** it |
| **v6.40.0** | Card title row now **applies directly**; expand moved to the ▶ arrow; the old one-click apply button is gone |

Full history from v3.0 — every entry records *why* it changed, the user's own words, and the
measured numbers — lives in **[docs/CHANGELOG.md](docs/CHANGELOG.md)**.

## Install

1. Drop the folder into `ComfyUI/custom_nodes/` — **no extra dependencies**.
2. Restart ComfyUI.
3. Load `workflows/Anima_V6_角色面板_miaomiaoHarem_anima12_8步.json` to see it wired up, or drag the
   node in and connect its `text` output to the empty `text` input of your `CR Text` node.

## Usage in one line

Open the panel → pick a character → click a scene card's title (it applies) → hit Run.
Click the title again to unapply. The ▶ arrow expands the card to show which fields it pinned.

## Language

The complete documentation — every parameter, the tier matrix, the three-layer weight system,
the 35-item FAQ, the changelog and the maintainer notes — is written in Chinese:
**[README.md](README.md)**. This page covers the essentials only.

## License

**[PolyForm Strict License 1.0.0](LICENSE)** © 2026 灵冻不冻 (lingdongbudong).

- ❌ **No commercial use** without prior written permission.
- ❌ **No repackaging or redistribution**, modified or not.
- ✅ Personal non-commercial use, and modifying the source for your own use.
- Legacy versions published before 2026-11-24 remain under their original license (GPL-3.0);
  that grant is not withdrawn.

Commercial / derivative licensing: contact the author via [Bilibili DM](https://space.bilibili.com/516891894).
Full terms: [NOTICE.md](NOTICE.md) · Chinese documentation: [README.md](README.md).
