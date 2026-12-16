"""Per-frame colour stats and labelled contact sheets for visual review.

Two green measures are written to stats.csv:
  green - broad green ratio; high values are usually green drapes (scope out of body)
  neon  - saturated ICG-overlay green; small non-zero values mark tumour fluorescence

    python -m svedit.contact_sheets work/ --step 5 --every 4
    python -m svedit.contact_sheets work/ --step 5 --every 1 --range 1:1590:2040 --name fine_a
"""
import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def frame_stats(path):
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB"), dtype=np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    green = (g > 70) & (g > r * 1.35) & (g > b * 1.25)
    neon = (g > 170) & (r < 150) & (b < 120) & (g - r > 80)
    return float(green.mean()), float(neon.mean()), float(a.mean())


def hms(t):
    m, s = divmod(t, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}"


def sheets(tiles, out_dir, name, cols, rows, tw, th):
    per = cols * rows
    for n in range(0, len(tiles), per):
        sheet = Image.new("RGB", (cols * tw, rows * (th + 16)), "black")
        d = ImageDraw.Draw(sheet)
        for k, r in enumerate(tiles[n:n + per]):
            x, y = (k % cols) * tw, (k // cols) * (th + 16)
            with Image.open(r["path"]) as im:
                sheet.paste(im.resize((tw, th)), (x, y + 16))
            d.text((x + 2, y + 2), f"v{r['vid']} {hms(r['t'])} g{r['green']*100:.0f}%", fill="yellow")
        sheet.save(out_dir / f"{name}_{n // per:02d}.jpg", quality=85)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--step", type=int, default=5, help="seconds between extracted frames")
    ap.add_argument("--every", type=int, default=4, help="use one frame in N for the sheets")
    ap.add_argument("--range", help="vid:start:end in seconds, to sheet only that span")
    ap.add_argument("--name", default="sheet")
    ap.add_argument("--grid", default="8x6")
    args = ap.parse_args()
    cols, rows = map(int, args.grid.split("x"))

    rows_out = []
    for vdir in sorted(args.work.glob("f[0-9]*")):
        vid = int(vdir.name[1:])
        for i, p in enumerate(sorted(vdir.glob("*.jpg"))):
            green, neon, bright = frame_stats(p)
            rows_out.append(dict(vid=vid, t=i * args.step, path=str(p),
                                 green=green, neon=neon, bright=bright))

    if not rows_out:
        raise SystemExit("no extracted frames found in work/f*")

    with open(args.work / "stats.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rows_out[0].keys())
        w.writeheader()
        w.writerows(rows_out)

    tiles = rows_out
    if args.range:
        v, a, b = map(int, args.range.split(":"))
        tiles = [r for r in tiles if r["vid"] == v and a <= r["t"] < b]
    tiles = [r for r in tiles if (r["t"] // args.step) % args.every == 0]

    out_dir = args.work / "sheets"
    out_dir.mkdir(exist_ok=True)
    sheets(tiles, out_dir, args.name, cols, rows, 1920 // cols, 1080 // cols)

    # drapes also trip the neon test, so ICG candidates must not look like drapes
    icg = [f"v{r['vid']} {hms(r['t'])}" for r in rows_out
           if 0.002 < r["neon"] < 0.25 and r["green"] < 0.3]
    drape = [f"v{r['vid']} {hms(r['t'])}" for r in rows_out if r["green"] > 0.3]
    print(f"{len(rows_out)} frames; ICG candidates: {len(icg)}; drape-like: {len(drape)}")
    print("ICG:", ", ".join(icg[:40]))


if __name__ == "__main__":
    main()
