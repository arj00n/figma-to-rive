#!/usr/bin/env python3
"""Preflight for a Figma -> Rive build: what's ready, and how to fix what isn't.

  doctor.py [--expect-file "Rive file name"]

Checks Python, the Rive desktop MCP (reachable, open tabs, active tab), and the image tools.
The Figma connection and the browser view need Claude's own tools: see references/setup.md.
Exit code 1 if something required is missing.
"""
import argparse, shutil, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--expect-file", help="Rive file that should be the active tab")
a = ap.parse_args()

ok = True
def line(state, what, fix=""):
    print(f"[{state}] {what}" + (f"\n       fix: {fix}" if fix else ""))

if sys.version_info >= (3, 8):
    line("ok", f"python {sys.version.split()[0]}")
else:
    ok = False; line("!!", "python 3.8+ needed", "install a current python3")

try:
    from rive_mcp import Rive
    info = Rive().call("session_info")
    tabs = [t["name"] for t in info.get("openTabs", [])]
    line("ok", f"Rive MCP: active tab {info.get('activeFileName')!r}; open: {', '.join(tabs) or 'none'}")
    if a.expect_file and info.get("activeFileName") != a.expect_file:
        ok = False
        line("!!", f"active tab is not {a.expect_file!r}",
             "ask the user to bring that file to the front" if a.expect_file in tabs
             else "ask the user to open (or create) that file in the Rive desktop app")
except Exception as e:  # noqa: BLE001 - any failure means "not reachable"
    ok = False
    line("!!", f"Rive MCP not reachable ({type(e).__name__})",
         "open the Rive desktop app, then: claude mcp add --transport http rive http://127.0.0.1:9791/mcp")

for tool, why in (("cwebp", "WebP encoding"), ("pngquant", "PNG quantising"), ("oxipng", "PNG optimising"),
                  ("sips", "resizing; ships with macOS")):
    if shutil.which(tool):
        line("ok", tool)
    else:
        ok = False
        line("!!", f"{tool} missing ({why}): optimize_images.py needs it",
             "brew install webp pngquant oxipng" if tool != "sips" else "run the image step on a Mac")

print("\nStill to check with tools: Figma whoami + get_metadata on the link; a browser view "
      "(Browser pane, Claude in Chrome, or the user's browser). See references/setup.md.")
sys.exit(0 if ok else 1)
