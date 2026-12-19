# State machine and interaction patterns

Use `animation_editor` (state machines, layers, transitions, conditions, keyframes,
`simulateStateMachine`), `create_listeners` and `viewmodel_editor`. Data binding has its own
guide: `data-binding.md`.

Prefer one state machine with several layers, each owning different properties. Reuse the
artboard's default timeline and state machine (rename them) rather than creating extra ones.

## Layers that work
| layer | states | driven by |
|---|---|---|
| Loop | Entry → `Loop` (looping timeline) | nothing: always plays |
| Variant / Theme | Entry → V1, V1 → V2 → … → V1 | a trigger on each transition, or an enum value |
| Status | Locked ⇄ Unlocked, Idle → Celebrate | number conditions (`cartValue >= unlockAt`) or an enum |
| Press | Entry → Idle ⇄ Pressed (single-frame poses) | boolean `pressed == true/false` |
| Intro / Replay | Entry → Intro → Rest; Rest → Intro on trigger | a `replay` trigger |

- A state holds its timeline's last frame, so **single-frame "pose" timelines** are the cleanest
  way to switch colours or visibility. Transition duration 0 is instant; more than 0 crossfades
  (cubic 0.42/0/0.58/1).
- One trigger can drive transitions on several layers in the same frame.
- A state can't transition to itself. Go through an Idle or Rest state to fire it again.
- To return when an animation ends (Pop → Idle at 100%): flags 12, exit time 100.
- Conditions can compare one view-model property with another (right comparator
  `valueType: viewModelType`). Use that for thresholds instead of adding a boolean.
- Two layers keying the same property fight. Give the interaction its own wrapper node
  (`wrappers` in the config).

## Interaction patterns
- **Hit area:** a transparent rectangle (fill `#00ffffff`) in the interaction wrapper, sent to
  the front, a bit larger than the visual button (at least 40 px tall for thumbs). Listeners
  need a target; for artboard-wide taps, use a full-size transparent shape.
- **Tap that does something:** a `click` listener → `viewModelChange` on a trigger (no value
  means fire). It fires on release inside the hit area, so dragging off cancels. The app observes
  the same trigger.
- **3D push-down press:** Figma buttons are usually a face over a darker "depth" layer offset a
  few px down. The press pose moves the face (and anything riding on it, like a shimmer) down by
  about 90% of that offset, and fades the drop shadow to about 55%. A `down` listener sets
  `pressed = true`; `up` and `exit` set it false. Idle → Pressed takes 60 ms with an ease,
  Pressed → Idle 180 ms ease-out. Don't scale the button group: people read that as a pop, not
  a press.
- **Hover (web):** `enter`/`exit` listeners on a boolean, with conditions on the transitions.
- **Drag/scrub:** a `drag` listener with a two-way bind on a number property (`data-binding.md` §5).

## Hand-off template
```
Artboard: <name>, <w>×<h>, transparent background
State machine: <name> (default). Layers: Loop, Theme, Status, Press
View model: <VM> (instance Default, bound to the artboard)
  property      type     default  set by  drives
  cartValue     number   110      app     fill + chaser width, "₹X to unlock", Unlocked state
  unlockAt      number   149      app     same (threshold)
  ctaTapped     trigger  -        file    fired on tap of <target>; app opens <page>
  pressed       boolean  false    file    held state of the button (read-only for the app)
Themes: A → B → C → A, instant
Test table: <the rows from the binding plan, all passing in the runtime preview>
Weight: N KB (.riv from desktop export), images N KB, decoded N MB. Test artboards removed.
Runtime notes: <runtime + version the app ships, anything it doesn't support>
```
