---
name: figma-to-rive
description: Rebuild an animated Figma design in Rive with exact visuals and motion, editable vectors, data binding and working interactivity, using the Rive MCP, the Figma MCP, scripted bulk steps and a browser runtime preview. Use this whenever someone wants to bring a Figma frame, Figma Motion keyframes, a motion spec, a banner / masthead / sticker / takeover / progress or reward animation, or a set of themed variants into Rive, even if they only say "recreate this in Rive", "make this a .riv", "move this lottie to Rive", "tapping should switch the theme", "make the amount dynamic", or paste a Figma link and mention Rive. Also use it to add data binding, connect elements that show the same value (a progress bar and a "₹X to go" label), wire taps and presses, check fidelity against Figma, or slim down a Rive file.
---

# Figma → Rive

Rebuild a Figma frame and its Figma Motion timeline in Rive. The result should:
- look identical, with real, editable vectors (not baked images);
- move identically: same keys, eases, pivots and loop;
- be driven by data: every value that changes at runtime is a view-model property, and every
  element that shows it is bound to it;
- respond as designed: taps, presses and state changes in one state machine;
- stay light: under the app's size budget.

**Don't hand-build layers or keyframes one tool call at a time.** Extract the design and motion
from Figma once. Assemble a single *master SVG* whose groups already sit on the right pivots,
and import it in one go. Then apply hundreds of keyframes and colour keys from scripts that talk
to the Rive MCP over HTTP. A four-theme banner with about 60 animated layers per theme takes
about 25 minutes this way; by hand it takes a day and goes wrong.

Scripts live in this skill's `scripts/` folder. Run them with `python3 <skill>/scripts/<name>.py`;
all of them support `--help`.

## 0. Preflight

Read `references/setup.md` and run `scripts/doctor.py`. You need:
- Claude Code: the CLI, or the desktop app's Code tab. The Rive MCP is local, so claude.ai
  chat can't drive it.
- The Rive desktop app open, its MCP registered, and the target file as the **active tab**.
- The official Figma MCP, signed in. Load `figma:figma-use` before any `use_figma` call.
- `brew install webp pngquant oxipng`.
- A browser view for the runtime preview: the desktop app's Browser pane, Claude in Chrome, or
  the user's own browser.
- A work folder in the scratchpad (`work/`).

Fix what's missing yourself. Ask the user only for what a person must do: opening an app, signing
in, choosing or creating the Rive file.

## 1. Look and plan

Run `get_metadata` and `get_screenshot` on the frames, then `get_motion_context` with
`recursive: true` on every frame you'll use. Agree with the user:
- **Base and variants:** which frame is the base (the shared rig), and which are variants
  (themes, states). Do variants differ only in colour (→ palette), or in whole layers
  (→ variant groups)?
- **Motion:** loop or one-shot, what plays when, artboard size (keep the Figma frame size), what
  to ignore (overlays, annotations).
- **Data:** every element whose content or state comes from the app: amounts, names, ETAs,
  progress, unlock thresholds, images, themes. Note elements that show the **same fact** (a bar
  and its label, a counter and a badge): they must read one property. Write the **binding plan**
  (`references/data-binding.md` §1) and agree it before building.
- **Interaction:** tap targets, what each tap does, press feel, what the app needs to hear about.

If the look isn't designed yet, agree the story and get the design first. This skill rebuilds
designs; it doesn't invent them.

## 2. Extract from Figma

Run the snippets in `references/figma-extract.md`. Save each result into `work/` with
`grab_result.py`: `use_figma` returns at most 64 KB, and results only exist in the conversation.
- A → `tree.json` (the base frame, plus every variant-only node), and `trees/<label>.json` per
  frame if there are colour variants;
- B → `boxes.json` (absolute boxes, render bounds, frame origins);
- C → `svg_p*.json` pages → `merge_svg_pages.py` → `svgs.json`;
- D → image fills via `download_assets` (raw files; optimised in step 5);
- E → `parse_motion.py <label>=<file> … -o work/motion.json`;
- F → `work/figma.png` reference renders for the comparison in step 9.

## 3. Describe the build in `work/config.json`

Copy `assets/config.example.json`. Labels must match the `parse_motion.py` labels.
- `variant_slots`: layers that are *different art* per variant. The default variant's nodes mark
  where the group goes; the other variants' nodes are pulled from their frames.
- `wrappers`: an extra group around layers that need an interaction transform (press, pop) on top
  of their loop animation. Two state-machine layers keying the same property fight, so give the
  interaction its own node.
- Give nodes that will be **bound** (bars, live text, swapped images) clear names now. Their
  pivots matter: a bar that grows from the left needs its origin on the left edge.

## 4. Build and preview the master SVG

`build_master_svg.py --work work --config work/config.json` → `master.svg` + `svgmap.json`. It
reports rigs, image slots, anything animated it couldn't rig, and leaves it skipped. **Preview
before importing:** serve `work/` and put `master.svg` next to the Figma screenshot in the
browser view. Fix problems here; it's far cheaper than fixing them in Rive. Images are left out
on purpose at this point.

## 5. Import and animate in Rive

Run these in order; each writes its state into `work/` for the next:
1. `import_svg.py --work work --artboard "Name" --expect-file "<Rive file>"`: uploads over HTTP
   (the editor is sandboxed and can't read your files), creates the artboard, places the SVG and
   removes the default grey background.
2. `repivot.py --work work`: Rive's importer re-centres every group on its content. This moves
   each rig back to its Figma pivot without moving any pixels. Safe to re-run.
3. `apply_keyframes.py --work work [--name Loop --fps 60 --loop loop]`: keys the motion.
4. `optimize_images.py --work work --src SLOT=raw.png … [--density 2]`: resizes each image to
   box × density, and keeps whichever is smaller, WebP or quantised PNG. Flat or patterned
   textures are often far smaller as PNG; photos usually win as WebP.
   Then `add_images.py --work work --manifest work/images.json`, which places each image with
   Figma's opacity and blend mode, at the right depth.

`capture_artboard` and compare with the Figma screenshot before moving on.

## 6. Variants (themes, states)

`palette_from_trees.py --work work --trees a=… b=… -o work/palette.json` finds every colour that
changes between frames. It also reports gradient differences, which it won't key. Then
`apply_variants.py --work work --config work/config.json --palette work/palette.json --variants A=a B=b …`
creates one single-frame `Theme_<V>` timeline per variant (its colours, and which variant group
is visible). If the app picks the theme, select it with an `enum` property (data-binding.md).
If a tap cycles it, see step 8.

## 7. Data binding and connected elements

Follow `references/data-binding.md`. In short:
1. Create the view model from the binding plan, with the Default instance set to the Figma
   values, and bind it to the artboard.
2. Bind the raw values the app has. Work out everything else in the file: converters
   (`formula`, `rangeMapper`, `interpolator`, `rounder`, `convertToString`…) for continuous
   values, and state-machine conditions for changes of state.
3. **Connected elements read one property.** A progress bar, its chaser and its "₹X to unlock"
   label all bind to `cartValue` (and `unlockAt`), each through its own converter chain. The
   label counts in step with the bar because both use the same interpolator duration. The
   "unlocked" state is a condition `cartValue >= unlockAt`, not a separate boolean.
4. Strings bind to **text runs**. Keep fixed words as static runs, give the text box room for the
   longest value, and subset its font.

## 8. Interaction

For a tap that cycles variants, optionally with a 3D push-down button, use `wire_switcher.py`
(see `--help`). It creates the view model trigger and pressed boolean, the Theme and Press
layers, a transparent hit area and the listeners. Then it simulates one full cycle and prints the
sequence. For anything else, follow `references/state-machine-patterns.md`.
Defaults users preferred:
- theme switches are **instant** (`--crossfade-ms 0`);
- a button press **sinks onto its extrusion** while held and springs back on release, not a
  scale pop;
- the action happens on **release** (click), so dragging off cancels.

Any tap the app must react to fires a trigger property that the app observes.

## 9. Verify

Follow `references/verification.md`:
1. **Static:** `capture_artboard` against the Figma screenshot, for every variant and key pose.
2. **Motion:** key counts, eases, holds, pivots and the loop seam.
3. **Logic:** `animation_editor` → `simulateStateMachine` with the binding plan's test table.
4. **Runtime:** `preview.py --export --ref work/figma.png` plays the `.riv` in the official web
   runtime, in the browser view. It has live controls for every view-model property, Figma
   side-by-side, overlay and difference modes, and `window.__rive` for scripted checks. Run every
   row of the test table, including edge values (0, the threshold, over the threshold, huge
   numbers), and screenshot the results. If the MCP export is missing your artboard, ask the user
   for a desktop export.
5. Hand the app team the platform-specific checks.

## 10. Check the weight, then hand off

Run `size_report.py --work work` and work through `references/file-size.md` until the file is
under the app's budget (200 KB is a good default for banners) with no needless decoded memory.
Big bitmaps, not vector count, are what cost size, memory and frame time. Pick WebP or PNG per
image, never ship 4× uploads, share one texture across themes, delete unused artboards and
assets, and vectorise static text.

Hand off with the template in `references/state-machine-patterns.md`: artboard name and size,
state machine, the view model with each property's type, default, what sets it and what it
drives, listeners, the test table, and the size and memory numbers. Don't export unless asked.
The final `.riv` comes from the desktop app's export, with test artboards deleted first.

## Reference files
- `references/setup.md`: Rive MCP, Figma MCP, image tools, browser view; checks and fixes.
- `references/figma-extract.md`: the `use_figma` snippets (structure, boxes, SVGs, images,
  motion, reference PNG) and how to page and save them.
- `references/data-binding.md`: finding bindable elements, the binding plan, naming and type
  rules, converters, the progress / chaser / label recipe, app signals, runtime support.
- `references/state-machine-patterns.md`: layers, triggers, listeners, presses, hand-off template.
- `references/verification.md`: the checking ladder and the runtime preview.
- `references/gotchas.md`: every trap hit so far, and its fix. **Skim it before step 4.**
- `references/file-size.md`: budget, lessons from Lottie optimisation, Rive size levers, checklist.
- `assets/config.example.json`: an annotated config for `build_master_svg` and `apply_variants`.

## Scripts (Rive-writing ones check the active file or accept `--dry-run`)
| script | does |
|---|---|
| `doctor.py` | preflight: Python, Rive MCP and active tab, image tools |
| `rive_mcp.py` | HTTP client for the Rive MCP (`call`, `upload`, `dump`, `export`) |
| `grab_result.py` | save a big tool result from the transcript or a tool-results file |
| `merge_svg_pages.py` | join paged leaf-SVG exports |
| `parse_motion.py` | Figma motion CSS → keyframe tracks |
| `build_master_svg.py` | tree + boxes + svgs + motion → master.svg + svgmap.json |
| `import_svg.py` | upload, artboard, place, dump objects |
| `repivot.py` | restore Figma pivots after import |
| `apply_keyframes.py` | key the motion onto one timeline |
| `optimize_images.py` | resize to box × density, keep the smaller of WebP and pngquant+oxipng |
| `add_images.py` | images with blend mode, opacity and z-order |
| `palette_from_trees.py` | colours that differ between variant frames |
| `apply_variants.py` | `Theme_<V>` pose timelines |
| `wire_switcher.py` | view model + state machine + hit area + listeners for tap-to-cycle (+ press) |
| `preview.py` + `preview.html` | runtime preview: view-model controls, Figma compare, scripted checks |
| `size_report.py` | budget check: image pixels, decoded MB, fonts, vertices, leftover artboards |
