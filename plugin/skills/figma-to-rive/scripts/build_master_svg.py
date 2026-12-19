#!/usr/bin/env python3
"""Assemble ONE master SVG for Rive's importer from Figma extracts.

  build_master_svg.py --work work/ --config work/config.json

Inputs in --work (see references/figma-extract.md for how each is produced):
  tree.json    {"tree": {rootId: node}}        layer tree of the base frame + every variant node
  boxes.json   {"boxes": {id: [x,y,w,h,rx,ry]}, "frames": {frameId: [x,y]}}  absolute boxes
  svgs.json    {"map": {leafId: idx}, "uniq": {idx: svgBody}, "fb": [ids built from vectorPaths]}
  motion.json  from parse_motion.py (labels = frame labels used in config)
config.json:
  {"base": "<frameLabel>",
   "frames": {"<label>": "<frameNodeId>", ...},
   "variant_slots": [{"group": "Illustration", "default": "Light",
       "variants": {"Light": {"frame": "light", "nodes": ["id", ...]}, "Dark": {...}}}],
   "wrappers": [{"name": "CTA_press", "around": ["idA", "idB"], "pivot_of": "idA"}]}

What it guarantees:
  * every animated node becomes a group whose transform origin sits at the Figma
    transform-origin (needed because Rive rotates/scales around a node's origin);
  * leaf art is placed at its absoluteRenderBounds origin (that is where Figma's SVG
    export puts (0,0)); leaves exported from vectorPaths use the node box;
  * Figma masks become <clipPath> (Rive imports these as ClippingShapes);
  * image fills are left out and recorded as "slots" for add_images.py;
  * variant nodes (other frames' variant-only art) are injected as sibling groups at the position of
    the first replaced base node, non-default variants at opacity 0.
Outputs: master.svg, svgmap.json (rigs, abs pivots, element names per Figma id, slots).
"""
import argparse, json, re

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--config", required=True)
A = ap.parse_args()
W = A.work.rstrip("/") + "/"
cfg = json.load(open(A.config))
tree = json.load(open(W + "tree.json"))["tree"]
B = json.load(open(W + "boxes.json"))
boxes, frame_xy = B["boxes"], B["frames"]
S = json.load(open(W + "svgs.json"))
smap, uniq, fb = S["map"], {int(k): v for k, v in S["uniq"].items()}, set(S.get("fb", []))
motion = json.load(open(W + "motion.json"))

FR = {lab: tuple(frame_xy[fid]) for lab, fid in cfg["frames"].items()}
BASE = cfg["base"]
node_by_id = {}


def index(n):
    node_by_id[n["i"]] = n
    for c in n.get("c", []):
        index(c)


for v in tree.values():
    index(v)

used, idmap, info, elements, slots, defs = set(), {}, {}, {}, [], []
replace_first, replace_skip, wrap_first, wrap_skip = {}, set(), {}, set()
for vs in cfg.get("variant_slots", []):
    ids = vs["variants"][vs["default"]]["nodes"]
    replace_first[ids[0]] = vs
    replace_skip.update(ids[1:])
for w in cfg.get("wrappers", []):
    wrap_first[w["around"][0]] = w
    wrap_skip.update(w["around"][1:])


def f(v):
    return ("%.3f" % v).rstrip("0").rstrip(".") if abs(v) > 1e-9 else "0"


def tr(dx, dy):
    return "" if abs(dx) < 1e-6 and abs(dy) < 1e-6 else f' transform="translate({f(dx)} {f(dy)})"'


def clean(s):
    s = re.sub(r"[^A-Za-z0-9]+", "_", s.replace("·", " ")).strip("_")
    return s or "Layer"


def uname(cand, parent):
    c = cand
    if c in used and parent:
        c = parent + "_" + cand
    base, i = c, 2
    while c in used:
        c, i = f"{base}_{i}", i + 1
    used.add(c)
    return c


def hexa(c):
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in c[:3]), c[3]


def box(nid, fr):
    x, y, w, h, rx, ry = boxes[nid]
    return (x - fr[0], y - fr[1], w, h,
            None if rx is None else rx - fr[0], None if ry is None else ry - fr[1])


def animated(nid):
    return nid in motion and bool(motion[nid]["tracks"])


def pivot(nid, fr):
    x, y, w, h, _, _ = box(nid, fr)
    o = motion.get(nid, {}).get("origin")
    if o == "0 0":
        return (x, y)
    m = re.match(r"([\d.]+)% ([\d.]+)%", o or "")
    if m:
        return (x + w * float(m.group(1)) / 100, y + h * float(m.group(2)) / 100)
    return (x + w / 2, y + h / 2)


def grad_def(gid, fill, w, h):
    (a, b, c), (d, e, g) = fill["m"]
    det = a * e - b * d

    def inv(u, v):
        u, v = u - c, v - g
        return ((e * u - b * v) / det * w, (-d * u + a * v) / det * h)

    x1, y1 = inv(0, 0.5)
    x2, y2 = inv(1, 0.5)
    stops = "".join(f'<stop offset="{f(p)}" stop-color="{hexa(col)[0]}" stop-opacity="{f(col[3])}"/>' for p, col in fill["s"])
    return f'<linearGradient id="{gid}" x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" gradientUnits="userSpaceOnUse">{stops}</linearGradient>'


def paint_rect(nm, fills, w, h, cr, ox, oy, rot=0):
    """A rect painted with Figma fills, centred at (ox, oy) in the parent space."""
    out = []
    cr = min(cr, w / 2, h / 2) if isinstance(cr, (int, float)) else 0
    for fi, fill in enumerate(fills or []):
        if fill["t"] == "S":
            col, a = hexa(fill["c"])
            paint = f'fill="{col}"' + (f' fill-opacity="{f(a)}"' if a < 1 else "")
        elif fill["t"] == "GL":
            gid = f"g_{nm}_{fi}"
            defs.append(grad_def(gid, fill, w, h))
            paint = f'fill="url(#{gid})"'
        else:
            continue
        rid = nm if fi == 0 else f"{nm}_{fi}"
        used.add(rid)
        elements.setdefault("_rect_" + nm, []).append(rid)
        rot_attr = f' transform="rotate({f(rot)})"' if rot else ""
        out.append(f'<g{tr(ox, oy)}><g{rot_attr}><g transform="translate({f(-w/2)} {f(-h/2)})">'
                   f'<rect id="{rid}" width="{f(w)}" height="{f(h)}" rx="{f(cr)}" {paint}/></g></g></g>')
    return "".join(out)


def name_elements(body, nm, fig):
    n_el = len(re.findall(r"<(path|rect|circle|ellipse)\b", body))
    cnt = [0]

    def rep(mm):
        cnt[0] += 1
        el = nm if n_el == 1 else f"{nm}_{cnt[0]}"
        used.add(el)
        elements.setdefault(fig, []).append(el)
        return f'<{mm.group(1)} id="{el}"'

    body = re.sub(r"<(path|rect|circle|ellipse)\b", rep, body)
    for gid in set(re.findall(r'id="(paint\d+_\w+?)"', body)):
        new = f"{gid}_{nm}"
        body = body.replace(f'id="{gid}"', f'id="{new}"').replace(f"url(#{gid})", f"url(#{new})")
    return body


def emit_children(kids, origin, fr, parent_name, clip_parent_name):
    out, i = [], 0
    while i < len(kids):
        k = kids[i]
        kid = k["i"]
        if kid in replace_skip or kid in wrap_skip:
            i += 1
            continue
        if kid in replace_first:
            out.append(emit_variants(replace_first[kid], origin))
        elif kid in wrap_first:
            out.append(emit_wrapper(wrap_first[kid], origin, fr, parent_name))
        else:
            out.append(emit(k, origin, fr, parent_name))
        i += 1
    return "".join(out)


def emit_variants(vs, po):
    parts = []
    for vname, spec in vs["variants"].items():
        g = f'{vs["group"]}_{vname}'
        used.add(g)
        fr = FR[spec["frame"]]
        inner = "".join(emit(node_by_id[n], (0, 0), fr, g) for n in spec["nodes"])
        op = "" if vname == vs["default"] else ' opacity="0"'
        info[g] = {"kind": "variant", "slot": vs["group"], "variant": vname}
        parts.append(f'<g id="{g}"{tr(-po[0], -po[1])}{op}>{inner}</g>')
    return "".join(parts)


def emit_wrapper(w, po, fr, parent_name):
    px, py, pw, ph, _, _ = box(w["pivot_of"], fr)
    c = (px + pw / 2, py + ph / 2)
    nm = uname(w["name"], parent_name)
    info[nm] = {"kind": "wrapper", "abs_pivot": c, "animated": False}
    inner = "".join(emit(node_by_id[n], c, fr, nm) for n in w["around"])
    return f'<g id="{nm}"{tr(c[0]-po[0], c[1]-po[1])}>{inner}</g>'


def emit(node, po, fr, parent_name):
    nid, t = node["i"], node["t"]
    if node.get("hid") or node.get("mask"):
        return ""
    x, y, w, h, rx, ry = box(nid, fr)
    if node.get("img"):
        slots.append({"name": clean(node["n"]), "fig": nid, "parent": parent_name,
                      "x": x, "y": y, "w": w, "h": h, "cx": x + w / 2, "cy": y + h / 2,
                      "opacity": node.get("op", 1), "blend": node.get("bl"), "above": None})
        return f"<!--SLOT {clean(node['n'])}-->"
    anim = animated(nid)
    nm = uname(clean(node["n"]), parent_name)
    idmap[nid] = nm
    op = node.get("op", 1)
    opa = f' opacity="{f(op)}"' if op < 1 else ""
    if "c" in node:  # container
        if not node["c"] and not node.get("f"):
            return ""
        o = pivot(nid, fr) if anim else (x, y)
        info[nm] = {"fig": nid, "kind": "group", "animated": anim, "abs_pivot": o}
        bg = paint_rect(nm + "_bg", node.get("f"), w, h, node.get("cr", 0), x + w / 2 - o[0], y + h / 2 - o[1]) if node.get("f") else ""
        kids, clip = node["c"], None
        if kids and kids[0].get("mask"):
            mk = kids[0]
            mx, my, mw, mh, _, _ = box(mk["i"], fr)
            clip = "clip_" + nm
            if mk.get("paths"):
                defs.append(f'<clipPath id="{clip}"><path d="{" ".join(mk["paths"])}" transform="translate({f(mx-o[0])} {f(my-o[1])})"/></clipPath>')
            else:
                defs.append(f'<clipPath id="{clip}"><rect x="{f(mx-o[0])}" y="{f(my-o[1])}" width="{f(mw)}" height="{f(mh)}" rx="{f(mk.get("cr", 0) if isinstance(mk.get("cr", 0), (int, float)) else 0)}"/></clipPath>')
            kids = kids[1:]
        child_parent = nm + "_clipped" if clip else nm
        if clip:
            used.add(child_parent)
        mark = len(slots)
        inner = emit_children(kids, o, fr, nm, child_parent)
        for s in slots[mark:]:
            if s["parent"] == nm and clip:
                s["parent"] = child_parent
        if clip:
            inner = f'<g id="{child_parent}" clip-path="url(#{clip})">{inner}</g>'
        return f'<g id="{nm}"{tr(o[0]-po[0], o[1]-po[1])}{opa}>{bg}{inner}</g>'
    # leaf
    body = uniq.get(smap.get(nid, -1), "")
    if not body or body.startswith("FALLBACK_FAIL"):
        if t == "RECTANGLE" and node.get("f"):  # e.g. a rotated gradient band that wouldn't export
            p = pivot(nid, fr) if anim else (x + w / 2, y + h / 2)
            ow, oh = node["w"], node["h"]  # tree w/h are the unrotated size; boxes hold the rotated bbox
            cx, cy = x + w / 2, y + h / 2
            info[nm] = {"fig": nid, "kind": "rig", "animated": anim, "abs_pivot": (cx, cy)}
            art = paint_rect(nm + "_rect", node["f"], ow, oh, node.get("cr", 0), 0, 0, rot=-node.get("rot", 0))
            elements[nid] = elements.pop("_rect_" + nm + "_rect", [])
            return f'<g id="{nm}"{tr(cx-po[0], cy-po[1])}{opa}>{art}</g>'
        return f"<!--SKIPPED {nm}-->"
    co = (x, y) if (nid in fb or rx is None) else (rx, ry)
    body = name_elements(body, nm, nid)
    if anim:
        p = pivot(nid, fr)
        rig = nm + "_rig"
        used.add(rig)
        info[rig] = {"fig": nid, "kind": "rig", "animated": True, "abs_pivot": p}
        return f'<g id="{rig}"{tr(p[0]-po[0], p[1]-po[1])}{opa}><g id="{nm}_art"{tr(co[0]-p[0], co[1]-p[1])} fill="none">{body}</g></g>'
    info[nm] = {"fig": nid, "kind": "leaf", "animated": False}
    return f'<g id="{nm}_g"{tr(co[0]-po[0], co[1]-po[1])}{opa} fill="none">{body}</g>'


# draw order: an image slot sits directly under the next emitted sibling
def link_slots(svg):
    for s in slots:
        m = re.search(r"<!--SLOT " + re.escape(s["name"]) + r'-->\s*<g id="([^"]+)"', svg)
        s["above"] = m.group(1) if m else None


base_id = cfg["frames"][BASE]
root = node_by_id[base_id]
fr = FR[BASE]
used.add("Root")
body = emit_children(root["c"], (0, 0), fr, "Root", "Root")
W_, H_ = boxes[base_id][2], boxes[base_id][3]
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(W_)}" height="{f(H_)}" viewBox="0 0 {f(W_)} {f(H_)}">'
       f'<defs>{"".join(defs)}</defs><g id="Root">{body}</g></svg>')
link_slots(svg)
open(W + "master.svg", "w").write(svg)
rigs = {n: v for n, v in info.items() if v.get("animated")}
json.dump({"idmap": idmap, "info": info, "rigs": rigs, "elements": elements, "slots": slots,
           "size": [W_, H_], "base": BASE}, open(W + "svgmap.json", "w"), indent=1)
anim_ids = {k for k, v in motion.items() if v["tracks"]}
mapped = {v["fig"] for v in rigs.values()}
print(f"master.svg {len(svg)//1024} KB | rigs {len(rigs)} | image slots {len(slots)}")
unm = sorted(motion[k]["name"] for k in anim_ids - mapped if motion[k]["theme"] == BASE or any(
    k in sp["nodes"] for vs in cfg.get("variant_slots", []) for sp in vs["variants"].values()))
if unm:
    print("animated but not rigged (check):", unm)
skipped = re.findall(r"<!--SKIPPED (\w+)-->", svg)
if skipped:
    print("skipped leaves (no SVG body):", skipped)
