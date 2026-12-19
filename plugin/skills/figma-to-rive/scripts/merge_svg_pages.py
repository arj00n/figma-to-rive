#!/usr/bin/env python3
"""Merge paged leaf-SVG exports (see references/figma-extract.md, snippet C) into one svgs.json.
  merge_svg_pages.py work/svg_p0.json work/svg_p1.json ... -o work/svgs.json
"""
import json, sys
if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
    raise SystemExit(__doc__)
args = sys.argv[1:]
out = args[args.index("-o") + 1]
pages = [json.load(open(p)) for p in args if p not in ("-o", out)]
first = pages[0]
uniq = {}
for p in pages:
    uniq.update({int(k): v for k, v in p["page"].items()})
assert len(uniq) == first["uniqCount"], f"missing pages: have {len(uniq)} of {first['uniqCount']}; next start={max(uniq)+1}"
json.dump({"map": first["map"], "fb": first.get("fb", []), "uniq": uniq}, open(out, "w"))
bad = [k for k, v in uniq.items() if v.startswith("FALLBACK_FAIL")]
print(f"{len(uniq)} unique leaf bodies -> {out}; fallback failures (rebuilt by build_master_svg if rect): {bad}")
