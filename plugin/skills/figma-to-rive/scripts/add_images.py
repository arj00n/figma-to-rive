#!/usr/bin/env python3
"""Place Figma image fills (textures, baked shadows) recorded as slots by build_master_svg.py.

  add_images.py --work work/ --image Stitch_texture_sweater=img/tex.webp --image Base_shadow_baked=asset:4-17 [--density 2]

Image files should be pre-sized to box * density px (WebP keeps .riv small). The image is
parented where Figma had it, centred on the Figma box, scaled 100/density %, given the
Figma layer opacity and blend mode, and slotted in z-order directly under the layer that
was drawn above it in Figma.
"""
import argparse, json
from rive_mcp import Rive, by_name, guard

BLEND = ["clear", "src", "dst", "srcOver", "dstOver", "srcIn", "dstIn", "srcOut", "dstOut", "srcATop", "dstATop",
         "xor", "plus", "modulate", "screen", "overlay", "darken", "lighten", "colorDodge", "colorBurn", "hardLight",
         "softLight", "difference", "exclusion", "multiply", "hue", "saturation", "color", "luminosity"]
FIGMA_BLEND = {"OVERLAY": "overlay", "MULTIPLY": "multiply", "SCREEN": "screen", "DARKEN": "darken", "LIGHTEN": "lighten",
               "COLOR_DODGE": "colorDodge", "COLOR_BURN": "colorBurn", "HARD_LIGHT": "hardLight", "SOFT_LIGHT": "softLight",
               "DIFFERENCE": "difference", "EXCLUSION": "exclusion", "HUE": "hue", "SATURATION": "saturation",
               "COLOR": "color", "LUMINOSITY": "luminosity"}
ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--image", action="append", default=[], help="SLOT=path.webp or SLOT=asset:<assetId>")
ap.add_argument("--manifest", help="images.json from optimize_images.py (adds every slot in it)")
ap.add_argument("--density", type=float, default=2)
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
m = json.load(open(W + "svgmap.json"))
riv = json.load(open(W + "rive.json"))
guard(r, riv)
slots = {s["name"]: s for s in m["slots"]}
objs = r.objects(riv["artboardId"])
names = by_name(objs)
placed = {}
if a.manifest:
    a.image += [f"{k}={v}" for k, v in json.load(open(a.manifest)).items()]
for spec in a.image:
    slot, src = spec.split("=", 1)
    s = slots[slot]
    asset = src[6:] if src.startswith("asset:") else r.upload(src)["asset"]["id"]
    parent = names[s["parent"]]["id"]
    pw = r.values({parent: [808, 809]})[parent]
    res = r.call("assets_tool", {"command": "addImageInstance", "data": {"addImageInstance": {
        "assetId": asset, "name": slot, "parentId": parent, "x": s["cx"] - pw["808"], "y": s["cy"] - pw["809"]}}})
    img = res["imageId"]
    vals = {"16": 100 / a.density, "17": 100 / a.density}
    if s["opacity"] < 1:
        vals["18"] = s["opacity"] * 100
    if s.get("blend") in FIGMA_BLEND:
        vals["23"] = BLEND.index(FIGMA_BLEND[s["blend"]])
    r.set_values({img: vals})
    ops = [{"objectId": img, "order": "sendToFront"}]
    if s.get("above"):
        kids = [o["id"] for o in r.call("query_objects", {"objectIds": [parent], "depth": 1})["objects"] if o["id"] != parent]
        sib = names.get(s["above"])
        if sib and sib["id"] in kids:
            others = [k for k in kids if k != img]
            ops += [{"objectId": img, "order": "sendBackward"}] * (others.index(sib["id"]) + 1)
        else:
            print(f"WARN {slot}: sibling {s['above']} not found; left on top of its parent")
    r.call("reorder_objects", {"operations": ops})
    placed[slot] = img
    print(f"{slot}: image {img} in {s['parent']} (blend {s.get('blend')}, opacity {s['opacity']})")
json.dump({**riv, "images": {**riv.get("images", {}), **placed}}, open(W + "rive.json", "w"), indent=1)
