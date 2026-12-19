# figma-to-rive

A Claude skill that rebuilds an animated Figma design (Figma Motion keyframes, themed variants) in Rive, with exact motion, editable vectors and a working state machine. It drives the Rive editor through the Rive MCP and does the bulk steps (extraction, re-pivoting, keyframing, theming, file-size checks) with bundled scripts.

## Install

Claude Code:

```
/plugin marketplace add arj00n/figma-to-rive
/plugin install figma-to-rive@figma-to-rive
```

claude.ai: download `figma-to-rive.zip` from the [latest release](https://github.com/arj00n/figma-to-rive/releases/latest) and upload it under Settings → Capabilities → Skills.

## Setup

1. Rive desktop app open, with its MCP connected:
   ```
   claude mcp add --transport http rive http://127.0.0.1:9791/mcp
   ```
2. The official Figma MCP connected (`/mcp` in Claude Code, or the Figma connector on claude.ai).
3. Python 3, plus the image tools:
   ```
   brew install webp pngquant oxipng
   ```

## Use

Open the target Rive file, then ask Claude, for example:

- "Recreate this Figma animation in Rive: `<link>`. Each tap on the CTA should switch theme."
- "Bring these 4 HM variants into one Rive artboard with a theme switcher."
- "Check this Rive file's weight against the 200 KB budget."

## Layout

- `plugin/skills/figma-to-rive/SKILL.md`: the workflow.
- `references/`: Figma extraction snippets, gotchas, state-machine patterns, file-size guide.
- `scripts/`: Rive MCP client and the bulk build steps (`--help` on each).
- `assets/config.example.json`: a worked config.

First built on the Xmas "Switch sweater" HM (Dec 2026). The scripts reproduce the hand-verified build exactly: 95 rigs, 1,064 keys, 63 theme colours and the tap cycle.
