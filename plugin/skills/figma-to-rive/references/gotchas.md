# Gotchas (Figma → Rive)

Each of these cost real time once. Symptom → cause → fix.

## Figma side
- **use_figma result over 64 KB → "Return value exceeds"** — split by root, page leaf SVGs
  (snippet C `START`), dedupe identical bodies. Save results with `grab_result.py`.
- **Exported SVG content is offset** (paths at negative coords, art shifted by a stroke's half
  width) — Figma places SVG `(0,0)` at the layer's *absoluteRenderBounds*, not its box. Read
  render bounds in snippet B; the builder uses them. Masks/frames that clip a layer shrink its
  render bounds too — still consistent.
- **"Failed to export node … no visible layers"** — layers at opacity 0 (alternate poses, off
  lights) and mask nodes don't export. Rebuild from `vectorPaths` (node-local → place at the box).
  Rotated/masked gradient rectangles may still fail → the builder redraws them from the tree.
- **Stroke-only shapes render filled black** after stripping the `<svg>` wrapper — the wrapper's
  `fill="none"` was inherited. The builder puts `fill="none"` on every leaf group.
- **Motion missing for one layer** — keyframe names containing custom properties
  (`kf_…_--motion-translate-x_0`) need `[\w-]+` in the regex (fixed in parse_motion.py). Check the
  `props` summary for `motion-translate-x/y`. That property's translation is along the *screen* x
  even on rotated layers (Figma wraps it in inverse/forward design matrices).
- `get_motion_context` `transform-origin: 0 0` = top-left pivot; `50% 50%` = centre. Steps are
  `step-end` (hold until next key). All durations so far were one shared loop; mixed durations
  get a warning.

## Rive importer / editor
- **Rotations and scales pivot around the wrong point** — the SVG importer re-centres every
  group's origin on its content bounds, ignoring your `translate()`. Run `repivot.py` (moves the
  node to the Figma pivot, shifts children back). `computedWorldX/Y` (808/809) are lazily
  updated — read local x/y (13/14) right after writing.
- **Draw order**: first child draws on top. `reorder_objects` only steps (`sendToFront`,
  `sendBackward`…) and needs a parent (artboards can't be reordered).
- **Clip masks** import as `ClippingShape` + a source shape at the root; leave both.
- **New artboards** come with a grey background fill, `Timeline 1` and `State Machine 1`. Remove
  the fill for transparent banners; reuse (rename) the default timeline and state machine.
- **Tool calls follow the active tab** — check `session_info` / `--expect-file` before writing.
- **Upload from disk fails ("Operation not permitted")** — the editor is sandboxed. Upload as a
  data URI over HTTP (`rive_mcp.py upload`).
- **Formula converter text can't be edited** via MCP; create a new converter and rebind.
- Property keys: x 13, y 14, rotation 15, scaleX 16, scaleY 17, opacity 18, name 4 (55 for
  animations/state machines, 138 for layers, 944 for state names), SolidColor colour 37,
  drawable blend mode 23 (overlay = 15), transition duration 158 (ms), flags 152
  (4 = exit time, 8 = exit time is %), exit time 160, animation fps 56 / duration 57 (frames) /
  loop 59 (0 oneShot, 1 loop, 2 pingPong). Scale/opacity are set in % (100 = 1).

## Verification / export
- **`export_file` leaves out artboards created through the MCP** in the same session (seen
  again Dec 2026: the export had only the older artboard). Its bytes are fine for the artboards
  it does include. The runtime preview logs which artboards a `.riv` contains; if yours is
  missing, ask the user to export from the desktop app (Export → For runtime).
- **`export_file` can't write to your folders** (the editor is sandboxed). `rive_mcp.py export`
  asks for the bytes inline and writes them itself.
- **Web editor play mode needs rive.app sign-in** in the browser. The runtime preview
  (`preview.py`) needs none; use it instead, or ask the user to check in the desktop app (Play,
  then interact) with a concrete checklist.
- **Runtime preview canvas is blank** while the Browser pane is hidden: animation frames pause.
  Show the pane, or call `__rive.drawFrame()` before screenshots.
- `simulateStateMachine` drives view-model properties directly; it proves transitions, not that
  a listener fires — that needs play mode.
- Number → text bindings print `12.0` unless the convertToString converter has `flags=1`
  (round) or a removeZeros step follows.

## Data binding
- **Text doesn't update:** strings bind to the text **run**, not the Text object.
- **Bar corners squash:** you bound scaleX. Bind the rectangle's width (key 20) with originX 0.
- **Bar grows from the middle:** the origin is centred. Set originX (123) to 0 and move the
  rectangle to the track's left edge.
- **Value jumps instead of animating:** add an `interpolator` to the converter chain. Use the
  same duration on every element that shows that value, so they move together.
- **A converter made by mistake can't be deleted from the MCP.** `listConverters` first and
  reuse; tell the user about strays so they can remove them in the data panel.
- **`simulateStateMachine` passes but taps do nothing:** simulation sets properties directly;
  check that the listener has a target and the hit area is on top, in the runtime preview.
- Feathered glows render only with the Rive Renderer (webgl2); Canvas2D draws hard edges.

## File weight
- Full guide: `references/file-size.md`. Don't assume WebP is smaller: a set of knitted
  textures was 120 KB as WebP and 14 KB as quantised PNG at 2×. Let `optimize_images.py` decide.
- Pixel art is vertex-heavy (one banner: 14k vertices, about 100–150 KB).
- Unused assets and old artboards stay in the file until deleted — clean them before export.
