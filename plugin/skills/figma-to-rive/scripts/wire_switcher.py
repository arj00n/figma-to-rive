#!/usr/bin/env python3
"""Wire tap-to-cycle variants (+ optional 3D push-down press) into the default state machine.

  wire_switcher.py --work work/ --variants Light Dark Festive --trigger switchTheme \
      --vm PromoBanner --sm-name "Promo Banner" --hit-in CTA_press --hit-size 150x40 \
      [--press-nodes Face CTA_shimmer --press-depth 2.25 --press-fade Button_shadow=55] [--crossfade-ms 0]

Creates/reuses a view model with a trigger (fired by the tap, also callable from the app)
and, with --press-nodes, a boolean `<trigger>Pressed`-style property driven by down/up/exit.
Layers: the existing default layer keeps the loop; "Theme" cycles Theme_<V> states on the
trigger; "Press" moves the press nodes down by --press-depth while held (60 ms in,
180 ms ease-out back). The click listener fires the trigger on release, so a drag-off cancels.
"""
import argparse, json
from rive_mcp import Rive, by_name, guard

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--variants", nargs="+", required=True)
ap.add_argument("--prefix", default="Theme_")
ap.add_argument("--trigger", required=True)
ap.add_argument("--vm", required=True)
ap.add_argument("--sm-name")
ap.add_argument("--hit-in", required=True, help="node the transparent hit rect goes into (centred on its origin)")
ap.add_argument("--hit-size", default="150x40")
ap.add_argument("--press-nodes", nargs="*", default=[])
ap.add_argument("--press-depth", type=float, default=2.25)
ap.add_argument("--press-fade", default=None, help="NODE=opacity%% while pressed")
ap.add_argument("--pressed-prop", default="ctaPressed")
ap.add_argument("--crossfade-ms", type=int, default=0)
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
r = Rive()
riv = json.load(open(W + "rive.json"))
guard(r, riv)
AB, SM = riv["artboardId"], riv["stateMachine"]
names = by_name(r.objects(AB), types=("Node", "Shape", "Image"))
AE = lambda cmd, data: r.call("animation_editor", {"command": cmd, "data": {cmd: data}})
VE = lambda cmd, data: r.call("viewmodel_editor", {"command": cmd, "data": {cmd: data}})

# view model ---------------------------------------------------------------
props = [{"name": a.trigger, "propertyType": "trigger"}]
if a.press_nodes:
    props.append({"name": a.pressed_prop, "propertyType": "boolean"})
vm = next((v for v in VE("listViewModels", {})["viewModels"] if v["name"] == a.vm), None)
if not vm:
    vm = VE("createViewModels", {"viewModels": [{"name": a.vm, "viewModelProperties": props}]})["viewModels"][0]
    VE("createViewModelInstances", {"viewModelId": vm["id"], "instances": [{"name": "Default", "instanceProperties": []}]})
    VE("bindViewModelToArtboard", {"artboardId": AB, "viewModelId": vm["id"]})
pid = {p["name"]: p["id"] for p in vm["viewModelProperties"]}
TRIG = pid[a.trigger]
if a.sm_name:
    r.set_values({SM: {"55": a.sm_name}})
anims = {x["name"]: x["id"] for x in AE("listLinearAnimations", {})["linearAnimations"]}

# theme layer --------------------------------------------------------------
V = a.variants
states = []
for i, v in enumerate(V):
    st = {"name": v, "linearAnimationName": a.prefix + v, "x": 160 + 160 * (i % 2), "y": 120 * (i // 2),
          "transitions": [{"from": v, "to": V[(i + 1) % len(V)]}]}
    states.append(st)
layers = [{"name": "Theme", "states": states}]
press = None
if a.press_nodes:
    need = [n for n in ("Press_Idle", "Press_Down") if n not in anims]  # reuse on re-runs
    if need:
        AE("createLinearAnimations", {"linearAnimations": [{"name": n, "duration": 1 / 60} for n in need]})
    ids = {x["name"]: x["id"] for x in AE("listLinearAnimations", {})["linearAnimations"]}
    base = r.values({names[n]["id"]: [14, 18] for n in a.press_nodes + ([a.press_fade.split("=")[0]] if a.press_fade else [])})
    kup, kdn = [], []
    for n in a.press_nodes:
        i = names[n]["id"]
        kup.append({"objectId": i, "propertyKey": 14, "frame": 0, "value": base[i]["14"], "interpolationType": "linear"})
        kdn.append({"objectId": i, "propertyKey": 14, "frame": 0, "value": base[i]["14"] + a.press_depth, "interpolationType": "linear"})
    if a.press_fade:
        fn, fv = a.press_fade.split("=")
        i = names[fn]["id"]
        kup.append({"objectId": i, "propertyKey": 18, "frame": 0, "value": base[i]["18"], "interpolationType": "linear"})
        kdn.append({"objectId": i, "propertyKey": 18, "frame": 0, "value": float(fv), "interpolationType": "linear"})
    kf = AE("queryKeyFrames", {"animationIds": [ids["Press_Idle"], ids["Press_Down"]]})["keyframes"]
    if not kf.get(ids["Press_Idle"]):  # key only empty timelines, so re-runs don't stack keys
        r.add_keys(ids["Press_Idle"], kup)
    if not kf.get(ids["Press_Down"]):
        r.add_keys(ids["Press_Down"], kdn)
    r.set_values({ids["Press_Idle"]: {"56": 60, "57": 1, "59": 0}, ids["Press_Down"]: {"56": 60, "57": 1, "59": 0}})
    layers.append({"name": "Press", "states": [
        {"name": "Idle", "linearAnimationName": "Press_Idle", "x": 160, "y": 0, "transitions": [{"from": "Idle", "to": "Pressed"}]},
        {"name": "Pressed", "linearAnimationName": "Press_Down", "x": 320, "y": 0, "transitions": [{"from": "Pressed", "to": "Idle"}]}]})
AE("createStateMachineLayers", {"stateMachineId": SM, "layers": layers})
sm = AE("queryStateMachine", {"stateMachineId": SM})
cond, upd, setv, entry = [], [], {}, []
for L in sm["layers"]:
    nm = {s["id"]: s["name"] for s in L["states"]}
    sid = {s["name"]: s["id"] for s in L["states"] if s["name"]}
    if L["layerName"] not in ("Theme", "Press"):
        continue
    first = V[0] if L["layerName"] == "Theme" else "Idle"
    if not any(t["fromStateId"] == L["entryStateId"] for t in L["transitions"]):
        entry.append({"id": L["entryStateId"], "transitions": [{"to": sid[first]}]})
    for t in L["transitions"]:
        f, to = nm.get(t["fromStateId"]), nm.get(t["toStateId"])
        if L["layerName"] == "Theme" and f in V:
            cond.append({"id": t["id"], "conditions": [{"leftComparator": {"viewModelPropertyId": TRIG}}]})
            setv[t["id"]] = {"158": a.crossfade_ms}
            if a.crossfade_ms:
                upd.append({"id": t["id"], "interpolationType": "cubic", "cubicParams": {"x1": 0.42, "y1": 0, "x2": 0.58, "y2": 1}})
        if L["layerName"] == "Press" and f in ("Idle", "Pressed"):
            want = f == "Idle"
            cond.append({"id": t["id"], "conditions": [{"leftComparator": {"viewModelPropertyId": pid[a.pressed_prop]}, "operation": "equal",
                                                       "rightComparator": {"value": want, "valueType": "constantValueType"}}]})
            setv[t["id"]] = {"158": 60 if want else 180}
            upd.append({"id": t["id"], "interpolationType": "cubic",
                        "cubicParams": {"x1": 0.3, "y1": 0, "x2": 0.6, "y2": 1} if want else {"x1": 0.2, "y1": 0, "x2": 0, "y2": 1}})
if entry:
    AE("createTransitions", {"states": entry})
AE("createConditions", {"transitions": cond})
r.set_values(setv)
if upd:
    AE("updateTransitions", {"transitions": upd})

# hit area + listeners -----------------------------------------------------
w, h = (float(x) for x in a.hit_size.split("x"))
hit = r.call("path_editor", {"command": "createParametricShapes", "data": {"createParametricShapes": {"shapes": [
    {"primitive": "rectangle", "name": "Hit_" + a.trigger, "width": w, "height": h, "cornerRadius": h / 2, "x": 0, "y": 0,
     "parentId": names[a.hit_in]["id"], "paints": [{"paintType": "fill", "color": "#00ffffff"}]}]}}})["shapes"][0]["id"]
r.call("reorder_objects", {"operations": [{"objectId": hit, "order": "sendToFront"}]})
listeners = [{"name": "Tap " + a.trigger, "targetId": hit, "listenerTypes": ["click"],
              "actions": [{"type": "viewModelChange", "viewModelPropertyId": TRIG}]}]
if a.press_nodes:
    listeners += [{"name": "Press down", "targetId": hit, "listenerTypes": ["down"],
                   "actions": [{"type": "viewModelChange", "viewModelPropertyId": pid[a.pressed_prop], "value": True}]},
                  {"name": "Press release", "targetId": hit, "listenerTypes": ["up", "exit"],
                   "actions": [{"type": "viewModelChange", "viewModelPropertyId": pid[a.pressed_prop], "value": False}]}]
r.call("create_listeners", {"stateMachineId": SM, "listeners": listeners})

# verify -------------------------------------------------------------------
inputs = [{"frame": 10 + 30 * i, "property": a.trigger} for i in range(len(V))]
sim = AE("simulateStateMachine", {"stateMachineId": SM, "frames": 30 * len(V) + 30, "inputs": inputs})
seq = [t["toStateName"] for t in sim["trace"] if t["kind"] == "transition" and t["toStateName"] in V]
print("theme sequence on", len(V), "triggers:", " -> ".join(seq))
print("final:", {s["layerName"]: s["stateName"] for s in sim["finalStates"]})
json.dump({**riv, "viewModel": vm["id"], "trigger": TRIG, "hit": hit}, open(W + "rive.json", "w"), indent=1)
