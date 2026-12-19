---
name: figma-to-rive
description: Rebuild an animated Figma design in Rive with exact motion, editable vectors and working interactivity, using the Rive MCP and scripted bulk steps. Use this whenever someone wants to bring a Figma animation, Figma Motion keyframes, a motion spec, an HM / masthead / banner / sticker / takeover animation, or a set of themed variants into Rive — even if they only say "recreate this in Rive", "make this a .riv", "move this lottie-style animation to Rive", "each tap should switch the theme", or paste a Figma link and mention Rive. Also use it to add theme switching, tap/press interactions or data-bound values to such a rebuild.
---

# Figma → Rive

Rebuild a Figma frame (and its Figma Motion timeline) in Rive so it plays the same, stays
editable (real vectors, not baked images), and is wired for the app (state machine + view model).

The core idea: **don't hand-build layers or keyframes through individual tool calls.** Extract
the design and motion from Figma once, assemble a single *master SVG* whose groups already
sit on the right pivots, import it in one go, then apply hundreds of keyframes and colour keys
from scripts that talk to the Rive MCP over HTTP. A 4-theme banner with ~60 animated layers per
theme took ~25 minutes of agent time this way; by hand it is a day and error-prone.

## Before you start

- **Rive desktop app open** with the target file as the **active tab** — every Rive MCP call acts
  on whichever tab is focused, and users switch tabs. Agree the file with the user and pass it as
  `--expect-file`; scripts abort on a mismatch.
- **Figma MCP** (official) signed in; load the `figma:figma-use` skill before `use_figma`.
- Python 3 (stdlib only). `cwebp` for image compression (`brew install webp`), `sips` (macOS).
- Make a work folder in the scratchpad, e.g. `work/`. Scripts live in this skill's `scripts/`
  (run them with `python3 <skill>/scripts/<name>.py`; they import `rive_mcp.py` from the same folder).

## Workflow

### 1. Look before extracting
`get_metadata` + `get_screenshot` on the section/frames, then `get_motion_context` with
`recursive: true` on every frame you'll use. Work out with the user:
- which frame is the **base** (shared rig) and which frames are **variants** (themes);
- what differs between variants: only colours (→ palette), or whole layers (→ variant groups,
  e.g. reindeer vs gingerbread motifs);
- what's interactive (tap target, what a tap does, press feel, values from the backend);
- loop vs one-shot, artboard size (keep the Figma frame size), what to ignore (overlays).

If the look itself isn't designed yet (brand visuals), agree the story and get the design first —
this skill rebuilds designs, it doesn't invent them.

### 2. Extract from Figma
Run the snippets in `references/figma-extract.md` and save each result into `work/` with
`scripts/grab_result.py` (use_figma returns ≤ 64 KB and results only exist in the conversation):
- A → `tree.json` (base frame **plus** every variant-only node, e.g. the other frames' motifs)
  and, if there are colour variants, `trees/<label>.json` per frame;
- B → `boxes.json` (absolute boxes, render bounds, frame origins);
- C → `svg_p*.json` pages → `scripts/merge_svg_pages.py` → `svgs.json`;
- D → image fills via `download_assets` (raw files; optimised in step 5);
- E → `scripts/parse_motion.py red=<file> navy=<file> … -o work/motion.json`.

### 3. Describe the build in `work/config.json`
Copy `assets/config.example.json`. Labels (`red`, `navy`…) must match the parse_motion labels.
- `variant_slots`: layers that are *different art* per variant. The default variant's nodes mark
  where in the base tree the group goes; other variants' nodes are pulled from their frames.
- `wrappers`: an extra group around layers that need an interaction transform (press/pop) on
  top of their loop animation — two state-machine layers keying the same property fight, so
  give the interaction its own node.

### 4. Build and preview the master SVG
`scripts/build_master_svg.py --work work --config work/config.json` → `master.svg` + `svgmap.json`.
It reports rigs, image slots, anything animated it couldn't rig, and skipped leaves.
**Preview before importing**: serve `work/` with `python3 -m http.server --bind 127.0.0.1` and put
`master.svg` next to the Figma screenshot in the Browser pane. Fix here — it's far cheaper than
fixing in Rive. Textures/images are intentionally absent at this point.

### 5. Import and animate in Rive
Run in order (each writes state into `work/` for the next):
1. `import_svg.py --work work --artboard "Name" --expect-file "<Rive file>"` — uploads over HTTP
   (the editor is sandboxed and can't read your files), creates the artboard, instantiates the SVG,
   removes the default grey background.
2. `repivot.py --work work` — Rive's importer re-centres every group on its content; this moves
   each rig back to its Figma pivot without moving pixels. Re-running is safe (0 moves).
3. `apply_keyframes.py --work work [--name Loop --fps 60 --loop loop]` — keys the motion.
4. `optimize_images.py --work work --src SLOT=raw.png … [--density 2]` — resizes each image to
   box × density and keeps the smaller of WebP and quantised PNG (don't assume WebP: the Xmas stitch
   textures were 14 KB as PNG vs 120 KB as WebP). Then
   `add_images.py --work work --manifest work/images.json` — places them with Figma's opacity and
   blend mode at the right depth. `SLOT=asset:<id>` reuses an already uploaded asset.

`capture_artboard` and compare with the Figma screenshot.

### 6. Variants (themes)
`palette_from_trees.py --work work --trees red=… navy=… -o work/palette.json` finds every colour
that changes between frames (it reports gradient differences it won't key). Then
`apply_variants.py --work work --config work/config.json --palette work/palette.json --variants Red=red Navy=navy …`
creates one 1-frame `Theme_<V>` timeline per variant (colours + which variant group is visible).

### 7. Interaction
For "tap cycles the variants" (optionally with a 3D push-down button) use
`wire_switcher.py` — see its `--help`. It creates the view model (trigger + pressed boolean),
the Theme and Press layers, a transparent hit area and the listeners, then simulates one full
cycle and prints the sequence. For anything else, follow `references/state-machine-patterns.md`.
Defaults that users preferred: **instant switch** (`--crossfade-ms 0`), press that sinks onto the
extrusion while held and springs back on release, theme changes on **release** (click), not down.

### 8. Verify
- `simulateStateMachine` proves the logic, not the look.
- Play mode is the real check: the web editor needs the user signed in to rive.app in the Browser
  pane; if they can't, ask them to press Play in the desktop app and tap through, and tell them
  exactly what to look for. Don't use `export_file` for runtime tests (see gotchas).
- Check easy-to-miss motion: anything driven by CSS custom properties (e.g. `--motion-translate-x`
  shimmer sweeps), stepped (hold) keys, pivots of rotating parts.

### 9. Check weight, then hand off
Run `size_report.py --work work` and work through `references/file-size.md` until the file is
under budget (Swish: **200 KB**) with no needless decoded memory. The lessons from the lottie
optimisations apply here: big bitmaps, not vector count, are what cost size, memory and frame
time; pick WebP vs PNG per image; never ship 4× uploads; share one texture across themes;
delete unused artboards/assets; vectorise static text.

Tell the user (and app devs): artboard name/size, state machine name, view model + property
names and what drives each, which listener fires what, and the size/memory numbers. Don't export unless
asked; the final `.riv` should come from the desktop app's export, and leftover/test artboards
should be deleted or excluded so they don't bloat the file. For Swish's app runtime limits (data
binding only, no inputs/events from the app) see `references/state-machine-patterns.md`.

## Reference files
- `references/figma-extract.md` — the four use_figma snippets + how to save/page them.
- `references/gotchas.md` — every trap hit so far and its fix. **Skim it before step 4.**
- `references/state-machine-patterns.md` — loop/variant/press layers, triggers, listeners, data
  binding, runtime constraints, handoff template.
- `references/file-size.md` — the 200 KB budget, lessons from the lottie compression work, Rive
  size levers in payoff order, pre-hand-off checklist.
- `assets/config.example.json` — annotated config for build_master_svg / apply_variants.

## Scripts (all support `--help`; Rive-writing ones check the active file or accept `--dry-run`)
| script | does |
|---|---|
| `rive_mcp.py` | HTTP client for the Rive MCP (`call`, `upload`, `dump`) |
| `grab_result.py` | save a big tool result from the transcript / tool-results file |
| `merge_svg_pages.py` | join paged leaf-SVG exports |
| `parse_motion.py` | Figma motion CSS → keyframe tracks |
| `build_master_svg.py` | tree + boxes + svgs + motion → master.svg + svgmap.json |
| `import_svg.py` | upload, artboard, instantiate, dump objects |
| `repivot.py` | restore Figma pivots after import |
| `apply_keyframes.py` | key the motion onto one timeline |
| `optimize_images.py` | resize to box × density, keep smaller of WebP / pngquant+oxipng |
| `add_images.py` | textures/images with blend, opacity, z-order |
| `size_report.py` | budget check: image px, decoded MB, fonts, vertices, leftover artboards |
| `palette_from_trees.py` | colours that differ between variant frames |
| `apply_variants.py` | Theme_<V> pose timelines |
| `wire_switcher.py` | VM + state machine + hit area + listeners for tap-to-cycle (+ press) |
