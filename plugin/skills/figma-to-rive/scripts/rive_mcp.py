#!/usr/bin/env python3
"""Minimal JSON-RPC client for the Rive desktop MCP server (http://127.0.0.1:9791/mcp).

Why: bulk work (1000+ keyframes, re-pivoting 100 nodes, uploading files the sandboxed
editor can't read) is far cheaper and safer from a script than pasted into tool calls.

Library:  from rive_mcp import Rive; r = Rive(); r.call('session_info', {})
CLI:      rive_mcp.py call <tool> '<json args>'
          rive_mcp.py upload <file> [name]          # data-URI upload (editor is sandboxed)
          rive_mcp.py dump <artboardId> <out.json>  # every object on an artboard
          rive_mcp.py export <dir>                  # .riv of the active file -> dir (for preview.py)
"""
import base64, json, mimetypes, os, sys, urllib.request

URL = os.environ.get("RIVE_MCP_URL", "http://127.0.0.1:9791/mcp")


class Rive:
    def __init__(self, url=URL):
        self.url, self.sid, self.n = url, None, 0
        self._post({"jsonrpc": "2.0", "id": self._id(), "method": "initialize",
                    "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                               "clientInfo": {"name": "figma-to-rive", "version": "1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, notify=True)

    def _id(self):
        self.n += 1
        return self.n

    def _post(self, body, notify=False):
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers={
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        if self.sid:
            req.add_header("Mcp-Session-Id", self.sid)
        with urllib.request.urlopen(req, timeout=900) as resp:
            self.sid = resp.headers.get("Mcp-Session-Id") or self.sid
            raw = resp.read().decode()
            if notify or not raw.strip():
                return None
            if resp.headers.get("Content-Type", "").startswith("text/event-stream"):
                raw = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")][-1]
            return json.loads(raw)

    def call(self, name, args=None):
        r = self._post({"jsonrpc": "2.0", "id": self._id(), "method": "tools/call",
                        "params": {"name": name, "arguments": args or {}}})
        if "error" in r:
            raise RuntimeError(r["error"])
        txt = "".join(c.get("text", "") for c in r["result"].get("content", []) if c.get("type") == "text")
        try:
            j = json.loads(txt)
        except ValueError:
            return txt
        # some tools wrap their payload as a JSON string under "content"
        if isinstance(j, dict) and isinstance(j.get("content"), str):
            try:
                j.update(json.loads(j.pop("content")))
            except ValueError:
                pass
        return j

    # helpers -----------------------------------------------------------------
    def active_file(self):
        return self.call("session_info")["activeFileName"]

    def upload(self, path, name=None):
        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".webp"):
            mime = "image/webp"
        b64 = base64.b64encode(open(path, "rb").read()).decode()
        fname = os.path.basename(path).replace(" ", "_")
        return self.call("upload_asset", {"file": f"data:{mime};name={fname};base64,{b64}",
                                          "name": name or os.path.splitext(fname)[0]})

    def objects(self, artboard_id):
        res = self.call("find_objects", {"artboardId": artboard_id})
        return res["objects"]

    def values(self, id_to_keys):
        out = {}
        items = list(id_to_keys.items())
        for i in range(0, len(items), 300):
            out.update(self.call("query_property_values",
                                 {"propertyKeys": dict(items[i:i + 300])})["values"])
        return out

    def set_values(self, id_to_vals, chunk=200):
        errs = []
        items = list(id_to_vals.items())
        for i in range(0, len(items), chunk):
            res = self.call("set_property_values", {"propertyValues": dict(items[i:i + chunk])})
            errs += res.get("errors") or []
        return errs

    def add_keys(self, animation_id, keys, chunk=250):
        errs = []
        for i in range(0, len(keys), chunk):
            res = self.call("animation_editor", {"command": "modifyKeyFrames", "data": {
                "modifyKeyFrames": {"animationId": animation_id, "add": keys[i:i + chunk]}}})
            if not res.get("success") or res.get("errors"):
                errs.append(res)
        return errs

    def export_riv(self, dest_dir):
        """Export the active file as .riv into dest_dir. The editor is sandboxed and usually can't
        write there itself, so ask for the bytes inline and write them here. Never prints them."""
        dest_dir = os.path.abspath(dest_dir)
        res = self.call("export_file", {"format": "riv", "destination": dest_dir, "inline_base64": True})
        if isinstance(res, dict) and res.get("data"):
            out = os.path.join(dest_dir, res.get("filename") or "export.riv")
            if os.path.exists(out):
                os.remove(out)
            with open(out, "wb") as f:
                f.write(base64.b64decode(res["data"]))
            return out
        if isinstance(res, dict) and res.get("path"):
            return res["path"]
        raise RuntimeError(f"export failed: {str(res)[:500]}")


def guard(r, riv):
    """Abort if the user's active Rive tab isn't the file this work folder was imported into."""
    active = r.active_file()
    if riv.get("file") and active != riv["file"]:
        raise SystemExit(f"active Rive tab is {active!r}, but this work folder belongs to {riv['file']!r} — ask the user to switch tabs")


def by_name(objs, types=("Node", "Shape")):
    """name -> object for unique names (duplicates are dropped: they can't be addressed by name)."""
    seen, dup = {}, set()
    for o in objs:
        if o["type"] in types:
            if o["name"] in seen:
                dup.add(o["name"])
            seen[o["name"]] = o
    for d in dup:
        seen.pop(d)
    return seen


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    r = Rive()
    if cmd == "call":
        print(json.dumps(r.call(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}), indent=1)[:20000])
    elif cmd == "upload":
        print(json.dumps(r.upload(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)))
    elif cmd == "dump":
        objs = r.objects(sys.argv[2])
        json.dump(objs, open(sys.argv[3], "w"))
        print(len(objs), "objects ->", sys.argv[3])
    elif cmd == "export":
        print(r.export_riv(sys.argv[2] if len(sys.argv) > 2 else "."))
    else:
        print(__doc__)
