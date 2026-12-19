# File size & runtime weight

Target for Swish banners/HMs: **under 200 KB** per file (same bar as the lottie fixes, set
2026-11-20). Check it twice: when preparing images (step 2/5) and before hand-off (step 9) with
`scripts/size_report.py`. Size is only half of it: images also cost **decoded memory**
(w × h × 4 bytes each, all loaded at once) and, on CPU renderers, **frame time**.

## What the lottie work taught us (carries over)
From the lottie-check fixes (Nov) and the Xmas HM lottie optimisation (2026-12-18, prod player
dotlottie 0.13.0 / ThorVG):
- **Images dominate size *and* cost — not vector count.** The Xmas HM lottie spent ~80% of each
  frame redrawing one full-screen, scaled 1080×1530 knit photo per theme (4 of them = ~26 MB
  decoded). Removing all ~450 vectors saved 1.5 ms; removing the photo saved 12 ms. Turning
  vectors into images made nothing faster. → Don't bake vectors to "save resources"; shrink,
  share or replace the big bitmaps.
- **Pick the encoder per image, never by habit.** Encode both WebP
  (`cwebp -q 85 -alpha_q 100 -m 6 -sharp_yuv -exact`) and pngquant 65–95 + oxipng, keep the
  smaller (`scripts/optimize_images.py` does exactly this). Photos tend to win as WebP; flat art,
  strips, light beams — and, it turned out, the Xmas stitch textures (14 KB PNG vs 120 KB WebP at
  2×) — stay PNG. `alpha_q` below 100 bands soft gradients.
- **Don't ship Figma's 4× uploads.** Resize to box × 2 (phones) — or × 1 for subtle overlays at
  ≤ 40% opacity, which nobody can tell apart. Halving resolution quarters decoded memory.
- **Hidden layers can still cost.** In the lottie, a full-canvas white layer hidden behind the
  art and an invisible rectangle inside a fading precomp forced extra work every frame. In Rive:
  delete layers that never show; crop full-canvas fills to the strip that's actually visible.
- **Semi-transparent groups with several shapes can force an offscreen pass** on CPU renderers
  (ThorVG). Put a pulsing opacity on the single shape that needs it rather than a wrapper group
  when the motion allows.
- **Repeaters/duplicates**: hundreds of repeated copies are cheaper as a few plain shapes.

## Rive-specific levers (in order of payoff)
1. **Images** — `optimize_images.py --work work --src SLOT=raw.png … [--density 2|1]`, then
   `add_images.py --manifest work/images.json`. One shared texture for all themes (overlay blend
   on top of themed colours) instead of one bitmap per theme — the Rive rebuild of the Xmas HM
   needs 3 small textures where the lottie had 4 full-screen photos.
2. **Fonts** — embedded fonts ship whole (an HM test went 1.75 MB → 17 KB after its static
   headline and button text were vectorised). Keep live text only where the backend changes it,
   and subset with care (a custom glyph list once made the editor fall back to Inter; check the
   render after subsetting).
3. **Other artboards & leftovers** — a desktop export includes every artboard (test artboards,
   earlier attempts) and their images. Delete them (or export just the one) before export.
   `size_report.py` lists them. Unused uploaded assets: delete them too.
4. **Vector weight** — pixel art imports as thousands of tiny square subpaths (the Xmas HM: 14k
   vertices, roughly 100–150 KB). If over budget: merge horizontal runs of same-colour pixels into
   wider rects before building the SVG, drop invisible geometry outside clips, and reuse one
   copy of repeated art (Rive components/nested artboards) instead of N duplicates — test that
   the runtime you ship supports the nesting you use.
5. **Hosted/referenced assets** — Rive can keep images out of the .riv (referenced or
   CDN-hosted). Only use it if the app team confirms their runtime wiring loads them; otherwise
   embed.
6. **Keyframes** are rarely the problem (1,064 keys ≈ tens of KB), but drop exact-duplicate
   consecutive keys and prefer hold keys for stepped motion.

## Checklist before hand-off
- [ ] `size_report.py` — estimated total under budget, no image > 2 MB decoded without a reason.
- [ ] Every image went through `optimize_images.py` (WebP vs PNG decided per image).
- [ ] No unused artboards/assets left in the file; static text vectorised or fonts subset.
- [ ] Desktop export size noted in the hand-off (the MCP export can't be trusted for this).
- [ ] If the app renders on a CPU path, no full-bleed scaled bitmaps that redraw every frame.
