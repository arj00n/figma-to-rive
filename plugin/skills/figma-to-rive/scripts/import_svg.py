#!/usr/bin/env python3
"""Upload master.svg, create the artboard and instantiate the SVG as editable Rive shapes.

  import_svg.py --work work/ --artboard "Promo Banner" --expect-file "Promo" [--keep-background]

Rive MCP calls act on whichever editor tab is active, so --expect-file aborts if the
user's active file isn't the one agreed on. Writes work/rive.json (ids) and
work/rive_objs.json (every object, used by the later steps to find nodes by name).
"""
import argparse, json
from rive_mcp import Rive

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--artboard", required=True)
ap.add_argument("--expect-file", required=True)
ap.add_argument("--keep-background", action="store_true")
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
active = r.active_file()
if active != a.expect_file:
    raise SystemExit(f"active Rive tab is {active!r}, expected {a.expect_file!r} — ask the user to switch tabs")
m = json.load(open(W + "svgmap.json"))
w, h = m["size"]
asset = r.upload(W + "master.svg", a.artboard.replace(" ", "-").lower() + "-master")["asset"]["id"]
ab = r.call("open_file_editor", {"command": "createArtboard", "data": {"createArtboard": [
    {"name": a.artboard, "width": w, "height": h}]}})["artboards"][0]["id"]
r.call("open_file_editor", {"command": "focusArtboard", "data": {"focusArtboard": {"artboardId": ab, "fitToViewport": True}}})
inst = r.call("assets_tool", {"command": "addSvgInstance", "data": {"addSvgInstance": {
    "assetId": asset, "name": "Root", "parentId": ab, "x": 0, "y": 0}}})
objs = r.objects(ab)
if not a.keep_background:  # Figma frames are usually transparent; new artboards get a grey fill
    fills = [o["id"] for o in objs if o["type"] == "Fill" and o["parentId"] == ab]
    if fills:
        r.call("delete_objects", {"objectIds": fills})
        objs = r.objects(ab)
json.dump(objs, open(W + "rive_objs.json", "w"))
anims = r.call("animation_editor", {"command": "listLinearAnimations", "data": {}})["linearAnimations"]
sms = r.call("animation_editor", {"command": "listStateMachines", "data": {}})["stateMachines"]
info = {"file": active, "artboardId": ab, "svgAssetId": asset, "rootId": inst.get("nodeId"),
        "defaultTimeline": anims[0]["id"] if anims else None,
        "stateMachine": next((s["id"] for s in sms if s.get("isDefault")), None)}
json.dump(info, open(W + "rive.json", "w"), indent=1)
print(json.dumps(info), f"| {len(objs)} objects")
