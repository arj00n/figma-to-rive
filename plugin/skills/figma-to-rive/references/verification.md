# Verification: prove it matches, moves and responds

Check in this order. Each step catches what the one before can't. Look for yourself rather than
asking the user to; hand them a checklist only for what your tools can't reach.

## 1. Static fidelity: does each pose look like Figma?

- `capture_artboard` (longEdge 1024 for detail) next to `get_screenshot` of the same Figma frame.
  Compare layout, colours, stroke weights, corner radii, text position, clipping and draw order.
- Check every variant, and the start, middle and end poses of each animation.
- Fix differences in the master SVG (step 4) when you can. It's cheaper than fixing them in Rive.

## 2. Motion: does it move like Figma?

- Compare `parse_motion.py`'s summary (tracks, keys, durations) with `queryKeyFrames` counts.
  Every animated Figma layer should have keys.
- Check what's easy to miss: eases (cubic values copied, not "linear"), hold keys for stepped
  motion, rotating parts' pivots, anything driven by CSS custom properties (for example
  `--motion-translate-x` sweeps), and the loop seam (frame 0 equals the last frame).

## 3. Logic: does the state machine do what the plan says?

`animation_editor` → `simulateStateMachine` with `inputs` from the binding plan's test table
(set numbers, fire triggers, at given frames). Read the trace: the states entered, the
transitions taken, the resting state per layer. An empty trace means nothing fired. It proves
logic and binds, but not pixels or listeners: listeners need a pointer.

## 4. Runtime: the real thing, in a browser

`scripts/preview.py` plays the exported `.riv` in the official Rive web runtime. WebGL2 there is
the Rive Renderer, the renderer the mobile runtimes use.

```
python3 <skill>/scripts/preview.py --export --work work --ref work/figma.png --artboard "Name"
```

- `--export` writes the active Rive tab to `work/preview/` through the MCP (the editor is
  sandboxed, so the bytes come back inline). **It can leave out artboards created through the
  MCP in this session.** The page logs which artboards the file contains. If yours is missing,
  ask the user to export from the desktop app (Export → For runtime) into the work folder, then
  run `preview.py --riv <that file>`.
- Serve the folder and open it in a browser view (`setup.md` §5).
- **The page:** artboard and state-machine pickers; a control for every view-model property
  (number slider and field, text, checkbox, Fire button for triggers, colour, enum, nested
  view models), each updating live when the file itself changes a value; a log of state changes
  and triggers; and, with `--ref`, the Figma PNG side by side, as an overlay with an opacity
  slider, or as a difference blend (identical pixels go black).
- **Scripted checks:** `window.__rive` is the live instance. Run the test table from the
  binding plan with `javascript_tool`, and screenshot each case:
  ```js
  const vm = __rive.viewModelInstance;
  vm.number('cartValue').value = 148; vm.trigger('replay').trigger();
  await new Promise(r => setTimeout(r, 800)); __rive.drawFrame();
  ```
- **Tap and press:** click the canvas with `computer` and watch the log for triggers and states.
- **Blank canvas?** A hidden Browser pane pauses animation frames. Show the pane, or call
  `__rive.drawFrame()` before each screenshot.

Reference PNG: export the Figma frame at 1× the artboard size. `download_assets` is fine for
opaque frames. For transparent ones use `use_figma` `exportAsync` (see `figma-extract.md` §F),
since `download_assets` and `get_screenshot` flatten transparency onto grey.

## 5. On the device

The app team's runtime has the final say. Give them the binding plan's test table, and ask
them to check the cases that depend on the platform: fonts, very long values, the tap target
size, and frame time on a low-end phone.

## Before you call it done

- [ ] Every variant and key pose checked against Figma (capture or preview diff)
- [ ] Every animated Figma layer has keys; eases, holds, pivots and the loop seam checked
- [ ] Every row of the binding plan's test table passes in the runtime preview
- [ ] Taps fire the right trigger; presses feel right; nothing else on the artboard eats taps
- [ ] Weight under budget (`file-size.md`)
