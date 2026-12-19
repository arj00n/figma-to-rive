# figma-to-rive

A Claude skill that rebuilds an animated Figma design in Rive: the same look and motion
(Figma Motion keyframes, themed variants), real editable vectors, data binding the app can
drive, and a working state machine. It drives the Rive editor through the Rive MCP and does
the bulk steps with bundled scripts: extraction, re-pivoting, keyframing, theming and
file-size checks. It checks the result against the design in a browser, using Rive's own web
runtime.

What it covers:
- **Setup:** checks the Rive MCP and active file, the Figma MCP, image tools and a browser view,
  and fixes or explains what's missing (`scripts/doctor.py`, `references/setup.md`).
- **Exact design and motion:** layer tree, boxes, vector art and keyframes from Figma, assembled
  into one master SVG on the right pivots, then keyed in Rive by script.
- **Data binding:** a binding plan for every runtime value, with naming and type rules and
  converter chains. Elements that show the same fact (a progress bar, its chaser and a
  "₹X to unlock" label) read one property (`references/data-binding.md`).
- **Interaction:** tap-to-cycle themes, 3D button presses, triggers the app can observe.
- **Verification:** captures against Figma, state-machine simulation, and a runtime preview with
  a control for every view-model property and side-by-side, overlay and difference comparison
  with Figma (`scripts/preview.py`, `references/verification.md`).
- **Weight:** a size report and the lessons from optimising Lotties for production
  (`references/file-size.md`).

## Install (Claude Code)

```
/plugin marketplace add arj00n/figma-to-rive
/plugin install figma-to-rive@figma-to-rive
```

Without the marketplace: download `figma-to-rive.zip` from the
[latest release](https://github.com/arj00n/figma-to-rive/releases/latest) and run
`unzip -o figma-to-rive.zip -d ~/.claude/skills`.

Building needs Claude Code (the CLI or the desktop app's Code tab), because the Rive MCP runs
on your machine. On claude.ai the skill can only plan.

## Setup

1. The Rive desktop app open, with its MCP connected:
   ```
   claude mcp add --transport http rive http://127.0.0.1:9791/mcp
   ```
2. The official Figma MCP: `/plugin install figma@claude-plugins-official`, then `/mcp` to sign in.
3. Image tools: `brew install webp pngquant oxipng`.

Claude runs `scripts/doctor.py` at the start of a build and tells you what's missing.

## Use

Open the target Rive file, then ask Claude, for example:

- "Recreate this Figma animation in Rive: `<link>`. Each tap on the CTA should switch theme."
- "The progress bar and the '₹X more to unlock' label should both come from the cart value and
  the unlock amount, with a chaser on the bar and a celebration when it unlocks."
- "Check this Rive file against the Figma frame and test every data-bound value."
- "Check this Rive file's weight against a 200 KB budget."

## Layout

- `plugin/skills/figma-to-rive/SKILL.md`: the workflow.
- `references/`: setup, Figma extraction snippets, data binding, state-machine patterns,
  verification, gotchas, file size.
- `scripts/`: Rive MCP client, the bulk build steps, the preflight check and the runtime preview
  (`--help` on each).
- `assets/config.example.json`: an example build config.
