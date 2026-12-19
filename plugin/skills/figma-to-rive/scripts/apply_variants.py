#!/usr/bin/env python3
"""Create one 1-frame timeline per variant (theme) that keys its colours and shows its motif group.

  apply_variants.py --work work/ --config work/config.json --palette work/palette.json \
      --variants Red=red Navy=navy Green=green Pink=pink [--prefix Theme_] [--dry-run]

VARIANT=LABEL pairs the Rive-facing name with the frame label used in palette/config.
A state machine layer then switches between these timelines (wire_switcher.py); a state
holds its timeline's last frame, so a 1-frame timeline is a "pose".
"""
import argparse, json
from rive_mcp import Rive, by_name, guard

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--config", required=True)
ap.add_argument("--palette", required=True)
ap.add_argument("--variants", nargs="+", required=True)
ap.add_argument("--prefix", default="Theme_")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
m = json.load(open(W + "svgmap.json"))
cfg = json.load(open(a.config))
pal = json.load(open(a.palette))
riv = json.load(open(W + "rive.json"))
guard(r, riv)
variants = [v.split("=", 1) for v in a.variants]
objs = r.objects(riv["artboardId"])
names = by_name(objs)
kids = {}
for o in objs:
    kids.setdefault(o["parentId"], []).append(o)
targets, missing = [], []  # (solidColorId, {label: hex})
for s in pal:
    for el in m["elements"].get(s["fig"], []):
        shape = names.get(el)
        if not shape:
            missing.append(el)
            continue
        paints = [p for p in kids.get(shape["id"], []) if p["type"] == ("Fill" if s["paint"] == "fill" else "Stroke")]
        if s["index"] < len(paints):
            sc = [c for c in kids.get(paints[s["index"]]["id"], []) if c["type"] == "SolidColor"]
            if sc:
                targets.append((sc[0]["id"], s["values"]))
                continue
        missing.append(el + f" ({s['paint']} {s['index']})")
groups = {}
for vs in cfg.get("variant_slots", []):
    for vname in vs["variants"]:
        g = f"{vs['group']}_{vname}"
        if g in names:
            groups.setdefault(vs["group"], {})[vname] = names[g]["id"]
print(f"{len(targets)} colour targets, variant groups: { {k: list(v) for k, v in groups.items()} }")
if missing:
    print("WARN unresolved:", missing[:20])
if a.dry_run:
    raise SystemExit
created = r.call("animation_editor", {"command": "createLinearAnimations", "data": {"createLinearAnimations": {
    "linearAnimations": [{"name": a.prefix + v, "duration": 1 / 60} for v, _ in variants]}}})["animations"]
ids = {x["name"]: x["id"] for x in created}
for vname, lab in variants:
    aid = ids[a.prefix + vname]
    keys = [{"objectId": sc, "propertyKey": 37, "frame": 0, "value": vals[lab], "interpolationType": "linear"}
            for sc, vals in targets if lab in vals]
    for g in groups.values():
        for gv, gid in g.items():
            keys.append({"objectId": gid, "propertyKey": 18, "frame": 0, "value": 100 if gv == vname else 0, "interpolationType": "linear"})
    errs = r.add_keys(aid, keys)
    r.set_values({aid: {"56": 60, "57": 1, "59": 0}})
    print(f"{a.prefix}{vname}: {len(keys)} keys", "errors" if errs else "")
json.dump({**riv, "variantTimelines": ids}, open(W + "rive.json", "w"), indent=1)
