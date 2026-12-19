#!/usr/bin/env python3
"""Stage (and optionally serve) a runtime preview of a .riv next to its Figma reference.

The page plays the file in the official Rive web runtime (WebGL2 = Rive Renderer, the same
renderer the mobile runtimes use), lists every view-model property with a live control
(numbers, strings, booleans, triggers, colours, enums, nested view models), and compares
against a Figma PNG side by side, as an overlay, or as a difference blend.

  preview.py --riv work/export.riv [--ref work/figma.png] [--out work/preview] [--serve 8765]
  preview.py --export --work work ...      # export the active Rive tab first (rive_mcp export)

Open http://127.0.0.1:<port>/ in the Browser pane (Claude desktop: add a .claude/launch.json
entry that runs this script with --serve, then preview_start), Claude in Chrome, or any browser.
URL params: riv, ref, artboard, sm.  window.__rive exposes the live Rive instance for scripted
checks (e.g. r.viewModelInstance.number('remaining').value = 40, then screenshot).
"""
import argparse, functools, http.server, os, shutil, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--riv", help=".riv file to preview")
ap.add_argument("--ref", help="Figma reference PNG (export the frame at 1x or 2x)")
ap.add_argument("--work", default="work", help="work folder (default: work)")
ap.add_argument("--out", help="folder to stage the page in (default: <work>/preview)")
ap.add_argument("--export", action="store_true", help="export the active Rive tab to <out> first")
ap.add_argument("--artboard"); ap.add_argument("--sm")
ap.add_argument("--serve", type=int, metavar="PORT", help="serve <out> on 127.0.0.1:PORT")
a = ap.parse_args()

out = os.path.abspath(a.out or os.path.join(a.work, "preview"))
os.makedirs(out, exist_ok=True)
shutil.copy(os.path.join(HERE, "preview.html"), os.path.join(out, "index.html"))

riv = a.riv
if a.export:
    from rive_mcp import Rive
    riv = Rive().export_riv(out)
if not riv:
    sys.exit("give --riv or --export")

params = {}
for key, path in (("riv", riv), ("ref", a.ref)):
    if path:
        name = os.path.basename(path)
        if os.path.abspath(path) != os.path.join(out, name):
            shutil.copy(path, os.path.join(out, name))
        params[key] = name
if a.artboard: params["artboard"] = a.artboard
if a.sm: params["sm"] = a.sm
query = "?" + urllib.parse.urlencode(params)
print(f"staged {out}")
print(f"open  http://127.0.0.1:{a.serve or 8765}/{query}")

if a.serve:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=out)
    http.server.ThreadingHTTPServer(("127.0.0.1", a.serve), handler).serve_forever()
