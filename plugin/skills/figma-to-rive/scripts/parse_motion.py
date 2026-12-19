#!/usr/bin/env python3
"""Turn Figma `get_motion_context` (recursive) results into normalized keyframe tracks.

  parse_motion.py light=work/motion_light.json dark=work/motion_dark.json -o work/motion.json

Each label is the frame (variant) the file came from; it is stored per node so later steps
know which frame's coordinates a node lives in. Output, per Figma node id:
  {name, theme, origin, tracks:[{prop, dur, keys:[{t (0-100 %), v, i:[interp, cubic|null]}]}]}
Units: px for translate, degrees for rotate, plain factor for scale/opacity.
Interp: step-end -> hold, linear, named CSS eases / cubic-bezier -> cubic.
"""
import json, re, sys

EASE = {"ease": (0.25, 0.1, 0.25, 1), "ease-in": (0.42, 0, 1, 1), "ease-out": (0, 0, 0.58, 1),
        "ease-in-out": (0.42, 0, 0.58, 1)}


def interp(tf, default):
    tf = (tf or default or "linear").strip()
    if tf in ("step-end", "step-start") or tf.startswith("steps("):
        return ["hold", None]
    if tf == "linear":
        return ["linear", None]
    if tf in EASE:
        return ["cubic", list(EASE[tf])]
    m = re.match(r"cubic-bezier\(([^)]*)\)", tf)
    if m:
        return ["cubic", [float(v) for v in m.group(1).split(",")]]
    raise ValueError(f"unknown timing function {tf!r}")


def val(v):
    v = v.strip()
    for suf, mul in (("rad", 180 / 3.141592653589793), ("deg", 1), ("px", 1), ("%", 0.01)):
        if v.endswith(suf):
            return float(v[: -len(suf)]) * mul
    return float(v)


def parse(path, label, out, warn):
    d = json.load(open(path))
    for n in d["nodes"]:
        css = n["codeSnippets"].get("css", "")
        if "animation:" not in css:
            continue
        to = re.search(r"transform-origin: ([^;]+);", css)
        shorthand = css.split("animation:")[1].split(";")[0]
        anims = {a[0]: (float(a[1]), a[2].strip()) for a in re.findall(r"(kf_[\w-]+) ([\d.]+)s ([^,;]+)", shorthand)}
        if "animation-delay" in css:
            warn.append(f"{label}:{n['nodeName']} has animation-delay (not handled)")
        tracks = []
        for name, body in re.findall(r"@keyframes (kf_[\w-]+) \{(.*?\}) \}", css):
            dur, deftf = anims.get(name, (None, "linear"))
            keys, prop = [], None
            for pct, inner in re.findall(r"([\d.]+)% \{([^}]*)\}", body):
                tfm = re.search(r"animation-timing-function: ([^;]+);", inner)
                pv = [(k.strip(), v) for k, v in re.findall(r"([-\w]+): ([^;]+);", inner)
                      if k.strip() != "animation-timing-function"]
                if not pv:
                    continue
                prop = pv[0][0].lstrip("-").replace("-transform", "")
                keys.append({"t": float(pct), "v": val(pv[0][1]), "i": interp(tfm.group(1) if tfm else None, deftf)})
            if keys:
                tracks.append({"prop": prop, "dur": dur, "keys": keys})
        out[n["nodeId"]] = {"name": n["nodeName"], "theme": label, "origin": to.group(1) if to else None,
                            "tracks": tracks}


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        raise SystemExit(__doc__)
    args = sys.argv[1:]
    dst = args[args.index("-o") + 1]
    out, warn = {}, []
    for a in args:
        if "=" in a:
            label, path = a.split("=", 1)
            parse(path, label, out, warn)
    json.dump(out, open(dst, "w"), indent=0)
    props, durs = {}, set()
    for v in out.values():
        for t in v["tracks"]:
            props[t["prop"]] = props.get(t["prop"], 0) + 1
            durs.add(t["dur"])
    print(f"{len(out)} animated nodes -> {dst}\nprops: {props}\ndurations (s): {sorted(d for d in durs if d)}")
    for w in warn:
        print("WARN", w)
