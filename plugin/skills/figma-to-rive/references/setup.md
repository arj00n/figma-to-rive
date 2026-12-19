# Setup and preflight

Run this before the first build in a session. Each piece has a check, a fix, and a fallback.
Do the checks yourself, and give the user only the steps a person has to do, such as signing in
or opening an app.

Start with `python3 <skill>/scripts/doctor.py`. It checks Python, the Rive MCP, which Rive tab is
active and the image tools, and prints a fix for each one that fails. The Figma connection and
the browser view can't be checked from a script, so check those with the tools below.

## 1. Claude Code

The Rive MCP runs on the user's machine (`127.0.0.1`), so the build needs Claude Code: the CLI,
or the desktop app's Code tab. claude.ai chat can't reach a local MCP. It can still plan the
build and write the binding plan.

## 2. Rive desktop app and its MCP

- **Check:** `python3 <skill>/scripts/rive_mcp.py call session_info`. It should list the open
  files and the active tab.
- **Fix:** open the Rive desktop app (its MCP server listens on `127.0.0.1:9791` while the app is
  running). Then register it once:
  ```
  claude mcp add --transport http rive http://127.0.0.1:9791/mcp
  ```
  Start a new Claude session so the `mcp__rive__*` tools load. The scripts talk to the same
  server over HTTP, so they work even before the tools load.
- **Active tab:** every Rive call acts on the focused tab, and users switch tabs. Agree which
  file to use, ask the user to keep it in front, and pass `--expect-file` to the scripts.
  The scripts stop if another tab is in front.
- **New file?** Ask the user to create it in the desktop app and name it. The MCP edits open
  files; it doesn't create them.

## 3. Figma MCP (official)

- **Check:** call the Figma `whoami` tool, then `get_metadata` on the link the user gave you.
- **Fix:** in Claude Code, install the Figma plugin (`/plugin install figma@claude-plugins-official`)
  or add the remote server (`claude mcp add --transport http figma https://mcp.figma.com/mcp`).
  Then the user runs `/mcp` and signs in. They need view access to the file; motion data needs
  Figma Motion on the frames.
- Load the `figma:figma-use` skill before any `use_figma` call. Call `create_session` once and
  pass its `sessionId` to every call.

## 4. Image tools

`brew install webp pngquant oxipng`. `optimize_images.py` needs all three, plus `sips`, which
ships with macOS.

## 5. A browser view for visual checks

Use the first of these that's available:

1. **Claude desktop app, Code tab: the built-in Browser pane.** Add a `.claude/launch.json` entry
   that serves the preview folder, then `preview_start` it:
   ```json
   {"name": "rive-preview", "runtimeExecutable": "python3",
    "runtimeArgs": ["-m", "http.server", "8765", "--bind", "127.0.0.1", "--directory", "<abs path>/work/preview"],
    "port": 8765}
   ```
   If `tabs_context` says the pane is hidden, show it (`show_pane` "preview"). A hidden pane
   pauses animation frames, so a canvas can look blank (see `verification.md`).
2. **Claude in Chrome** (the `mcp__claude-in-chrome__*` tools), with the same local URL.
3. **No browser tools:** run `preview.py --serve 8765` and ask the user to open the URL and tell
   you what they see, with a short checklist.

The Rive web editor's own Play mode also works in a browser, but only if the user is signed in
to rive.app there. The runtime preview (`scripts/preview.py`) needs no sign-in.

## 6. Work folder

Make one in the scratchpad (`work/`) and keep every extract, config and export in it. Scripts
read and write their state there, so a build can resume after a break.
