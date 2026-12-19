#!/usr/bin/env python3
"""Key the Figma motion onto the rigs in one Rive timeline.

  apply_keyframes.py --work work/ [--name Loop] [--fps 60] [--loop loop|oneShot|pingPong] [--dry-run]

Uses the artboard's pristine default timeline when there is one (renaming it), otherwise
creates a new one. Maps: translateX/Y & motion-translate-x -> x/y (base + offset),
rotate -> rotation (deg), scale/scaleX/scaleY -> scale %, opacity -> opacity %.
Frame = round(t% * duration * fps). Interp: hold / linear / cubic(x1,y1,x2,y2).
"""
import argparse, json
from rive_mcp import Rive, guard

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--name", default="Loop")
ap.add_argument("--fps", type=int, default=60)
ap.add_argument("--loop", default="loop", choices=["oneShot", "loop", "pingPong"])
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
rig = json.load(open(W + "rig.json"))
motion = json.load(open(W + "motion.json"))
riv = json.load(open(W + "rive.json"))
guard(r, riv)
PK = {"translateX": [13], "translateY": [14], "motion-translate-x": [13], "motion-translate-y": [14],
      "rotate": [15], "scale": [16, 17], "scaleX": [16], "scaleY": [17], "opacity": [18]}
durs = {t["dur"] for n in rig.values() if n.get("fig") in motion for t in motion[n["fig"]]["tracks"]}
if len(durs) > 1:
    print("WARN mixed durations:", durs, "— using the longest; shorter tracks are stretched")
dur = max(d for d in durs if d) if durs else 1
frames = round(dur * a.fps)
keys, collisions, unknown = [], 0, set()
for name, n in rig.items():
    if n.get("fig") not in motion:
        continue
    bx, by = n["base"]
    for t in motion[n["fig"]]["tracks"]:
        if t["prop"] not in PK:
            unknown.add(t["prop"])
            continue
        for pk in PK[t["prop"]]:
            seen = {}
            for k in t["keys"]:
                fr = round(k["t"] / 100 * frames)
                v = k["v"]
                if t["prop"] in ("translateX", "motion-translate-x"):
                    v += bx
                elif t["prop"] in ("translateY", "motion-translate-y"):
                    v += by
                elif t["prop"] in ("scale", "scaleX", "scaleY", "opacity"):
                    v *= 100
                it, cp = k["i"]
                kf = {"objectId": n["id"], "propertyKey": pk, "frame": fr, "value": round(v, 4), "interpolationType": it}
                if it == "cubic":
                    kf["cubicParams"] = dict(zip(("x1", "y1", "x2", "y2"), cp))
                collisions += fr in seen
                seen[fr] = kf
            keys += seen.values()
print(f"{len(keys)} keys over {frames} frames ({dur}s @ {a.fps}fps); same-frame merges: {collisions}")
if unknown:
    print("WARN unhandled props:", unknown)
if a.dry_run:
    raise SystemExit
anims = r.call("animation_editor", {"command": "listLinearAnimations", "data": {}})["linearAnimations"]
target = next((x for x in anims if x["name"] == a.name), None)
if not target and riv.get("defaultTimeline"):
    q = r.call("animation_editor", {"command": "queryKeyFrames", "data": {"queryKeyFrames": {"animationIds": [riv["defaultTimeline"]]}}})
    if not q["keyframes"].get(riv["defaultTimeline"]):
        target = {"id": riv["defaultTimeline"]}
if not target:
    target = r.call("animation_editor", {"command": "createLinearAnimations", "data": {"createLinearAnimations": {
        "linearAnimations": [{"name": a.name, "duration": dur}]}}})["animations"][0]
aid = target["id"]
r.set_values({aid: {"55": a.name, "56": a.fps, "57": frames, "59": ["oneShot", "loop", "pingPong"].index(a.loop)}})
errs = r.add_keys(aid, keys)
print("timeline", aid, "errors:", errs[:2] if errs else "none")
json.dump({**riv, "loopTimeline": aid}, open(W + "rive.json", "w"), indent=1)
