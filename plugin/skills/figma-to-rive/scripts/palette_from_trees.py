#!/usr/bin/env python3
"""Find the colours that change between variant frames (themes) of the same design.

  palette_from_trees.py --work work/ --trees light=work/trees/light.json dark=work/trees/dark.json ... -o work/palette.json

Each tree file is snippet A's output for ONE frame. Nodes are matched by their name path
(duplicates numbered in order), so the frames must share a layer structure; nodes that only
exist in some frames (e.g. a different illustration per theme) are ignored here and handled as variant groups instead.
Output: [{"fig": baseNodeId, "name", "paint": "fill"|"stroke", "index": i, "values": {label: "#rrggbb"}}]
Gradients that differ are reported, not keyed (key their stops by hand if they matter).
"""
import argparse, json

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--trees", nargs="+", required=True)
ap.add_argument("-o", required=True)
a = ap.parse_args()
cfg_base = json.load(open(a.work.rstrip("/") + "/svgmap.json"))["base"]
trees = {}
for t in a.trees:
    lab, p = t.split("=", 1)
    d = json.load(open(p))
    trees[lab] = list(d["tree"].values())[0] if "tree" in d else d


def flatten(root):
    out = {}

    def walk(n, path):
        p = f"{path}/{n['n']}"
        key, i = p, 1
        while key in out:
            i += 1
            key = f"{p}#{i}"
        out[key] = n
        for c in n.get("c", []):
            walk(c, key)

    for c in root.get("c", []):
        walk(c, "")
    return out


def hexc(c):
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in c[:3])


flat = {lab: flatten(t) for lab, t in trees.items()}
base = flat[cfg_base]
slots, grads = [], []
for path, n in base.items():
    for kind, key in (("fill", "f"), ("stroke", "s")):
        for idx, p in enumerate(n.get(key) or []):
            vals = {}
            for lab, fl in flat.items():
                other = fl.get(path)
                op = (other or {}).get(key) or []
                if idx < len(op):
                    vals[lab] = op[idx]
            if len(vals) < len(flat):
                continue
            if p["t"] == "S":
                hexes = {lab: hexc(v["c"]) for lab, v in vals.items() if v["t"] == "S"}
                if len(hexes) == len(flat) and len(set(hexes.values())) > 1:
                    slots.append({"fig": n["i"], "name": path, "paint": kind, "index": idx, "values": hexes})
            elif p["t"] == "GL" and len({json.dumps(v.get("s")) for v in vals.values()}) > 1:
                grads.append(path)
json.dump(slots, open(a.o, "w"), indent=1)
print(f"{len(slots)} colour slots differ across {list(flat)} -> {a.o}")
groups = {}
for s in slots:
    groups.setdefault(json.dumps(s["values"], sort_keys=True), []).append(s["name"].split("/")[-1])
for v, ns in groups.items():
    print(f"  {len(ns):3d} × {ns[:3]}{'…' if len(ns) > 3 else ''}  {v}")
if grads:
    print("gradients that differ (not keyed):", grads)
