# Figma extract snippets (use_figma, read-only)

All snippets run through the official Figma MCP `use_figma` (load the `figma:figma-use` skill first,
call `create_session` once and pass its `sessionId`). `use_figma` returns **at most 64 KB**, so:

- run snippet A once per frame you need (base frame + each variant frame for the palette, plus
  the base frame together with the variant-only nodes for the build);
- page snippet C by changing `START` until `next == uniqCount`;
- save each result to the work folder with `scripts/grab_result.py` (results over ~50 KB are
  persisted to a tool-results file automatically; grab_result follows that pointer, smaller
  results are read from the session transcript).

Replace the `ROOT_IDS` / `FRAME_IDS` arrays before running. Node ids use `:` (`123:456`).

## A. Layer structure  → `tree.json` (or `trees/<label>.json` for the palette)

```js
const ROOT_IDS=['BASE_FRAME_ID' /*, 'VARIANT_ONLY_NODE_ID', ... */];
function rgba(c,o){return [+c.r.toFixed(4),+c.g.toFixed(4),+c.b.toFixed(4),+(((c.a===undefined?1:c.a)*(o===undefined?1:o)).toFixed(3))];}
function paintList(arr){ if(!arr||arr===figma.mixed) return undefined; const l=arr.filter(p=>p.visible!==false).map(p=>{ if(p.type==='SOLID') return {t:'S',c:rgba(p.color,p.opacity)}; if(p.type==='GRADIENT_LINEAR') return {t:'GL',m:p.gradientTransform.map(r=>r.map(v=>+v.toFixed(4))),s:p.gradientStops.map(s=>[+s.position.toFixed(4),rgba(s.color)]),o:p.opacity}; return {t:p.type}; }); return l.length?l:undefined; }
function walk(n){
  const o={i:n.id,n:n.name,t:n.type,x:+n.x.toFixed(3),y:+n.y.toFixed(3),w:+n.width.toFixed(3),h:+n.height.toFixed(3)};
  if(!n.visible) o.hid=1; if(n.opacity<1) o.op=+n.opacity.toFixed(3); if(n.blendMode&&n.blendMode!=='PASS_THROUGH'&&n.blendMode!=='NORMAL') o.bl=n.blendMode; if(n.isMask) o.mask=1; if(n.rotation) o.rot=n.rotation;
  if('fills' in n){ const f=paintList(n.fills); if(f) o.f=f; }
  if('strokes' in n && n.strokes && n.strokes.length){ o.s=paintList(n.strokes); o.sw=n.strokeWeight; o.sa=n.strokeAlign; }
  if('cornerRadius' in n && n.cornerRadius!==0) o.cr=n.cornerRadius===figma.mixed?[n.topLeftRadius,n.topRightRadius,n.bottomRightRadius,n.bottomLeftRadius]:n.cornerRadius;
  if(n.clipsContent) o.clip=1;
  if('children' in n && n.type!=='BOOLEAN_OPERATION'){ o.c=n.children.map(walk); }
  else if(n.isMask){ if(n.type==='VECTOR') o.paths=n.vectorPaths.map(p=>p.data); }
  else if(o.f && o.f.some(f=>f.t==='IMAGE')) o.img=1; else if(n.visible) o.leaf=1;
  return o;
}
const out={}; for(const id of ROOT_IDS){ out[id]=walk(await figma.getNodeByIdAsync(id)); }
return {tree:out};
```
Save: `grab_result.py --prefix '{"tree":' --out work/tree.json`

## B. Absolute boxes  → `boxes.json`

Figma's SVG export puts `(0,0)` at the layer's **absoluteRenderBounds** (not its box), so both are needed.
```js
const ROOT_IDS=['BASE_FRAME_ID' /*, variant-only node ids */];
const FRAME_IDS=['BASE_FRAME_ID' /*, each variant frame id */];
const out={}; const r=v=>Math.round(v*1000)/1000;
function walk(n){ const b=n.absoluteBoundingBox, rb=n.absoluteRenderBounds; out[n.id]=[r(b.x),r(b.y),r(b.width),r(b.height), rb?r(rb.x):null, rb?r(rb.y):null];
  if('children' in n && n.type!=='BOOLEAN_OPERATION') n.children.forEach(walk); }
for(const id of ROOT_IDS) walk(await figma.getNodeByIdAsync(id));
const frames={}; for(const id of FRAME_IDS){ const n=await figma.getNodeByIdAsync(id); frames[id]=[n.absoluteBoundingBox.x,n.absoluteBoundingBox.y]; }
return {boxes:out,frames};
```
Save: `grab_result.py --prefix '{"boxes":' --out work/boxes.json`

## C. Leaf SVG bodies, deduplicated and paged  → `svg_p*.json` → `merge_svg_pages.py`

Leaves at opacity 0 (pose frames, hidden lights) refuse to export, so they are rebuilt from
`vectorPaths` (node-local coordinates; the builder knows to place those at the node box).
Rectangles that still fail (e.g. a rotated gradient band inside a mask) come back as
`FALLBACK_FAIL:RECTANGLE`; `build_master_svg.py` rebuilds those from the tree's fill + rotation.
```js
const START=0, BUDGET=58000;   // re-run with START = previous `next` until next == uniqCount
const ROOT_IDS=['BASE_FRAME_ID' /*, variant-only node ids */];
const leaves=[];
function walk(n){ if('children' in n && n.type!=='BOOLEAN_OPERATION'){ n.children.forEach(walk); return; }
  if(n.isMask||!n.visible) return; if('fills' in n && n.fills!==figma.mixed && n.fills.some(f=>f.type==='IMAGE')) return; leaves.push(n); }
for(const id of ROOT_IDS) walk(await figma.getNodeByIdAsync(id));
const hex=c=>'#'+[c.r,c.g,c.b].map(v=>Math.round(v*255).toString(16).padStart(2,'0')).join('');
function fallback(n){ const f=(n.fills||[]).find(p=>p.type==='SOLID'&&p.visible!==false);
  if(n.type==='VECTOR') return n.vectorPaths.map(p=>`<path d="${p.data}" fill-rule="${p.windingRule==='EVENODD'?'evenodd':'nonzero'}" fill="${f?hex(f.color):'none'}"${f&&f.opacity<1?` fill-opacity="${f.opacity}"`:''}/>`).join('');
  return 'FALLBACK_FAIL:'+n.type; }
const uniq=[], idx={}, map={}, fb=[];
for(const n of leaves){ let s; try{ s=await n.exportAsync({format:'SVG_STRING'}); s=s.replace(/^<svg[^>]*>/,'').replace(/<\/svg>\s*$/,'').replace(/\n/g,''); }catch(e){ s=fallback(n); fb.push(n.id); }
  if(!(s in idx)){ idx[s]=uniq.length; uniq.push(s);} map[n.id]=idx[s]; }
let total=0, end=START; const page={};
while(end<uniq.length && total+uniq[end].length<BUDGET){ page[end]=uniq[end]; total+=uniq[end].length; end++; }
return {map: START===0?map:undefined, fb: START===0?fb:undefined, uniqCount:uniq.length, start:START, next:end, page};
```
Save each page: `grab_result.py --prefix '{"map":' --out work/svg_p0.json` (page 0), then
`--prefix '{"uniqCount":'` for later pages, then
`merge_svg_pages.py work/svg_p0.json work/svg_p1.json -o work/svgs.json`.

## D. Image fills (textures, baked shadows)

Run `download_assets` on the frame (or the group holding the images) and `curl` the
`rawImages` URLs into `work/raw/`. Figma keeps uploads at their original resolution (often 4×
the box). Don't convert by hand: `scripts/optimize_images.py` resizes to box × density and keeps
the smaller of WebP and quantised PNG per image (see `file-size.md`).
Check `scaleMode` with a quick read — `FILL` means the image covers its box exactly.

## E. Motion

`get_motion_context` with `recursive: true` on each frame (base + every variant frame).
Results are large and get persisted to tool-results files; pass those paths to
`parse_motion.py label=/path/to/toolu_x.txt …`.

## F. Reference PNG with transparency (for the runtime preview's compare modes)

`download_assets` and `get_screenshot` flatten transparent areas onto grey. For a transparent
frame, export it yourself, base64-encoded and paged under the 64 KB limit:
```js
const ID='FRAME_ID', START=0, CHUNK=60000;   // re-run with START = next until next == total
const n=await figma.getNodeByIdAsync(ID);
const bytes=await n.exportAsync({format:'PNG', constraint:{type:'SCALE', value:1}});
const b64=figma.base64Encode(bytes);
return {png:b64.slice(START, START+CHUNK), start:START, next:Math.min(START+CHUNK, b64.length), total:b64.length};
```
Save each page with `grab_result.py --prefix '{"png":' --out work/png_p<N>.json`, then:
```
python3 -c "import json,base64,sys; open('work/figma.png','wb').write(base64.b64decode(''.join(json.load(open(p))['png'] for p in sys.argv[1:])))" work/png_p0.json work/png_p1.json
```
