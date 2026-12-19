#!/usr/bin/env python3
"""Save a large MCP tool result (e.g. a use_figma return) to a file.

Why: use_figma returns at most 64 KB and its result only lives in the conversation.
Big results are persisted by Claude Code to a tool-results file ("Full output saved to: …");
smaller ones only exist in the session transcript. This finds the most recent tool result
whose text starts with PREFIX (after following a persisted-output pointer) and writes it out.

  grab_result.py --prefix '{"tree":' --out work/tree.json
  grab_result.py --file /path/to/tool-results/toolu_x.txt --out work/motion_light.json
"""
import argparse, glob, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument("--prefix")
ap.add_argument("--file")
ap.add_argument("--out", required=True)
ap.add_argument("--transcript", help="session .jsonl (default: newest under ~/.claude/projects)")
a = ap.parse_args()


def texts_from(path):
    for line in open(path):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        c = e.get("message", {}).get("content")
        if not isinstance(c, list):
            continue
        for part in c:
            if part.get("type") != "tool_result":
                continue
            cont = part.get("content")
            txt = cont if isinstance(cont, str) else "".join(
                x.get("text", "") for x in cont if isinstance(x, dict))
            m = re.search(r"Full output saved to: (\S+\.txt)", txt)
            if m and os.path.exists(m.group(1)):
                txt = open(m.group(1)).read()
            yield txt


if a.file:
    data = open(a.file).read()
else:
    tr = a.transcript or max(glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")), key=os.path.getmtime)
    data = None
    for t in texts_from(tr):
        if t.lstrip().startswith(a.prefix):
            data = t
    if data is None:
        raise SystemExit(f"no tool result starting with {a.prefix!r} in {tr}")
obj = json.loads(data)
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
json.dump(obj, open(a.out, "w"))
print(f"saved {len(data)} chars -> {a.out}")
