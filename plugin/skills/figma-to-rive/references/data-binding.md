# Data binding and connected elements

A rebuild is only done when the app can drive it. Plan the data before wiring anything. Every
value that changes at runtime gets one view-model property, and every element that shows that
value is bound to it. Elements that show the same fact, like a progress bar and an "₹40 to go"
label, must read the same property, so they can't disagree.

Tools: `viewmodel_editor` (view models, properties, instances, converters, binds),
`create_listeners` (taps and drags that write to the view model) and `animation_editor`
(conditions on view-model properties; `simulateStateMachine` to test).

## 1. Find what should be bound (during step 1, "Look")

Go through the design and the brief, and list every element that:

| looks like | usually becomes |
|---|---|
| text that varies per user/order (amount, name, ETA, count) | `number` or `string`, bound to a **text run** |
| a bar, ring, gauge, slider or meter | `number`, bound to width / trim end / x through converters |
| something that appears, unlocks or changes state | `enum` or `number` compared in a state-machine condition |
| a colour or theme that the app picks | `color` properties, or an `enum` that selects theme states |
| a photo, logo or avatar from the backend | `image` property |
| a tap the app must hear about | `trigger` that a listener fires (the app observes it) |
| a replay or "play now" the app requests | `trigger` that the state machine listens to |
| N repeated cards or rows | a nested view model per item, in a `list` |

Then write a binding plan and agree it with the user (and the app developer, if there is one)
before building:

```
Property      Type     Set by  Default  Drives
cartValue     number   app     110      fill width, chaser width, remaining text, unlocked state
unlockAt      number   app     149      same (the threshold)
ctaTapped     trigger  file    -        app opens the pass page
```

## 2. Rules that keep it robust

- **One source of truth.** Bind the raw values the app already has (`cartValue`, `unlockAt`).
  Work out derived values (fraction, remaining amount, "is unlocked") inside the file with
  converters and conditions. Don't add `progress` or `remaining` properties the app has to keep in
  step: sooner or later they disagree.
- **Names:** camelCase, usable in code as-is. Nouns for values (`amountSaved`, `etaMinutes`),
  verbs or events for triggers (`replay`, `ctaTapped`), `is…`/`has…` for booleans. Put units in
  the name when they're ambiguous.
- **Types:** use `number` for anything with arithmetic (never a string of digits). Use `enum`
  for a fixed set of states (`locked / unlocking / unlocked`) instead of several booleans that
  can contradict each other. Use `string` only for free text.
- **Defaults:** set the Default instance to the values in the Figma design, so the editor, the
  first frame and the screenshots all match the design.
- **Continuous values bind directly; changes of state go through the state machine.** A width
  that follows a number is a bind. "Unlocked" with a celebration is a transition with a condition.
- **Text:** bind strings to the **text run**, not the Text object. Keep the label's fixed parts
  (`₹`, "to unlock") as separate static runs in the same text, so only the number is live. Give
  the text box room for the longest value, and test it. Live text keeps its font embedded, so
  subset it to the glyphs it can show (digits, currency, the letters used).
- **Bind to properties that don't distort.** Scaling a rounded bar squashes its corners. Bind the
  rectangle's width instead, with the origin on the edge it grows from, or use a trim path for
  rings and strokes.
- **Guard the maths.** Clamp fractions to 0–1, keep a minimum width so a pill doesn't turn
  inside out, and avoid dividing by zero (`max({{VM/unlockAt}}, 1)`).
- **Pivots matter here too.** A bar that grows from the left needs its origin on the left edge.
  `repivot.py` restores Figma pivots; check bound nodes after import.

## 3. Converters (createConverters)

| converter | use it for |
|---|---|
| `formula` | arithmetic: `{Input}` is the bound value, `{{ViewModel/prop}}` reads another number property; has min, max, round, floor, ceil, pow, sqrt, trig |
| `rangeMapper` | map one range to another (0–1 → 0–280 px), with clamping |
| `interpolator` | ease a value towards each new target over time: counting numbers, chasers, smooth bars |
| `rounder` | fix decimals before display |
| `convertToString` | number → text (set its round flag, or follow it with `removeZeros`, or `12` shows as `12.0`) |
| `removeZeros`, `stringPad`, `stringTrim` | tidy text (`07` with stringPad) |
| `operation` | add/multiply by a constant or another property |
| `boolNegate` | invert a boolean |
| `convertToNumber` | string → number |
| `numberToList`, `listToLength` | drive lists from a count, or show a list's length |
| `group` | chain several converters, in order, as one |

Check `listConverters` first and reuse a match: converters can't be deleted from the MCP, so a
mistake stays in the file's data panel for the user to remove. Tune settings such as the
interpolator's duration and curve, or the rangeMapper's ranges and clamping, with
`query_property_keys` on the converter id, then `set_property_values`.

Find an object's bindable keys with `query_property_keys` and `binds: true`. Common ones:
x 13, y 14, rotation 15, scaleX 16, scaleY 17, opacity 18, SolidColor colour 37; on a Rectangle,
width 20, height 21, originX 123, originY 124 (0 = left/top edge, 0.5 = centre). Look up trim
ends, text run values and anything else each time rather than guessing.

## 4. Recipe: progress bar, chaser and "₹X to unlock" from one value

The design: a track, a solid fill showing how far you are, a lighter chaser that leads or
trails the fill when the value changes, a label "₹39 more to unlock", and a celebration when
you reach the goal. The app sets two numbers: `cartValue` and `unlockAt`.

1. **View model** `UnlockProgress`: `cartValue` (number), `unlockAt` (number), optionally
   `ctaTapped` (trigger). Default instance: the Figma values (say 110 and 149). Bind it to the
   artboard (`bindViewModelToArtboard`).
2. **Shared fraction**, as a formula converter `Fraction`:
   `min(1, max(0, {Input} / max({{UnlockProgress/unlockAt}}, 1)))`
3. **Fill width:** a group converter `FillWidth` = [`Fraction`, formula
   `max(12, {Input} * 280)`], where 280 is the track width and 12 the pill's minimum (its height).
   Bind `cartValue` → the fill rectangle's width (key 20). Set its originX (123) to 0 and place
   it on the track's left edge, so it grows to the right.
4. **Chaser:** a second, lighter rectangle under the fill. Group converter `ChaserWidth` =
   [`FillWidth`, `interpolator` (e.g. 600 ms, ease-out)]. Bind `cartValue` → its width.
   - Leading chaser (good for gains): put the interpolator on the **fill** instead, so the chaser
     jumps to the new value and the fill catches up.
   - Trailing chaser (good for losses): keep it on the chaser, as above.
5. **Label number:** group converter `RemainingText` = [formula
   `max(0, {{UnlockProgress/unlockAt}} - {Input})`, `interpolator` (same duration as the
   bar, so the count and the bar move together), `rounder` (0 decimals), `convertToString`].
   Bind `cartValue` → the number's text run. "₹" and " more to unlock" are static runs.
6. **Unlocked state:** in the state machine, `Progress → Unlocked` with the condition
   `cartValue >= unlockAt` (right comparator `valueType: viewModelType`, the `unlockAt` id), and
   the reverse `cartValue < unlockAt`. The Unlocked state plays the celebration and swaps the
   label (for example "Unlocked!" in place of the remaining-amount runs). No `isUnlocked` boolean
   is needed.
7. **Test** (`simulateStateMachine`, then the runtime preview), with `unlockAt` = 149:

   | cartValue | expect |
   |---|---|
   | 0 | minimum-width pill, "₹149 more to unlock" |
   | 110 | about 74% fill, "₹39" |
   | 148 | nearly full, "₹1", not unlocked |
   | 149 | full, Unlocked state, celebration once |
   | 400 | still full (clamped), still unlocked |
   | 149 → 90 | returns to Progress; the chaser trails down |

   Also try `unlockAt` = 0, a large amount like 12,450 (does the label fit?) and decimals.

The same shape covers rings (bind the trim path's end to `Fraction × 100`), step meters
(`floor` in the formula, or `numberToList`), countdowns (number → `stringPad` for `07`) and
counters that tick up (interpolator + rounder).

## 5. Signals between the file and the app

- **File → app:** a listener (`click` on a hit area) does `viewModelChange` on a trigger
  property. The app observes the trigger. Prefer this to Rive Events, which are legacy for
  runtime signalling.
- **App → file:** the app sets values or fires triggers. Transitions with conditions on those
  properties react to them.
- **Two-way:** for draggable controls, make the bind `twoWay` (`modifyDataBind`) so a drag
  writes back to the property.
- **Repeated components:** give each placement its own nested view model
  (`bindViewModelToComponent`), and use relative binds inside the component so one design serves
  every copy.

## 6. Check the app's runtime first

Data binding needs a recent runtime: Rive's web 2.x, and current iOS, Android and React Native
packages. Ask which runtime and version the app ships, and stick to what it supports. Some
wrappers support data binding only: for example, Swish's React Native wrapper (0.5.x) throws on
state-machine inputs, text runs and Rive Events set from the view. When that applies, drive
everything through view-model properties and expose nothing else.

Put the binding plan in the hand-off, with each property's type, default, what sets it and what
it drives (template in `state-machine-patterns.md`).
