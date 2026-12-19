#!/usr/bin/env python3
"""Size / weight check before hand-off.

  size_report.py --work work/ [--budget-kb 200]

Lists what will make the .riv heavy and what costs memory/time at runtime:
  * every image asset in the file: pixel size, decoded memory (w*h*4), and the local
    encoded size when it came through optimize_images.py (images.json);
  * font assets (embedded whole unless subset — static text is cheaper as vectors);
  * vector weight on this artboard (shapes, paths, vertices);
  * other artboards in the file (a desktop export includes them all).
The MCP can't export reliably (it may omit MCP-created artboards), so the KB total is an
estimate: image bytes + ~10 bytes per vertex + ~2 KB overhead. Confirm with the desktop export.
"""
import argparse, json, os
from rive_mcp import Rive, guard

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--budget-kb", type=int, default=200)
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
riv = json.load(open(W + "rive.json"))
guard(r, riv)
objs = r.objects(riv["artboardId"])
manifest = json.load(open(W + "images.json")) if os.path.exists(W + "images.json") else {}
assets = r.call("assets_tool", {"command": "listAssets", "data": {"listAssets": {}}})["assets"]
used_assets = {o.get("assetId") for o in objs if o["type"] == "Image"}  # may be empty if not reported
types = {}
for o in objs:
    types[o["type"]] = types.get(o["type"], 0) + 1
verts = sum(v for k, v in types.items() if "Vertex" in k)
print(f"Artboard {riv['artboardId']}: {types.get('Shape', 0)} shapes, {types.get('PointsPath', 0)} paths, {verts} vertices, "
      f"{types.get('Image', 0)} images, {types.get('Text', 0)} texts")
img_bytes, decoded, unknown = 0, 0, []
print("\nImage assets (whole file):")
for x in assets:
    if x["type"] != "image":
        continue
    w, h = int(x.get("width", 0)), int(x.get("height", 0))
    mb = w * h * 4 / 1e6
    decoded += mb
    local = next((p for p in manifest.values() if os.path.basename(p).split(".")[0] in x["name"]), None)
    kb = os.path.getsize(local) // 1024 if local else None
    img_bytes += (kb or 0) * 1024
    if kb is None:
        unknown.append(x["name"])
    flag = "  <- >2 MB decoded; consider a smaller density, a tile, or vectors" if mb > 2 else ""
    print(f"  {x['name']:32} {w}x{h} {x.get('format', '')}  decoded {mb:.1f} MB  file {kb if kb is not None else '?'} KB{flag}")
fonts = [x for x in assets if x["type"] == "font"]
if fonts:
    print("\nFonts:", ", ".join(f['name'] for f in fonts), "— embedded whole unless subset; vectorize static text")
abs_ = r.call("open_file_editor", {"command": "listArtboards", "data": {"listArtboards": {}}})["artboards"]
others = [x["name"] for x in abs_ if x["id"] != riv["artboardId"]]
if others:
    print("\nOther artboards in this file (exported too unless deleted/excluded):", others)
est = img_bytes / 1024 + verts * 10 / 1024 + 2
print(f"\nVectors ~{verts * 10 / 1024 + 2:.0f} KB + known images {img_bytes / 1024:.0f} KB = ~{est:.0f} KB (budget {a.budget_kb} KB); "
      f"decoded image memory, whole file: {decoded:.1f} MB")
if unknown:
    print(f"Encoded size unknown for {len(unknown)} image(s) {unknown} — run optimize_images.py (writes images.json) "
          "or check the desktop export; the total above leaves them out.")
if est > a.budget_kb:
    print("OVER BUDGET — see references/file-size.md (images first: density, WebP vs PNG, shared textures)")
