#!/usr/bin/env python3
"""Move every rig's origin to its Figma pivot without moving any pixels.

  repivot.py --work work/ [--dry-run]

Why: Rive's SVG importer re-centres each group's origin on the bounds of its content.
Translate keys don't care, but rotation/scale happen around the origin, so a tassel would
swing around its middle instead of its knot. For each rig (and wrapper) we read its world
position, shift the node by the delta and shift its direct children back by the same delta.
Writes work/rig.json: rig name -> {id, fig, base:[x,y]} for apply_keyframes.py.
"""
import argparse, json
from rive_mcp import Rive, by_name, guard

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
riv = json.load(open(W + "rive.json"))
guard(r, riv)
m = json.load(open(W + "svgmap.json"))
objs = json.load(open(W + "rive_objs.json"))
names = by_name(objs)
kids = {}
for o in objs:
    kids.setdefault(o["parentId"], []).append(o)
targets = {n: v for n, v in m["info"].items() if v.get("abs_pivot") and (v.get("animated") or v.get("kind") == "wrapper")}
missing = [n for n in targets if n not in names]
if missing:
    print("WARN not found by unique name in Rive:", missing)
ids = {n: names[n]["id"] for n in targets if n in names}
vals = r.values({i: [13, 14, 808, 809] for i in ids.values()})
child_ids = [c["id"] for i in ids.values() for c in kids.get(i, []) if c["type"] in ("Node", "Shape", "ClippingShape", "Image")]
cvals = r.values({c: [13, 14] for c in child_ids}) if child_ids else {}
sets, moved = {}, []
for n, i in ids.items():
    px, py = targets[n]["abs_pivot"]
    v = vals[i]
    dx, dy = px - v["808"], py - v["809"]
    if abs(dx) < 0.01 and abs(dy) < 0.01:
        continue
    sets[i] = {"13": v["13"] + dx, "14": v["14"] + dy}
    for c in kids.get(i, []):
        if c["id"] in cvals:
            sets[c["id"]] = {"13": cvals[c["id"]]["13"] - dx, "14": cvals[c["id"]]["14"] - dy}
    moved.append((n, round(dx, 3), round(dy, 3)))
print(f"{len(ids)} rigs checked, {len(moved)} need moving")
for mv in moved[:60]:
    print("  ", mv)
if not a.dry_run and sets:
    errs = r.set_values(sets)
    if errs:
        print("ERRORS", errs[:5])
# world values are computed lazily: read local values (they are updated immediately)
after = r.values({i: [13, 14] for i in ids.values()})
rig = {n: {"id": i, "fig": targets[n].get("fig"), "base": [after[i]["13"], after[i]["14"]]} for n, i in ids.items()}
json.dump(rig, open(W + "rig.json", "w"), indent=1)
print("rig.json written")
