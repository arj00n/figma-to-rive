# State machine & data binding patterns

Use `animation_editor` (state machines, layers, transitions, conditions, keyframes),
`viewmodel_editor` (view models, properties, binds, converters) and `create_listeners`.
Prefer one state machine with several layers; each layer owns different properties.

## Layers that worked
| layer | states | driven by |
|---|---|---|
| Loop | Entry → `Loop` (looping timeline) | nothing — always plays |
| Theme / Variant | Entry → V1, V1→V2→…→V1 | trigger condition on each transition |
| Press | Entry → Idle ⇄ Pressed (1-frame poses) | boolean `ctaPressed == true/false` |

- A state holds its timeline's last frame, so **1-frame "pose" timelines** are the cleanest way
  to switch colours/visibility. Transition duration 0 = instant; >0 = crossfade (cubic 0.42/0/0.58/1).
- One trigger can drive transitions on several layers in the same frame (verified).
- A state can't transition to itself; use an Idle/Rest state to re-fire.
- Exit-time return (Pop → Idle at 100%): flags 12, exit time 100.

## Interaction patterns
- **Hit area**: a transparent parametric rect (fill `#00ffffff`) placed in the interaction
  wrapper, sent to front, a bit larger than the visual button (≥ 40 px tall for thumbs).
- **Tap that switches**: `click` listener → `viewModelChange` on a trigger (no value = fire).
  Fires on release inside the hit area, so dragging off cancels.
- **3D push-down press**: Figma buttons are usually a face over a darker "depth" layer offset a
  few px down. Press pose moves the face (and anything riding on it, e.g. shimmer) down by
  ~90% of the offset and fades the drop shadow (~55%); `down` sets `pressed=true`,
  `up`+`exit` set it false; Idle→Pressed 60 ms ease, Pressed→Idle 180 ms ease-out.
  Don't scale the button group — users read that as a pop, not a press.
- **Backend values**: number property bound to a text run through a converter group
  (round/convertToString with flags=1, or + removeZeros); strings bind to the **text run**, not
  the Text object.

## Swish app runtime (React Native `@rive-app/react-native` 0.5.x)
- Drive everything through **data binding**; state-machine inputs, text runs and Rive events on
  the view throw. Expose triggers/booleans/numbers on the artboard's view model.
- Name view-model properties in camelCase the app can use as-is (`switchSweater`, `ctaPressed`).
- `Fit.Layout` scale = (viewWidth / artboardWidth) × PixelRatio.

## Handoff template
```
Artboard: <name>, <w>×<h>, transparent background
State machine: <name> (default) — layers: Loop, Theme, Press
View model: <VM> (instance Default, bound to the artboard)
  - <trigger> (trigger): <what it does>; fired by tapping <target>, app can fire it too
  - <bool> (boolean): set by the file while the button is held (read-only for the app)
Themes cycle: A → B → C → D → A, instant
Weight: textures ~N KB (WebP 2×); export from the desktop app, delete test artboards first
```
