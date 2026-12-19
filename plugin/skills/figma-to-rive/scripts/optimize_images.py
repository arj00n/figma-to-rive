#!/usr/bin/env python3
"""Size image slots for Rive and pick the smaller of WebP vs quantized PNG per image.

  optimize_images.py --work work/ --src Stitch_texture_sweater=raw/tex.png --src Base_shadow_baked=raw/shadow.png \
      [--density 2] [--webp-q 85] [--alpha-q 100]

Same rule as Swish's lottie fixes (lottie-check fixes/webp_images.py): for every image,
encode lossy WebP (cwebp -q 85 -alpha_q 100 -m 6 -sharp_yuv -exact) AND pngquant(65-95)+oxipng,
keep whichever is smaller. Photos / noise textures usually win as WebP (~half); flat art,
strips and soft light beams usually stay PNG. alpha_q below 100 bands soft gradients.
Images are first resized to box × density px (Figma often stores uploads at 4×; 2× is enough
for phones, 1× is fine for subtle overlays at ≤ 40% opacity).
Writes work/img/<slot>.(webp|png) and work/images.json for add_images.py --manifest.
Needs: brew install webp pngquant oxipng (sips ships with macOS).
"""
import argparse, json, os, shutil, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--src", action="append", required=True, help="SLOT=path to the raw PNG/JPG from download_assets")
ap.add_argument("--density", type=float, default=2)
ap.add_argument("--webp-q", default="85")
ap.add_argument("--alpha-q", default="100")
a = ap.parse_args()
W = a.work.rstrip("/") + "/"
slots = {s["name"]: s for s in json.load(open(W + "svgmap.json"))["slots"]}
os.makedirs(W + "img", exist_ok=True)
manifest = json.load(open(W + "images.json")) if os.path.exists(W + "images.json") else {}


def dims(p):
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", p], capture_output=True, text=True).stdout
    vals = [int(l.split()[-1]) for l in out.splitlines() if "pixel" in l]
    return vals[0], vals[1]


rows = []
for spec in a.src:
    slot, src = spec.split("=", 1)
    s = slots[slot]
    tw, th = round(s["w"] * a.density), round(s["h"] * a.density)
    sw, sh = dims(src)
    base = W + f"img/{slot}"
    sized = base + ".sized.png"
    if (sw, sh) != (tw, th):
        subprocess.run(["sips", "-s", "format", "png", "-z", str(th), str(tw), src, "--out", sized], check=True, capture_output=True)
    else:
        shutil.copy(src, sized)
    webp, pq = base + ".webp", base + ".png"
    subprocess.run(["cwebp", "-quiet", "-q", a.webp_q, "-alpha_q", a.alpha_q, "-m", "6", "-sharp_yuv", "-exact", sized, "-o", webp], check=True)
    subprocess.run(["pngquant", "--quality", "65-95", "--force", "--output", pq, "--", sized], capture_output=True)
    if not os.path.exists(pq):  # pngquant refuses when quality can't be met: keep lossless
        shutil.copy(sized, pq)
    subprocess.run(["oxipng", "-q", "-o", "4", "--strip", "safe", pq], check=True)
    ws, ps = os.path.getsize(webp), os.path.getsize(pq)
    keep = webp if ws < ps else pq
    os.remove(pq if keep == webp else webp)
    os.remove(sized)
    manifest[slot] = keep
    rows.append((slot, f"{sw}x{sh}", f"{tw}x{th}", os.path.getsize(src) // 1024, ps // 1024, ws // 1024, os.path.basename(keep),
                 round(tw * th * 4 / 1e6, 2)))
json.dump(manifest, open(W + "images.json", "w"), indent=1)
print(f"{'slot':28} {'source':>11} {'target':>11} {'raw KB':>7} {'png KB':>7} {'webp KB':>8}  keep  (decoded MB)")
for r in rows:
    print(f"{r[0]:28} {r[1]:>11} {r[2]:>11} {r[3]:>7} {r[4]:>7} {r[5]:>8}  {r[6]}  ({r[7]})")
print(f"total kept: {sum(os.path.getsize(p) for p in manifest.values()) // 1024} KB -> {W}images.json")
